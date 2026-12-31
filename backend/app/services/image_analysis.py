"""Image authenticity pipeline orchestration (Phase 4).

Each heavy stage runs in its own isolated subprocess with a scrubbed environment
(no DB URL, JWT, HMAC keys, Redis, API tokens). Original evidence is read-only;
normalization writes a separate derivative path that the caller registers with
its own artifact identity and provenance.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from app.services.evidence_vault import BACKEND_ROOT, vault_dir, worker_env
from app.services.payment_verification import baseline_payment_result

RULESET_VERSION = "image-1.0.0"
DEFAULT_MODELS_DIR = BACKEND_ROOT.parent / "models"


async def run_worker_json(module: str, args: list[str], timeout: float) -> dict[str, Any]:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        module,
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env=worker_env(),
        cwd=str(BACKEND_ROOT),
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except TimeoutError:
        process.kill()
        await process.wait()
        return {"worker_error": "timeout"}
    if process.returncode != 0:
        return {"worker_error": f"exit_{process.returncode}"}
    try:
        parsed: dict[str, Any] = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"worker_error": "bad_json_output"}
    return parsed


def _safe_models_dir(value: str | None) -> str:
    raw = value or str(DEFAULT_MODELS_DIR)
    return str(Path(raw).resolve())


async def run_image_pipeline(
    path: Path,
    media_type: str,
    *,
    normalized_out: Path | None = None,
    models_dir: str | None = None,
    ocr_languages: str = "mixed",
    include_ai_tiles: bool = True,
    stage_timeout_seconds: float = 90.0,
) -> dict[str, Any]:
    models = _safe_models_dir(models_dir)
    metadata_args = [str(path), media_type]
    if normalized_out is not None:
        metadata_args.append(str(normalized_out))
    metadata = await run_worker_json(
        "app.worker.image_metadata", metadata_args, min(stage_timeout_seconds, 30.0)
    )
    if metadata.get("worker_error"):
        return {
            "failed": True,
            "error": f"metadata_{metadata['worker_error']}",
            "ruleset_version": RULESET_VERSION,
            "metadata": metadata,
        }
    if not metadata.get("valid"):
        return {
            "failed": True,
            "error": metadata.get("reason") or "invalid_image",
            "ruleset_version": RULESET_VERSION,
            "metadata": metadata,
        }
    forensics = await run_worker_json(
        "app.worker.image_forensics", [str(path)], stage_timeout_seconds
    )
    ocr = await run_worker_json(
        "app.worker.image_ocr",
        [str(path), "--languages", ocr_languages, "--models-dir", models],
        stage_timeout_seconds,
    )
    ai_args = [str(path), models] + ([] if include_ai_tiles else ["--no-tiles"])
    ai_detection = await run_worker_json(
        "app.worker.ai_image_detector", ai_args, stage_timeout_seconds
    )
    payment = await baseline_payment_result()
    return {
        "failed": False,
        "error": None,
        "ruleset_version": RULESET_VERSION,
        "metadata": metadata,
        "ocr": ocr,
        "forensics": forensics,
        "ai_detection": ai_detection,
        "payment_verification": payment,
        "include_ai_tiles_requested": include_ai_tiles,
    }


def _finding(
    code: str,
    category: str,
    evidence_ref: str,
    confidence: float,
    explanation: str,
    provenance: str,
    detector_version: str,
    analysis_timestamp: str,
    **extra: Any,
) -> dict[str, Any]:
    return {
        "code": code,
        "category": category,
        "evidence_ref": evidence_ref,
        "confidence": round(max(0.0, min(1.0, float(confidence))), 4),
        "explanation": explanation,
        "provenance": provenance,
        "detector_version": detector_version,
        "analysis_timestamp": analysis_timestamp,
        **extra,
    }


def _metadata_findings(evidence_id: str, meta: dict[str, Any], ts: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    c2pa = meta.get("c2pa") or {}
    status = str(c2pa.get("status") or "missing")
    conf = {
        "verified": 0.95,
        "invalid": 0.9,
        "missing": 0.9,
        "unsupported": 0.4,
        "inconclusive": 0.25,
    }.get(status, 0.25)
    out.append(
        _finding(
            f"provenance.c2pa_{status}",
            "provenance",
            f"evidence:{evidence_id}#c2pa",
            conf,
            f"C2PA provenance status={status}; reason={c2pa.get('reason', 'none')}. "
            "Absence of provenance metadata is not evidence of fraud.",
            "c2pa-python reader on embedded JUMBF manifest",
            "c2pa-reader-1.0",
            ts,
            signature_verified=bool(c2pa.get("signature_verified")),
            manifest=c2pa.get("manifest"),
        )
    )
    software = (meta.get("editing_metadata") or {}).get("software")
    if software:
        out.append(
            _finding(
                "metadata.editing_software_present",
                "metadata",
                f"evidence:{evidence_id}#exif.software",
                0.85,
                f"Editing/software metadata tag present: {software}. Observation only; not proof of manipulation.",
                "EXIF/PNG/JPEG structural whitelist",
                "image-metadata-1",
                ts,
                value=software,
            )
        )
    else:
        out.append(
            _finding(
                "metadata.no_editing_software_or_exif",
                "metadata",
                f"evidence:{evidence_id}#metadata",
                0.9,
                "No editing-software or EXIF metadata present. Missing metadata is common in screenshots and is not fraud evidence.",
                "EXIF/PNG/JPEG structural whitelist",
                "image-metadata-1",
                ts,
                exif_present=bool((meta.get("exif") or {}).get("present")),
            )
        )
    return out


def _ocr_findings(evidence_id: str, ocr: dict[str, Any], ts: str) -> list[dict[str, Any]]:
    if not ocr.get("available") or ocr.get("worker_error"):
        return [
            _finding(
                "ocr.unavailable",
                "ocr",
                f"evidence:{evidence_id}#ocr",
                0.0,
                f"OCR did not produce usable text ({ocr.get('reason') or ocr.get('worker_error') or 'unknown'}).",
                "RapidOCR/EasyOCR isolated worker",
                str(ocr.get("schema", "image-ocr-1")),
                ts,
                available=False,
            )
        ]
    fields = ocr.get("fields") or {}
    extracted = {
        k: v
        for k, v in fields.items()
        if k not in {"amounts", "banks_wallets", "timestamp"} and isinstance(v, dict)
    }
    conf = float(ocr.get("ocr_mean_confidence") or 0.0)
    out = [
        _finding(
            "ocr.payment_fields_extracted",
            "ocr",
            f"evidence:{evidence_id}#ocr.fields",
            conf,
            f"Extracted {len(extracted)} labelled field(s). Confidence is OCR-only and is never a fraud probability.",
            "RapidOCR/EasyOCR isolated worker",
            str(ocr.get("schema", "image-ocr-1")),
            ts,
            fields={
                k: {
                    "value": v.get("value"),
                    "bbox": v.get("bbox"),
                    "ocr_confidence": v.get("ocr_confidence"),
                }
                for k, v in extracted.items()
            },
            confidence_kind="ocr_text_confidence_not_fraud_confidence",
        )
    ]
    for name in ("amount", "receiver", "transaction_id", "date", "status"):
        val = fields.get(name)
        if isinstance(val, dict):
            out.append(
                _finding(
                    f"ocr.field.{name}",
                    "ocr",
                    f"evidence:{evidence_id}#ocr.field.{name}",
                    float(val.get("ocr_confidence") or 0.0),
                    f"OCR extracted {name}={val.get('value')!r}; region bbox retained for downstream image-region checks. Extraction is not authenticity.",
                    "RapidOCR/EasyOCR isolated worker",
                    str(ocr.get("schema", "image-ocr-1")),
                    ts,
                    field=name,
                    value=val.get("value"),
                    bbox=val.get("bbox"),
                    confidence_kind="ocr_text_confidence_not_fraud_confidence",
                )
            )
    return out


def _forensics_findings(
    evidence_id: str, forensics: dict[str, Any], ts: str
) -> list[dict[str, Any]]:
    if forensics.get("worker_error") or not forensics.get("valid"):
        return [
            _finding(
                "manipulation.analysis_unavailable",
                "manipulation",
                f"evidence:{evidence_id}#forensics",
                0.0,
                f"Forensics worker produced no result ({forensics.get('worker_error') or forensics.get('reason')}).",
                "OpenCV classical forensics worker",
                "forensics-1.0.0",
                ts,
                available=False,
            )
        ]
    out: list[dict[str, Any]] = []
    regions = forensics.get("regions") or []
    for idx, region in enumerate(regions[:5]):
        sigs = region.get("signals") or []
        out.append(
            _finding(
                "manipulation.localized_edit_signals"
                if region.get("corroborated")
                else "manipulation.single_signal_anomaly",
                "manipulation",
                region.get("evidence_ref") or f"forensics:region:{idx}",
                float(region.get("score") or 0.0),
                str(region.get("explanation") or ""),
                f"classical forensic signals: {', '.join(sigs)}",
                "forensics-1.0.0",
                ts,
                bbox=region.get("bbox"),
                signals=sigs,
                corroborated=bool(region.get("corroborated")),
                ela_is_supporting_only=True,
            )
        )
    if not regions:
        out.append(
            _finding(
                "manipulation.no_localized_signals",
                "manipulation",
                f"evidence:{evidence_id}#forensics",
                0.55,
                "No localized forensic anomaly passed signal thresholds. This does not prove an image is unedited.",
                "OpenCV classical forensics worker",
                "forensics-1.0.0",
                ts,
                assessment=forensics.get("assessment"),
            )
        )
    return out


def _ai_findings(evidence_id: str, ai: dict[str, Any], ts: str) -> list[dict[str, Any]]:
    if not ai.get("available"):
        return [
            _finding(
                "ai_image.detector_unavailable",
                "ai_generation",
                f"evidence:{evidence_id}#ai",
                0.0,
                f"AI-image detector unavailable ({ai.get('reason') or ai.get('worker_error') or 'unknown'}); no AI verdict was guessed.",
                "ONNX Tamarillo guard-small (not run)",
                "ai-detector-unavailable",
                ts,
                available=False,
            )
        ]
    prob = float(ai.get("ai_generated_probability") or 0.0)
    out = [
        _finding(
            "ai_image.generation_likelihood",
            "ai_generation",
            f"evidence:{evidence_id}#ai.full_image",
            max(prob, 1.0 - prob),
            f"Full-image model probability of AI generation={prob:.4f} ({ai.get('classification')}). "
            "An AI-generated image is not automatically fraudulent.",
            str((ai.get("model") or {}).get("source_url")),
            str((ai.get("model") or {}).get("detector_version")),
            ts,
            scope="full_image",
            ai_generated_probability=prob,
            classification=ai.get("classification"),
            model=ai.get("model"),
        )
    ]
    tiles = ai.get("tiles") or {}
    if tiles.get("localized_ai_like_signal"):
        high = tiles.get("high_ai_like_tiles") or []
        best = max(high, key=lambda t: float(t.get("ai_generated_probability", 0)))
        out.append(
            _finding(
                "ai_image.localized_tile_signal",
                "ai_generation",
                f"evidence:{evidence_id}#ai.tile",
                float(best.get("ai_generated_probability", 0.0)),
                "Separate localized tile signal from full-image classifier. Weaker than full-image score; "
                "may reflect crops or screenshot rendering; not proof of AI-edited region or fraud.",
                str((ai.get("model") or {}).get("source_url")),
                str((ai.get("model") or {}).get("detector_version")),
                ts,
                scope="localized_tile",
                bbox=best.get("bbox"),
                tiles=broadcast_tiles(tiles),
            )
        )
    return out


def broadcast_tiles(tiles: dict[str, Any]) -> list[dict[str, Any]]:
    return tiles.get("high_ai_like_tiles") or []


def _payment_finding(evidence_id: str, payment: dict[str, Any], ts: str) -> dict[str, Any]:
    status = str(payment.get("status") or "not_verified")
    conf = 0.9 if status in {"verified", "mismatch", "not_found"} else 0.2
    return _finding(
        f"payment.{status}",
        "payment",
        str(payment.get("evidence_ref") or f"evidence:{evidence_id}#payment"),
        conf,
        str(payment.get("explanation") or "Payment authenticity not verified."),
        f"adapter={payment.get('provider', 'not_configured')}; screenshot_appearance_used="
        f"{payment.get('screenshot_appearance_used', False)}",
        "payment-adapter-1.0",
        ts,
        status=status,
        screenshot_appearance_used=False,
        requires_authorized_provider=True,
        checked_at=payment.get("checked_at"),
    )


def build_findings(evidence_id: str, results: dict[str, Any], ts: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    findings += _metadata_findings(evidence_id, results.get("metadata") or {}, ts)
    findings += _ocr_findings(evidence_id, results.get("ocr") or {}, ts)
    findings += _forensics_findings(evidence_id, results.get("forensics") or {}, ts)
    findings += _ai_findings(evidence_id, results.get("ai_detection") or {}, ts)
    findings.append(_payment_finding(evidence_id, results.get("payment_verification") or {}, ts))
    return findings


def build_summary(results: dict[str, Any], findings: list[dict[str, Any]]) -> dict[str, Any]:
    meta = results.get("metadata") or {}
    ocr = results.get("ocr") or {}
    forensics = results.get("forensics") or {}
    ai = results.get("ai_detection") or {}
    payment = results.get("payment_verification") or {}
    c2pa = meta.get("c2pa") or {}
    status = str(payment.get("status") or "not_verified")
    by_cat: dict[str, list[str]] = {}
    for item in findings:
        by_cat.setdefault(str(item.get("category")), []).append(str(item.get("code")))
    correlated = [
        {
            "group": cat,
            "finding_codes": codes,
            "note": "Correlated findings in one family; none are summed into a fraud score.",
        }
        for cat, codes in sorted(by_cat.items())
        if len(codes) > 1
    ]
    return {
        "provenance": {
            "c2pa_status": c2pa.get("status", "missing"),
            "signature_verified": bool(c2pa.get("signature_verified")),
            "missing_metadata_is_not_fraud": True,
        },
        "metadata": {
            "exif_present": bool((meta.get("exif") or {}).get("present")),
            "software_tag": (meta.get("editing_metadata") or {}).get("software"),
            "format": meta.get("format"),
            "width": meta.get("width"),
            "height": meta.get("height"),
        },
        "ocr": {
            "available": bool(ocr.get("available")),
            "mean_ocr_confidence": ocr.get("ocr_mean_confidence"),
            "confidence_kind": "ocr_only_not_fraud",
            "fields": sorted(k for k in (ocr.get("fields") or {}).keys()),
        },
        "editing_likelihood": {
            "assessment": forensics.get("assessment", "analysis_unavailable"),
            "manipulation_suspected_by_forensics": bool(forensics.get("manipulation_suspected")),
            "likelihood": forensics.get("likelihood", "unknown"),
            "confidence": forensics.get("confidence", "unknown"),
            "supported_region_count": sum(
                1 for r in (forensics.get("regions") or []) if r.get("corroborated")
            ),
            "caveat": "Classical forensic signals are probabilistic and do not by themselves establish fraud.",
        },
        "ai_generation_likelihood": {
            "available": bool(ai.get("available")),
            "ai_generated_probability": ai.get("ai_generated_probability"),
            "classification": ai.get("classification", "not_available"),
            "scope": "full_image_primary",
            "localized_ai_like_tile_signal": bool(
                (ai.get("tiles") or {}).get("localized_ai_like_signal")
            ),
            "detector_version": (ai.get("model") or {}).get("detector_version"),
        },
        "transaction_authenticity": {
            "status": status,
            "verified": status == "verified",
            "source": payment.get("provider", "not_configured"),
            "screenshot_appearance_used": False,
            "note": "Payment authenticity requires an authorized provider result; OCR/receipt appearance is never proof.",
        },
        "separate_conclusions": {
            "ai_generation_is_not_fraud": True,
            "editing_is_not_fraud": True,
            "fraud_conclusion": "not_determined_from_image_alone",
            "composite_fraud_score": None,
        },
        "correlated_findings": correlated,
        "dedup": {
            "finding_count": len(findings),
            "signal_family_count": len(by_cat),
            "summed_score": None,
            "note": "Findings kept independent; correlated groups are not double-counted.",
        },
    }


async def register_normalized_artifact(
    db: Any,
    parent: Any,
    norm: dict[str, Any],
    tmp_path: Path,
    run_id: UUID,
    device_id: UUID,
    settings: Any,
) -> Any | None:
    """Move worker-produced normalized PNG into quarantine and register its own artifact."""
    from app.db.models import EvidenceItem

    if not norm.get("written") or not tmp_path.is_file():
        return None
    data = tmp_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != norm.get("sha256") or len(data) != norm.get("size_bytes"):
        raise ValueError("normalized derivative integrity mismatch")
    derived_id = uuid4()
    storage_name = f"{derived_id.hex}.bin"
    quarantine = vault_dir(settings) / "quarantine"
    quarantine.mkdir(parents=True, exist_ok=True)
    tmp_path.replace(quarantine / storage_name)
    now = datetime.now(UTC)
    transformations = list(norm.get("transformations") or [])
    transformation = {
        "operation": "normalized_derivative",
        "transformations": transformations,
        "max_side": norm.get("max_side", 2048),
        "source_width": norm.get("source_width"),
        "source_height": norm.get("source_height"),
        "width": norm.get("width"),
        "height": norm.get("height"),
        "source_sha256": parent.sha256,
        "run_id": str(run_id),
    }
    provenance = {
        "source": "server_derived_worker",
        "generator": "app.worker.image_metadata.write_normalized_copy",
        "parent_artifact_id": str(parent.id),
        "root_artifact_id": str(parent.parent_artifact_id or parent.id),
        "source_sha256": parent.sha256,
        "parent_original_sha256": parent.original_sha256,
        "created_at": now.isoformat(),
        "run_id": str(run_id),
        "note": "Derivative only; original evidence bytes remain unchanged.",
    }
    history = [
        {
            "step": 1,
            "action": "normalize_derived_copy",
            "at": now.isoformat(),
            "actor": "worker:image_metadata",
            "detail": {"transformations": transformations, "parent_artifact_id": str(parent.id)},
        },
        {
            "step": 2,
            "action": "register_derived_artifact",
            "at": now.isoformat(),
            "actor": "service:image_analysis",
            "detail": {
                "sha256": digest,
                "size_bytes": len(data),
                "parent_artifact_id": str(parent.id),
            },
        },
    ]
    child = EvidenceItem(
        id=derived_id,
        device_id=device_id,
        media_type="image/png",
        original_filename=f"normalized-{parent.id}.png",
        size_bytes=len(data),
        sha256=digest,
        artifact_role="derived",
        original_sha256=parent.sha256,
        original_media_type=parent.media_type,
        original_size_bytes=parent.size_bytes,
        normalization="exif_transpose_rgb_max2048_png",
        parent_artifact_id=parent.id,
        provenance=provenance,
        transformation_metadata=transformation,
        processing_history=history,
        status="quarantined",
        storage_name=storage_name,
    )
    db.add(child)
    await db.flush()
    return child


# END_IA6
