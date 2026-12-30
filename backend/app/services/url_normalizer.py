"""URL obfuscation reversal for matching only (never for fetching)."""

from __future__ import annotations

import re

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_SCHEME_OBF_RE = re.compile(r"\bh[tx]{2}(p)?(s)?\s*(?::|\[:\])\s*//", re.IGNORECASE)
_DOT_PATTERNS = (
    re.compile(r"\s*\[\s*\.\s*\]\s*"),
    re.compile(r"\s*\(\s*\.\s*\)\s*"),
    re.compile(r"\s*\{\s*\.\s*\}\s*"),
    re.compile(r"\s+dot\s+", re.IGNORECASE),
    re.compile(r"\s*\[\s*dot\s*\]\s*", re.IGNORECASE),
)
_SLASH_OBF_RE = re.compile(r"\s*\[\s*/\s*\]\s*")
_COLON_OBF_RE = re.compile(r"\s*\[\s*:\s*\]\s*")


def deobfuscate_url_text(text: str) -> str:
    out = _SCHEME_OBF_RE.sub(lambda m: "https://" if m.group(2) else "http://", text)
    for pattern in _DOT_PATTERNS:
        out = pattern.sub(".", out)
    out = _SLASH_OBF_RE.sub("/", out)
    out = _COLON_OBF_RE.sub(":", out)
    return out


def extract_urls(text: str) -> list[str]:
    return _URL_RE.findall(deobfuscate_url_text(text))


def normalize_url_for_matching(url: str) -> str:
    return deobfuscate_url_text(url).strip().rstrip(".,);]")
