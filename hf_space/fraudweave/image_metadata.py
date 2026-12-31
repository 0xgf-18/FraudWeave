"""Bounded image metadata forensics worker (Phase 4).

Standalone: no DB, auth, or network imports. Reads one image path and prints JSON.
Pillow is used only after explicit dimension/pixel guards against decompression bombs.
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image, ImageFile, ImageOps, PngImagePlugin, UnidentifiedImageError

ImageFile.LOAD_TRUNCATED_IMAGES = False
MAX_BYTES = 32 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_DIMENSION = 12_000
MAX_EXIF_TAGS = 64
MAX_CHUNKS = 256
EXIF_WHITELIST = {
    "Make",
    "Model",
    "Software",
    "DateTime",
    "DateTimeOriginal",
    "DateTimeDigitized",
    "CreateDate",
    "ModifyDate",
    "ProcessingSoftware",
    "HostComputer",
    "Orientation",
    "XResolution",
    "YResolution",
    "ResolutionUnit",
    "ColorSpace",
    "ExifImageWidth",
    "ExifImageHeight",
    "YCbCrPositioning",
    "ExposureTime",
    "FNumber",
    "ISOSpeedRatings",
    "FocalLength",
    "LensModel",
    "UserComment",
    "ImageDescription",
    "SensitivityType",
}
ALLOWED_MEDIA = {"image/png", "image/jpeg", "image/webp"}


def _safe_text(value: Any, limit: int = 160) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    text = " ".join(str(value).replace("\x00", "").split())[:limit]
    return text or None


def _png_structure(data: bytes) -> dict[str, Any]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {"valid": False, "reason": "invalid_png_signature"}
    pos, chunks = 8, []
    width = height = bit_depth = color_type = None
    seen_iend = False
    while pos + 12 <= len(data) and len(chunks) < MAX_CHUNKS:
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8].decode("latin-1", "replace")
        end = pos + 12 + length
        if length > MAX_BYTES or end > len(data):
            return {"valid": False, "reason": "png_chunk_truncated"}
        if ctype == "IHDR" and length >= 13:
            width, height, bit_depth, color_type = struct.unpack(">IIBB", data[pos + 8 : pos + 18])
        chunks.append(ctype)
        pos = end
        if ctype == "IEND":
            seen_iend = True
            break
    return {
        "valid": seen_iend,
        "reason": None if seen_iend else "png_missing_iend",
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "chunks": chunks,
        "chunk_count": len(chunks),
        "trailing_bytes": max(0, len(data) - pos),
        "has_cabx": "caBX" in chunks,
    }


def _jpeg_structure(data: bytes) -> dict[str, Any]:
    if not data.startswith(b"\xff\xd8"):
        return {"valid": False, "reason": "invalid_jpeg_signature"}
    pos, markers = 2, []
    width = height = None
    seen_sof = seen_sos = seen_eoi = False
    while pos + 2 <= len(data) and len(markers) < MAX_CHUNKS:
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            markers.append(f"FF{marker:02X}")
            pos += 2
            if marker == 0xD9:
                seen_eoi = True
                break
            continue
        if pos + 4 > len(data):
            break
        seg_len = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        if seg_len < 2 or pos + 2 + seg_len > len(data):
            return {"valid": False, "reason": "jpeg_segment_truncated"}
        markers.append(f"FF{marker:02X}")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3) and seg_len >= 7:
            height, width = struct.unpack(">HH", data[pos + 5 : pos + 9])
            seen_sof = True
        if marker == 0xDA:
            seen_sos = True
            break
        pos += 2 + seg_len
    if not seen_eoi:
        seen_eoi = b"\xff\xd9" in data[-4:]
    return {
        "valid": bool(seen_sof and seen_sos),
        "reason": None if (seen_sof and seen_sos) else "jpeg_missing_scan",
        "width": width,
        "height": height,
        "markers": markers,
        "marker_count": len(markers),
        "has_app11_jumbf": "FFEB" in markers,
        "has_app1_exif": "FFE1" in markers,
        "has_eoi": seen_eoi,
    }


def _extract_exif(img: Image.Image) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        raw = img.getexif()
    except Exception:
        return {"present": False, "error": "exif_unreadable"}
    if not raw:
        return {"present": False, "tags": {}}
    for idx, (tag, value) in enumerate(raw.items()):
        if idx >= MAX_EXIF_TAGS:
            break
        name = ExifTags.TAGS.get(tag, f"Tag{tag}")
        if name in EXIF_WHITELIST:
            safe = _safe_text(value)
            if safe is not None:
                out[name] = safe
        if tag == 0x8769:
            try:
                for sub_tag, sub_val in img.getexif().get_ifd(0x8769).items():
                    if len(out) >= MAX_EXIF_TAGS:
                        break
                    sub_name = ExifTags.TAGS.get(sub_tag, f"Tag{sub_tag}")
                    if sub_name in EXIF_WHITELIST:
                        safe = _safe_text(sub_val)
                        if safe is not None:
                            out[sub_name] = safe
            except Exception:
                pass
    return {
        "present": True,
        "tag_count": len(raw),
        "tags": out,
        "software": out.get("Software") or out.get("ProcessingSoftware"),
        "gps_present": 0x8825 in raw,
    }


def _c2pa_verify(path: Path, structure: dict[str, Any]) -> dict[str, Any]:
    present = bool(structure.get("has_cabx") or structure.get("has_app11_jumbf"))
    if not present:
        return {
            "status": "missing",
            "reason": "no_c2pa_jumbf_marker_found",
            "signature_verified": False,
            "manifest": None,
        }
    try:
        import c2pa
    except Exception:
        return {
            "status": "unsupported",
            "reason": "c2pa_library_unavailable",
            "signature_verified": False,
            "manifest": None,
        }
    try:
        with c2pa.Reader(str(path)) as reader:
            raw_json = reader.json()
            manifest_store = json.loads(raw_json) if raw_json else {}
            state = reader.get_validation_state()
            results = reader.get_validation_results()
            try:
                valid = bool(reader.is_valid())
            except Exception:
                valid = False
    except Exception as exc:
        name = type(exc).__name__
        msg = str(exc)[:200]
        if "ManifestNotFound" in name:
            return {
                "status": "inconclusive",
                "reason": "jumbf_present_but_manifest_not_parsed",
                "detail": msg,
                "signature_verified": False,
                "manifest": None,
            }
        if "Unsupported" in name or "unsupported" in msg.lower():
            return {
                "status": "unsupported",
                "reason": "c2pa_format_unsupported",
                "detail": msg,
                "signature_verified": False,
                "manifest": None,
            }
        return {
            "status": "inconclusive",
            "reason": "c2pa_reader_error",
            "detail": msg,
            "signature_verified": False,
            "manifest": None,
        }
    state_l = str(state or "").lower()
    errs = []
    if isinstance(results, dict):
        for item in (
            (results.get("validation_results") or {})
            .get("activeManifest", {})
            .get("failure", [])[:10]
        ):
            errs.append(str(item)[:160])
    active = manifest_store.get("active_manifest") if isinstance(manifest_store, dict) else None
    manifests = manifest_store.get("manifests") if isinstance(manifest_store, dict) else {}
    manifest = manifests.get(active, {}) if isinstance(manifests, dict) else {}
    signature = (manifest.get("signature_info") or {}) if isinstance(manifest, dict) else {}
    summary = {
        "active_manifest": active,
        "claim_generator": _safe_text(manifest.get("claim_generator"), 120) if manifest else None,
        "format": manifest.get("format") if manifest else None,
        "assertion_count": len(manifest.get("assertions") or []) if manifest else 0,
        "signature_issuer": _safe_text(signature.get("issuer"), 120),
        "signature_alg": _safe_text(signature.get("alg"), 40),
        "validation_errors": errs,
    }
    if "invalid" in state_l or errs:
        return {
            "status": "invalid",
            "reason": "c2pa_validation_failed",
            "validation_state": _safe_text(state, 80),
            "signature_verified": False,
            "manifest": summary,
        }
    if valid or "valid" in state_l or "trusted" in state_l:
        return {
            "status": "verified",
            "reason": "c2pa_signature_verified",
            "validation_state": _safe_text(state, 80),
            "signature_verified": True,
            "manifest": summary,
        }
    return {
        "status": "inconclusive",
        "reason": "c2pa_state_not_conclusive",
        "validation_state": _safe_text(state, 80),
        "signature_verified": False,
        "manifest": summary,
    }


def analyze_image(path: Path, declared_media_type: str | None = None) -> dict[str, Any]:
    if not path.is_file():
        return {"schema": "image-metadata-1", "valid": False, "reason": "file_missing"}
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    base: dict[str, Any] = {
        "schema": "image-metadata-1",
        "valid": False,
        "reason": None,
        "sha256": digest,
        "size_bytes": len(data),
        "declared_media_type": declared_media_type,
        "format": None,
        "width": None,
        "height": None,
        "mode": None,
        "frames": 1,
        "exif": {"present": False, "tags": {}},
        "structure": {},
        "software": None,
        "editing_metadata": {},
        "encoding": {},
        "c2pa": {
            "status": "missing",
            "reason": "not_checked",
            "signature_verified": False,
            "manifest": None,
        },
        "metadata_absence_is_not_fraud": True,
    }
    if len(data) > MAX_BYTES:
        base["reason"] = "file_too_large"
        return base
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        fmt = "PNG"
        structure = _png_structure(data)
        if declared_media_type and declared_media_type != "image/png":
            base["reason"] = "declared_media_mismatch"
            return base
    elif data.startswith(b"\xff\xd8"):
        fmt = "JPEG"
        structure = _jpeg_structure(data)
        if declared_media_type and declared_media_type != "image/jpeg":
            base["reason"] = "declared_media_mismatch"
            return base
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        fmt = "WEBP"
        structure = {"valid": True, "container": "RIFF/WEBP", "chunks_parsed": False}
        if declared_media_type and declared_media_type != "image/webp":
            base["reason"] = "declared_media_mismatch"
            return base
    else:
        fmt = ""
        structure = {"valid": False, "reason": "unsupported_or_unrecognized_image"}
    base["structure"] = structure
    if not structure.get("valid"):
        base["reason"] = structure.get("reason") or "structure_invalid"
        return base
    try:
        with Image.open(path) as probe:
            width, height = probe.size
            if width <= 0 or height <= 0 or width > MAX_DIMENSION or height > MAX_DIMENSION:
                base["reason"] = "image_dimensions_exceed_limit"
                return base
            if width * height > MAX_PIXELS:
                base["reason"] = "image_pixel_limit_exceeded"
                return base
            probe.verify()
        with Image.open(path) as img:
            frames = getattr(img, "n_frames", 1)
            if frames > 64:
                base["reason"] = "frame_count_exceeded"
                return base
            img.load()
            exif = _extract_exif(img)
            info = {
                k: _safe_text(v, 120)
                for k, v in list(img.info.items())[:40]
                if isinstance(v, (str, int, float, tuple))
                and k.lower() not in {"icc_profile", "exif"}
            }
            base.update(
                {
                    "valid": True,
                    "format": fmt,
                    "width": width,
                    "height": height,
                    "mode": img.mode,
                    "frames": frames,
                    "exif": exif,
                    "software": exif["tags"].get("Software")
                    or exif["tags"].get("ProcessingSoftware"),
                    "encoding": {
                        "mode": img.mode,
                        "bits": 8,
                        "progressive": bool(img.info.get("progressive")),
                        "icc_profile_present": bool(img.info.get("icc_profile")),
                        "dpi": _safe_text(img.info.get("dpi"), 40),
                        "safe_info_keys": sorted(info.keys())[:24],
                    },
                    "editing_metadata": {
                        "software": exif["tags"].get("Software"),
                        "processing_software": exif["tags"].get("ProcessingSoftware"),
                        "host_computer": exif["tags"].get("HostComputer"),
                        "has_editing_software_tag": any(
                            k in exif["tags"] for k in ("Software", "ProcessingSoftware")
                        ),
                        "metadata_absence_is_not_fraud": not exif["present"],
                    },
                }
            )
        base["c2pa"] = _c2pa_verify(path, structure)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        base["reason"] = "decompression_bomb"
    except (UnidentifiedImageError, OSError, ValueError):
        base["reason"] = "decode_failed"
    return base


def write_normalized_copy(path: Path, out_path: Path, max_side: int = 2048) -> dict[str, Any]:
    """Write a separate orientation-corrected RGB PNG derivative; never touch original."""
    with Image.open(path) as src:
        w, h = src.size
        if w <= 0 or h <= 0 or w > MAX_DIMENSION or h > MAX_DIMENSION or w * h > MAX_PIXELS:
            return {"written": False, "reason": "image_dimensions_exceed_limit"}
        fixed = ImageOps.exif_transpose(src).convert("RGB")
        scale = min(1.0, max_side / max(fixed.size))
        out = (
            fixed.resize(
                (max(1, int(fixed.width * scale)), max(1, int(fixed.height * scale))),
                Image.Resampling.LANCZOS,
            )
            if scale < 1.0
            else fixed
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(out_path.suffix + ".tmp")
        info = PngImagePlugin.PngInfo()
        info.add_text("ScamStop-Derivative", "normalized_rgb_png_max2048")
        info.add_text("ScamStop-Source-SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
        out.save(tmp, format="PNG", optimize=True, pnginfo=info)
        tmp.replace(out_path)
        data = out_path.read_bytes()
    return {
        "written": True,
        "path": str(out_path),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
        "width": out.width,
        "height": out.height,
        "source_width": w,
        "source_height": h,
        "max_side": max_side,
        "transformations": ["exif_orientation_transposed", "convert_rgb", "max_side_2048_png"],
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or len(args) > 3:
        print(json.dumps({"valid": False, "reason": "usage_path_media_type_normalized_out"}))
        return 2
    declared = args[1] if len(args) > 1 and args[1] != "-" else None
    result = analyze_image(Path(args[0]), declared)
    if len(args) > 2 and result.get("valid"):
        result["normalized_copy"] = write_normalized_copy(Path(args[0]), Path(args[2]))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
