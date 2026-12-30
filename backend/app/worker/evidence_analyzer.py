"""Isolated single-job evidence analyzer (W6).

Runs as a standalone process with no DB, auth, or network imports. Reads one
quarantined file, verifies its magic bytes against declared media type, extracts
bounded structural metadata, and prints JSON. Never executes file content.
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

MAX_BYTES = 6 * 1024 * 1024
SUPPORTED = {"image/png", "image/jpeg", "text/plain", "application/pdf"}


def _png_meta(data: bytes) -> dict[str, Any]:
    if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {"valid": False, "reason": "invalid_png_signature"}
    width, height = struct.unpack(">II", data[16:24])
    return {"valid": True, "metadata": {"width": width, "height": height}}


def _jpeg_meta(data: bytes) -> dict[str, Any]:
    if len(data) < 4 or not data.startswith(b"\xff\xd8"):
        return {"valid": False, "reason": "invalid_jpeg_signature"}
    pos = 2
    steps = 0
    while pos + 4 <= len(data) and steps < 256:
        steps += 1
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        seg_len = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        if seg_len < 2:
            break
        if marker in (0xC0, 0xC1, 0xC2) and pos + 9 <= len(data):
            height, width = struct.unpack(">HH", data[pos + 5 : pos + 9])
            return {"valid": True, "metadata": {"width": width, "height": height}}
        pos += 2 + seg_len
    return {"valid": True, "metadata": {}}


def analyze_bytes(data: bytes, declared_media_type: str) -> dict[str, Any]:
    digest = hashlib.sha256(data).hexdigest()
    result: dict[str, Any] = {
        "valid": False,
        "reason": None,
        "declared_media_type": declared_media_type,
        "detected_media_type": None,
        "sha256": digest,
        "size_bytes": len(data),
        "metadata": {},
    }
    if declared_media_type not in SUPPORTED:
        result["reason"] = "unsupported_media_type"
        return result
    if len(data) > MAX_BYTES:
        result["reason"] = "file_too_large"
        return result
    if declared_media_type == "image/png":
        parsed = _png_meta(data)
        result["detected_media_type"] = "image/png" if parsed["valid"] else None
    elif declared_media_type == "image/jpeg":
        parsed = _jpeg_meta(data)
        result["detected_media_type"] = "image/jpeg" if parsed["valid"] else None
    elif declared_media_type == "application/pdf":
        ok = data.startswith(b"%PDF-") and b"%%EOF" in data[-2048:]
        parsed = {"valid": ok, "metadata": {}}
        result["detected_media_type"] = "application/pdf" if ok else None
        if not ok:
            parsed["reason"] = "invalid_pdf_structure"
    else:
        try:
            text = data.decode("utf-8")
            parsed = {
                "valid": "\x00" not in text,
                "metadata": {"chars": len(text), "lines": len(text.splitlines())},
            }
            if not parsed["valid"]:
                parsed["reason"] = "binary_nul_in_text"
        except UnicodeDecodeError:
            parsed = {"valid": False, "reason": "text_not_utf8", "metadata": {}}
        result["detected_media_type"] = "text/plain" if parsed["valid"] else None
    result["valid"] = bool(parsed["valid"])
    if parsed.get("reason"):
        result["reason"] = parsed["reason"]
    result["metadata"] = parsed.get("metadata", {})
    return result


def analyze_file(path: Path, declared_media_type: str) -> dict[str, Any]:
    if not path.is_file():
        return {"valid": False, "reason": "file_missing", "sha256": None, "size_bytes": 0}
    with path.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    return analyze_bytes(data, declared_media_type)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(json.dumps({"valid": False, "reason": "usage_path_media_type"}))
        return 2
    result = analyze_file(Path(args[0]), args[1])
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
