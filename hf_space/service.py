"""FraudWeave image-forensics pipeline for Hugging Face Spaces (no DB/auth)."""

from __future__ import annotations

import asyncio
import importlib.metadata
import os
import platform
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fraudweave import ai_image_detector, image_analysis, image_forensics, image_metadata, image_ocr
from fraudweave.payment_verification import baseline_payment_result

SERVICE_VERSION = "1.0.0"
API_VERSION = "v1"
RULESET_VERSION = image_analysis.RULESET_VERSION
DEFAULT_MODELS_DIR = os.environ.get("FRAUDWEAVE_MODELS_DIR", "/app/models")
OCR_LANGUAGES = os.environ.get("FRAUDWEAVE_OCR_LANGUAGES", "en")
ASSESSMENT_CATEGORIES = [
    "likely_authentic",
    "potentially_manipulated",
    "potentially_ai_generated",
    "inconclusive",
    "analysis_failed",
]
_STARTED_AT = datetime.now(UTC).isoformat()
_AI_STATE: dict[str, Any] = {"loaded": False, "reason": "not_initialized"}
_OCR_STATE: dict[str, Any] = {"loaded": False, "reason": "lazy_load"}


def _pkg_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def warmup(models_dir: str | None = None) -> dict[str, Any]:
    """Load the ONNX detector once at startup; report failure honestly."""
    global _AI_STATE
    root = models_dir or DEFAULT_MODELS_DIR
    started = time.perf_counter()
    try:
        session, err = ai_image_detector._session(root)
        if session is None:
            _AI_STATE = {"loaded": False, "reason": err or "model_unavailable"}
        else:
            _AI_STATE = {
                "loaded": True,
                "reason": None,
                "model": ai_image_detector.MODEL_META["name"],
                "detector_version": ai_image_detector.MODEL_META["detector_version"],
                "load_ms": int((time.perf_counter() - started) * 1000),
            }
    except Exception:
        _AI_STATE = {"loaded": False, "reason": "model_load_failed"}
    return dict(_AI_STATE)


def health() -> dict[str, Any]:
    return {
        "status": "ok" if _AI_STATE.get("loaded") else "degraded",
        "service": "FraudWeave Image Forensics",
        "version": SERVICE_VERSION,
        "api_version": API_VERSION,
        "started_at": _STARTED_AT,
        "models": {
            "ai_image_detector": dict(_AI_STATE),
            "ocr": dict(_OCR_STATE),
            "forensics": {"loaded": True, "reason": None},
            "metadata": {"loaded": True, "reason": None},
        },
        "modules": [
            "ai_generated_image_detection",
            "manipulation_forensics",
            "metadata_provenance",
            "ocr_payment_fields",
            "payment_verification",
        ],
        "runtime": {
            "device": "cpu",
            "python": platform.python_version(),
            "onnxruntime": _pkg_version("onnxruntime"),
        },
    }


def version() -> dict[str, Any]:
    return {
        "service": "FraudWeave Image Forensics",
        "version": SERVICE_VERSION,
        "api_version": API_VERSION,
        "ruleset_version": RULESET_VERSION,
        "assessment_categories": ASSESSMENT_CATEGORIES,
        "ai_detector_version": ai_image_detector.MODEL_META["detector_version"],
    }


