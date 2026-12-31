"""Bounded OCR and payment-field extraction worker (Phase 4).

Real engines: RapidOCR (PP-OCR ONNX, bundled with rapidocr-onnxruntime) for Latin
text and EasyOCR (CRAFT + Arabic-script recognizer) for Urdu/mixed text when its
weights exist locally. No network access; no fraud scores here -- OCR confidence
is strictly an OCR score and is returned separately from any fraud assessment.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

MAX_BYTES = 32 * 1024 * 1024
MAX_DIM = 12_000
MAX_PIXELS = 40_000_000
MAX_REGIONS = 120
MAX_TEXT_CHARS = 240
BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[3] / "models"
_RAPID: Any = None
_EASY: dict[str, Any] = {}


def _models_dir(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    return Path(os.environ.get("SCAMSTOP_MODELS_DIR", str(DEFAULT_MODELS_DIR)))


def _rapid_engine() -> Any:
    global _RAPID
    if _RAPID is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID = RapidOCR()
    return _RAPID


def _easy_urdu_engine(models_dir: Path) -> Any:
    key = str(models_dir)
    if key in _EASY:
        return _EASY[key]
    model_dir = models_dir / "ocr" / "easyocr"
    required = [model_dir / "craft_mlt_25k.pth", model_dir / "arabic.pth"]
    if not all(p.is_file() for p in required):
        return None
    import easyocr

    reader = easyocr.Reader(
        ["ur"],
        gpu=False,
        model_storage_directory=str(model_dir),
        user_network_directory=str(model_dir),
        download_enabled=False,
        verbose=False,
    )
    _EASY[key] = reader
    return reader


def _box_bounds(quad: Any) -> list[int]:
    try:
        xs = [pt[0] for pt in quad]
        ys = [pt[1] for pt in quad]
        return [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]
    except Exception:
        return [0, 0, 0, 0]


def _clean_text(text: Any) -> str:
    return " ".join(str(text or "").replace("\x00", "").split())[:MAX_TEXT_CHARS]


def _run_rapid(path: Path) -> tuple[list[dict[str, Any]], str]:
    try:
        engine = _rapid_engine()
        raw, _ = engine(str(path))
    except Exception:
        return [], "unavailable"
    regions = []
    for item in (raw or [])[:MAX_REGIONS]:
        quad, text, score = item[0], _clean_text(item[1]), float(item[2])
        if not text:
            continue
        bbox = _box_bounds(quad)
        regions.append(
            {
                "text": text,
                "bbox": bbox,
                "quad": [[int(p[0]), int(p[1])] for p in quad],
                "ocr_confidence": round(max(0.0, min(1.0, score)), 4),
                "engine": "rapidocr-ppocr-onnx",
            }
        )
    return regions, "rapidocr" if regions else "rapidocr_no_text"


def _run_easy_urdu(path: Path, models_dir: Path) -> tuple[list[dict[str, Any]], str]:
    engine = _easy_urdu_engine(models_dir)
    if engine is None:
        return [], "weights_not_installed"
    try:
        raw = engine.readtext(str(path), detail=1, paragraph=False)
    except Exception:
        return [], "unavailable"
    regions = []
    for item in (raw or [])[:MAX_REGIONS]:
        quad, text, score = item[0], _clean_text(item[1]), float(item[2])
        if not text:
            continue
        bbox = _box_bounds(quad)
        regions.append(
            {
                "text": text,
                "bbox": bbox,
                "quad": [[int(p[0]), int(p[1])] for p in quad],
                "ocr_confidence": round(max(0.0, min(1.0, score)), 4),
                "engine": "easyocr-arabic-urdu",
            }
        )
    return regions, "easyocr" if regions else "easyocr_no_text"


def _iou(a: list[int], b: list[int]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    ua = max(1, (a[2] - a[0]) * (a[3] - a[1])) + max(1, (b[2] - b[0]) * (b[3] - b[1])) - inter
    return inter / ua if ua else 0.0


def _has_arabic(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06ff" or "\u0750" <= ch <= "\u077f" for ch in text)


def _merge_regions(
    primary: list[dict[str, Any]], secondary: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    merged = list(primary)
    for reg in secondary:
        match_idx = next(
            (i for i, old in enumerate(merged) if _iou(old["bbox"], reg["bbox"]) > 0.45), None
        )
        if match_idx is None:
            merged.append(reg)
            continue
        old = merged[match_idx]
        if _has_arabic(reg["text"]) and not _has_arabic(old["text"]):
            merged[match_idx] = reg
        elif reg["ocr_confidence"] > old["ocr_confidence"] and not (
            _has_arabic(old["text"]) and not _has_arabic(reg["text"])
        ):
            merged[match_idx] = reg
    merged.sort(key=lambda r: (r["bbox"][1], r["bbox"][0]))
    return merged[:MAX_REGIONS]


def _union(boxes: list[list[int]]) -> list[int]:
    boxes = [b for b in boxes if b]
    if not boxes:
        return [0, 0, 0, 0]
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]


CURRENCY_CODES = ["PKR", "USD", "INR", "EUR", "GBP", "AED", "SAR", "RS", "CAD", "AUD", "TRY", "CNY"]
CURRENCY_ALIASES = {"RS": "PKR", "RS.": "PKR", "روپے": "PKR", "درہم": "AED", "ڈالر": "USD"}
AMOUNT_RE = re.compile(r"(?<![A-Za-z0-9])([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?![A-Za-z0-9])")
CURRENCY_RE = re.compile(
    r"\b(PKR|USD|INR|EUR|GBP|AED|SAR|CAD|AUD|TRY|CNY|RS\.?)\b|(روپے|درہم|ڈالر)", re.I
)
DATE_RE = re.compile(r"\b(20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]20\d{2})\b")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?\s*(AM|PM)?\b", re.I)
STATUS_WORDS = {
    "successful": "successful",
    "success": "successful",
    "completed": "successful",
    "complete": "successful",
    "paid": "successful",
    "received": "successful",
    "approved": "successful",
    "credited": "successful",
    "pending": "pending",
    "processing": "pending",
    "in progress": "pending",
    "failed": "failed",
    "declined": "failed",
    "rejected": "failed",
    "cancelled": "failed",
    "canceled": "failed",
    "کامیاب": "successful",
    "مکمل": "successful",
    "موصول": "successful",
    "ادا": "successful",
    "زیر کار": "pending",
    "ناکام": "failed",
    "مسترد": "failed",
}
LABELS: dict[str, list[str]] = {
    "sender": [r"sender", r"from", r"paid\s*by", r"payer", r"بھیجنے\s*والا", r"مرسل"],
    "receiver": [
        r"receiver",
        r"recipient",
        r"beneficiary",
        r"account\s*title",
        r"وصول\s*کنندہ",
        r"موصول\s*کنندہ",
    ],
    "transaction_id": [
        r"transaction\s*(?:id|no\.?|number|ref)",
        r"txn\s*(?:id|no\.?)?",
        r"trx\s*id",
        r"ٹرانزیکشن",
    ],
    "reference": [r"reference\s*(?:no\.?|number)?", r"ref\s*(?:no\.?|number|id)?", r"حوالہ"],
    "date": [r"date", r"تاریخ"],
    "time": [r"time", r"وقت"],
    "organization": [
        r"bank",
        r"wallet",
        r"organization",
        r"merchant",
        r"company",
        r"بینک",
        r"والٹ",
    ],
}


def _norm_amount(raw: str) -> str | None:
    try:
        value = float(raw.replace(",", ""))
    except ValueError:
        return None
    return f"{value:.2f}"


def _find_field_value(
    regions: list[dict[str, Any]], idx: int, pattern: str
) -> tuple[str, list[int], float] | None:
    reg = regions[idx]
    text = reg["text"]
    m = re.match(rf"^\s*(?:{pattern})\s*(?:[:#\-]\s*)?(.*)$", text, re.I)
    if not m:
        return None
    remainder = m.group(1).strip()
    if remainder:
        return remainder, list(reg["bbox"]), float(reg["ocr_confidence"])
    lb = reg["bbox"]
    best = None
    for other in regions:
        if other is reg:
            continue
        ob = other["bbox"]
        same_row = abs(((ob[1] + ob[3]) / 2) - ((lb[1] + lb[3]) / 2)) <= max(
            18, (lb[3] - lb[1]) * 0.7
        )
        if same_row and ob[0] >= lb[2] - 4 and ob[0] - lb[2] < 260:
            cand = (0, ob[0], other)
        elif 0 < ob[1] - lb[3] <= 75 and abs(ob[0] - lb[0]) <= 80:
            cand = (1, ob[1], other)
        else:
            continue
        if best is None or cand[:2] < best[:2]:
            best = cand
    if best is None:
        return None
    val = best[2]
    return val["text"], list(val["bbox"]), float(val["ocr_confidence"])


def _field(
    value: str, bbox: list[int], conf: float, label_bbox: list[int] | None = None
) -> dict[str, Any]:
    return {
        "value": value,
        "bbox": bbox,
        "label_bbox": label_bbox,
        "ocr_confidence": round(conf, 4),
        "confidence_kind": "ocr_only_not_fraud",
    }


def _extract_fields(regions: list[dict[str, Any]]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for field_name, patterns in LABELS.items():
        for idx, reg in enumerate(regions):
            for pat in patterns:
                found = _find_field_value(regions, idx, pat)
                if found:
                    value, bbox, conf = found
                    if field_name == "date":
                        dm = DATE_RE.search(value)
                        if dm:
                            value = dm.group(1)
                    fields[field_name] = _field(
                        value.strip(" :#-")[:160], bbox, conf, list(reg["bbox"])
                    )
                    break
            if field_name in fields:
                break
    for reg in regions:
        if "transaction_id" not in fields:
            m = re.search(r"\b(?:TXN|TRX|SIM|AI-SYN)[-_][A-Z0-9-]{4,28}\b", reg["text"], re.I)
            if m:
                fields["transaction_id"] = _field(
                    m.group(0), list(reg["bbox"]), float(reg["ocr_confidence"])
                )
        if "date" not in fields:
            m = DATE_RE.search(reg["text"])
            if m:
                fields["date"] = _field(m.group(1), list(reg["bbox"]), float(reg["ocr_confidence"]))
        if "time" not in fields:
            m = TIME_RE.search(reg["text"])
            if m and not re.search(r"[0-9]{4}-[0-9]{2}", reg["text"]):
                fields["time"] = _field(m.group(0), list(reg["bbox"]), float(reg["ocr_confidence"]))
    return fields


def _currency_from(text: str) -> str | None:
    m = CURRENCY_RE.search(text)
    if not m:
        return None
    token = (m.group(1) or m.group(2) or "").upper().rstrip(".")
    return CURRENCY_ALIASES.get(token, CURRENCY_ALIASES.get(token + ".", token))


def _extract_amounts(regions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    amounts = []
    for reg in regions:
        text = reg["text"]
        cur = _currency_from(text)
        if cur is None or any(
            k in text.lower() for k in ("transaction", "reference", "txn", "trx", "date", "time")
        ):
            continue
        for m in AMOUNT_RE.finditer(text):
            norm = _norm_amount(m.group(1))
            if norm is None or len(m.group(1).replace(",", "").split(".")[0]) > 9:
                continue
            amounts.append(
                {
                    "value": norm,
                    "currency": cur,
                    "raw": m.group(1),
                    "bbox": list(reg["bbox"]),
                    "ocr_confidence": reg["ocr_confidence"],
                    "bbox_height": reg["bbox"][3] - reg["bbox"][1],
                }
            )
    amounts.sort(key=lambda a: (a["bbox_height"], a["ocr_confidence"]), reverse=True)
    return amounts[:8]


def _extract_status(regions: list[dict[str, Any]]) -> dict[str, Any] | None:
    for reg in regions:
        low = reg["text"].lower()
        for word, norm in STATUS_WORDS.items():
            if word in low:
                return {
                    "value": reg["text"],
                    "normalized": norm,
                    "bbox": list(reg["bbox"]),
                    "ocr_confidence": reg["ocr_confidence"],
                }
    return None


def _extract_banks(regions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pat = re.compile(
        r"\b(?:bank|wallet|easypaisa|jazzcash|nayapay|sadapay|upaisa|binance|paypal|stripe|payoneer)\b",
        re.I,
    )
    found: list[dict[str, Any]] = []
    for reg in regions:
        text = reg["text"]
        low = text.lower()
        if re.search(r"\b(?:payment|payment status|payment successful|payment received)\b", low):
            continue
        if pat.search(text) or ("بینک" in text) or ("والٹ" in text):
            found.append(
                {"value": text, "bbox": list(reg["bbox"]), "ocr_confidence": reg["ocr_confidence"]}
            )
    return found[:6]


def _finalize_fields(regions: list[dict[str, Any]]) -> dict[str, Any]:
    fields = _extract_fields(regions)
    amounts = _extract_amounts(regions)
    fields["amounts"] = amounts
    if amounts:
        fields["amount"] = _field(
            amounts[0]["value"], amounts[0]["bbox"], amounts[0]["ocr_confidence"]
        )
        fields["currency"] = _field(
            amounts[0]["currency"], amounts[0]["bbox"], amounts[0]["ocr_confidence"]
        )
    status = _extract_status(regions)
    if status:
        fields["status"] = _field(status["value"], status["bbox"], status["ocr_confidence"])
        fields["status"]["normalized"] = status["normalized"]
    banks = _extract_banks(regions)
    fields["banks_wallets"] = banks
    if "organization" not in fields:
        header = next(
            (r for r in regions if r["bbox"][1] < 180 and r["bbox"][3] - r["bbox"][1] >= 20), None
        )
        if header and not re.search(
            r"demo receipt|payment|successful|received", header["text"], re.I
        ):
            fields["organization"] = _field(
                header["text"], list(header["bbox"]), header["ocr_confidence"]
            )
    if "date" in fields and "time" in fields:
        fields["timestamp"] = {
            "value": f"{fields['date']['value']}T{fields['time']['value']}",
            "bbox": _union([fields["date"]["bbox"], fields["time"]["bbox"]]),
            "ocr_confidence": min(
                fields["date"]["ocr_confidence"], fields["time"]["ocr_confidence"]
            ),
            "confidence_kind": "ocr_only_not_fraud",
        }
    return fields


def analyze_ocr(
    path: Path, languages: str = "mixed", models_dir: str | None = None
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema": "image-ocr-1",
        "available": False,
        "reason": None,
        "languages_requested": languages,
        "engines": [],
        "regions": [],
        "fields": {},
        "ocr_mean_confidence": None,
        "confidence_note": "OCR confidence only; never a fraud or authenticity probability.",
    }
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        result["reason"] = "file_missing_or_too_large"
        return result
    try:
        from PIL import Image, ImageFile

        ImageFile.LOAD_TRUNCATED_IMAGES = False
        with Image.open(path) as img:
            w, h = img.size
            if w <= 0 or h <= 0 or w > MAX_DIM or h > MAX_DIM or w * h > MAX_PIXELS:
                result["reason"] = "image_dimensions_exceed_limit"
                return result
            img.verify()
    except Exception:
        result["reason"] = "invalid_or_unsafe_image"
        return result
    regions: list[dict[str, Any]] = []
    engines: list[dict[str, Any]] = []
    if languages in {"en", "ur", "mixed"}:
        r_regions, r_status = _run_rapid(path)
        regions = _merge_regions(regions, r_regions)
        engines.append(
            {"engine": "rapidocr-ppocr-onnx", "status": r_status, "regions": len(r_regions)}
        )
        if languages in {"ur", "mixed"}:
            e_regions, e_status = _run_easy_urdu(path, _models_dir(models_dir))
            regions = _merge_regions(regions, e_regions)
            engines.append(
                {"engine": "easyocr-arabic-urdu", "status": e_status, "regions": len(e_regions)}
            )
    else:
        result["reason"] = "unsupported_language_mode"
        return result
    regions = regions[:MAX_REGIONS]
    result["regions"] = regions
    result["engines"] = engines
    result["available"] = bool(regions)
    if not regions:
        result["reason"] = (
            "no_ocr_engine_available"
            if all(e["status"] in {"unavailable", "weights_not_installed"} for e in engines)
            else "no_text_detected"
        )
    result["ocr_mean_confidence"] = (
        round(sum(float(r["ocr_confidence"]) for r in regions) / len(regions), 4)
        if regions
        else None
    )
    result["fields"] = _finalize_fields(regions)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--languages", default="mixed", choices=["en", "ur", "mixed"])
    parser.add_argument("--models-dir", default=None)
    args = parser.parse_args(argv)
    print(json.dumps(analyze_ocr(Path(args.path), args.languages, args.models_dir), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
# END_OCR7