def models() -> dict[str, Any]:
    return {
        "api_version": API_VERSION,
        "models": [
            {
                "id": "ai_image_detector",
                "name": ai_image_detector.MODEL_META["name"],
                "version": ai_image_detector.MODEL_META["detector_version"],
                "architecture": ai_image_detector.MODEL_META["architecture"],
                "license": ai_image_detector.MODEL_META["license"],
                "capabilities": ["ai_generated_probability", "localized_tile_triage"],
                "loading_status": dict(_AI_STATE),
                "limitations": [
                    "Classifier trained for full images; 3x3 tile results are weak triage only.",
                    "AI-generation probability is not fraud probability and may be wrong.",
                    "No calibrated probability claim beyond the model's raw score.",
                ],
            },
            {
                "id": "rapidocr_ppocr_onnx",
                "name": "RapidOCR PP-OCR ONNX",
                "version": _pkg_version("rapidocr-onnxruntime"),
                "architecture": "PP-OCR detection/recognition ONNX (CPU)",
                "license": "Apache-2.0 (toolkit); model licenses per upstream",
                "capabilities": ["ocr_regions", "receipt_field_extraction"],
                "loading_status": dict(_OCR_STATE),
                "limitations": [
                    "OCR confidence is text-extraction confidence, never fraud probability.",
                    "Urdu/Arabic EasyOCR engine is not bundled in this Space unless weights are mounted.",
                ],
            },
            {
                "id": "classical_forensics",
                "name": "FraudWeave classical image forensics",
                "version": RULESET_VERSION,
                "architecture": "ELA, residual-noise, copy-move, resampling, compression heuristics",
                "license": "Project code",
                "capabilities": ["manipulation_indicators", "region_hypotheses"],
                "loading_status": {"loaded": True, "reason": None},
                "limitations": [
                    "Heuristic signals are probabilistic and can miss localized edits.",
                    "Absence of artifacts is not proof of authenticity.",
                ],
            },
            {
                "id": "payment_verification",
                "name": "NotConfiguredPaymentAdapter",
                "version": "1.0.0",
                "architecture": "Provider adapter boundary (no provider configured)",
                "license": "Project code",
                "capabilities": ["payment_claim_status"],
                "loading_status": {"loaded": True, "reason": "no_provider_configured"},
                "limitations": [
                    "Always returns not_verified until an authorized payment provider is integrated.",
                    "Receipt appearance and OCR fields are never proof of payment.",
                ],
            },
        ],
    }


def _run_module(name: str, func: Any, *args: Any) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        result = func(*args)
        if not isinstance(result, dict):
            raise TypeError("module returned non-object")
        return result
    except Exception:
        return {"status": "error", "reason": "module_exception", "module": name,
                "elapsed_ms": int((time.perf_counter() - started) * 1000)}


def _derive_assessment(results: dict[str, Any]) -> dict[str, Any]:
    meta = results.get("metadata") or {}
    ai = results.get("ai_detection") or {}
    forensics = results.get("forensics") or {}
    basis: list[str] = []
    if not meta.get("valid"):
        return {
            "category": "analysis_failed",
            "label": "Analysis failed",
            "basis": ["Image metadata/format validation failed."],
            "is_fraud_conclusion": False,
            "composite_fraud_score": None,
        }
    ai_available = bool(ai.get("available"))
    ai_class = ai.get("classification", "not_available")
    if ai_available and ai_class == "ai_generated_likely":
        basis.append(
            f"AI-image detector classified the full image as ai_generated_likely "
            f"(score={ai.get('ai_generated_probability')}, threshold=0.65)."
        )
        return {"category": "potentially_ai_generated", "label": "Potentially AI-generated",
                "basis": basis, "is_fraud_conclusion": False, "composite_fraud_score": None}
    suspected = bool(forensics.get("manipulation_suspected"))
    if suspected:
        basis.append(
            f"Classical forensics assessment={forensics.get('assessment')} "
            f"(likelihood={forensics.get('likelihood')}, confidence={forensics.get('confidence')})."
        )
        return {"category": "potentially_manipulated", "label": "Potentially manipulated",
                "basis": basis, "is_fraud_conclusion": False, "composite_fraud_score": None}
    if ai_available and ai_class == "human_or_non_ai_likely" and forensics.get("valid"):
        basis.append(
            f"AI detector scored human_or_non_ai_likely "
            f"(score={ai.get('ai_generated_probability')}, threshold=0.35)."
        )
        basis.append("Classical forensics found no corroborated manipulation signal.")
        return {"category": "likely_authentic", "label": "Likely authentic",
                "basis": basis, "is_fraud_conclusion": False, "composite_fraud_score": None}
    if not ai_available:
        basis.append(f"AI detector unavailable ({ai.get('reason') or 'unknown'}).")
    elif ai_class == "inconclusive":
        basis.append(
            f"AI detector score {ai.get('ai_generated_probability')} falls in the inconclusive band."
        )
    if not forensics.get("valid"):
        basis.append(f"Forensics module invalid ({forensics.get('reason') or 'unknown'}).")
    return {"category": "inconclusive", "label": "Inconclusive", "basis": basis,
            "is_fraud_conclusion": False, "composite_fraud_score": None}


def analyze_file(path: Path, media_type: str, models_dir: str | None = None,
                 ocr_languages: str | None = None,
                 ai_override: dict[str, Any] | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    root = models_dir or DEFAULT_MODELS_DIR
    lang = ocr_languages or OCR_LANGUAGES
    metadata = _run_module("metadata", image_metadata.analyze_image, path, media_type)
    forensics = _run_module("forensics", image_forensics.analyze_forensics, path)
    ocr = _run_module("ocr", image_ocr.analyze_ocr, path, lang, root)
    # A caller that already ran a detector (e.g. the ZeroGPU torch runner) passes
    # its result here so the ONNX session is not loaded a second time.
    ai_detection = (
        ai_override
        if isinstance(ai_override, dict)
        else _run_module("ai", ai_image_detector.analyze_ai_image, path, root)
    )
    payment = asyncio.run(baseline_payment_result())
    results: dict[str, Any] = {
        "failed": not metadata.get("valid"),
        "error": None if metadata.get("valid") else (metadata.get("reason") or "invalid_image"),
        "ruleset_version": RULESET_VERSION,
        "metadata": metadata,
        "ocr": ocr,
        "forensics": forensics,
        "ai_detection": ai_detection,
        "payment_verification": payment,
    }
    findings = image_analysis.build_findings("upload", results, datetime.now(UTC).isoformat())
    summary = image_analysis.build_summary(results, findings)
    assessment = _derive_assessment(results)
    limitations = [
        "Image-only analysis cannot determine fraud or prove payment.",
        "AI-generation score is a model probability, not a fraud probability.",
        "Classical manipulation signals are heuristic and may miss clean edits.",
        "Missing metadata or C2PA provenance is not evidence of manipulation.",
        "Payment verification is not_verified until an authorized provider is configured.",
    ]
    warnings = []
    if not ai_detection.get("available"):
        warnings.append("AI-image detector unavailable; its result is not substituted.")
    if not ocr.get("available"):
        warnings.append("OCR returned no text or engine unavailable.")
    if not payment.get("status") == "verified":
        warnings.append("Receipt/OCR fields are not proof of payment.")
    return {
        "schema": "fraudweave-image-analysis-1",
        "api_version": API_VERSION,
        "request_id": None,
        "assessment": assessment,
        "ai_generated_image": {
            "supported": bool(ai_detection.get("available")),
            "score": ai_detection.get("ai_generated_probability"),
            "classification": ai_detection.get("classification"),
            "is_fraud_probability": False,
            "note": "AI-generation probability only; not fraud.",
        },
        "manipulation": {
            "valid": bool(forensics.get("valid")),
            "assessment": forensics.get("assessment"),
            "suspected": bool(forensics.get("manipulation_suspected")),
            "likelihood": forensics.get("likelihood"),
            "confidence": forensics.get("confidence"),
            "regions": forensics.get("regions") or [],
            "ordinary_processing_indicators": forensics.get("ordinary_processing_indicators") or [],
        },
        "metadata_findings": metadata,
        "ocr_findings": {
            "available": bool(ocr.get("available")),
            "reason": ocr.get("reason"),
            "engines": ocr.get("engines") or [],
            "fields": ocr.get("fields") or {},
            "regions": ocr.get("regions") or [],
            "ocr_mean_confidence": ocr.get("ocr_mean_confidence"),
            "confidence_note": "OCR confidence only; never fraud or authenticity probability.",
        },
        "payment_verification": payment,
        "module_results": results,
        "findings": findings,
        "summary": summary,
        "model_information": {
            "ai_detector": ai_detection.get("model"),
            "ai_runtime": ai_detection.get("runtime"),
            "ocr_engines": ocr.get("engines") or [],
            "ruleset_version": RULESET_VERSION,
        },
        "processing_ms": int((time.perf_counter() - started) * 1000),
        "limitations": limitations,
        "warnings": warnings,
    }
