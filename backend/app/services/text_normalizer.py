"""Input normalization for evasion-resistant rule matching (W5).

Produces a small set of deterministic variants:
- normalized: NFKC, casefolded, format/zero-width characters stripped
- skeleton: homoglyphs folded, leet mapped inside words, letter runs squashed
- compact: single-letter runs joined ("o t p" -> "otp")

Rules score once if they match any variant, so variants cannot inflate score.
"""

from __future__ import annotations

import re
import unicodedata

_SPACE_RE = re.compile(r"\s+")
_LEET = str.maketrans(
    {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"}
)
_HOMOGLYPHS = str.maketrans(
    {
        # Cyrillic
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "у": "y",
        "х": "x",
        "і": "i",
        "ј": "j",
        "м": "m",
        "т": "t",
        "н": "h",
        "к": "k",
        "в": "b",
        "ѕ": "s",
        "ԁ": "d",
        "ӏ": "l",
        "ԛ": "q",
        "ԝ": "w",
        # Greek
        "α": "a",
        "ο": "o",
        "ρ": "p",
        "ε": "e",
        "ι": "i",
        "κ": "k",
        "ν": "v",
        "τ": "t",
        "υ": "u",
        "χ": "x",
        "η": "n",
        "μ": "u",
        # Latin lookalikes
        "ı": "i",
        "ł": "l",
        "ø": "o",
        "đ": "d",
        "ħ": "h",
    }
)
_RUN_RE = re.compile(r"(.)\1{1,}")
_SINGLE_LETTERS_RE = re.compile(r"(?<![a-z0-9])(?:[a-z] ){2,}[a-z](?![a-z0-9])")
_DOTTED_RE = re.compile(r"(?<![a-z0-9])(?:[a-z][._\-*]){2,}[a-z](?![a-z0-9])")


def normalize_text(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    stripped = "".join(ch for ch in folded if unicodedata.category(ch) != "Cf")
    return _SPACE_RE.sub(" ", stripped).strip()


def _leet_word(match: re.Match[str]) -> str:
    word = match.group(0)
    if not any(ch.isalpha() for ch in word):
        return word
    return word.translate(_LEET)


def skeleton_text(text: str) -> str:
    folded = normalize_text(text).translate(_HOMOGLYPHS)
    return re.sub(r"[a-z0-9@$]+", _leet_word, folded)


def squash_text(text: str) -> str:
    return _RUN_RE.sub(r"\1", skeleton_text(text))


def _join_spaced_letters(match: re.Match[str]) -> str:
    return re.sub(r"[\s._\-*]", "", match.group(0))


def compact_text(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    stripped = "".join(ch for ch in folded if unicodedata.category(ch) != "Cf")
    translated = stripped.translate(_HOMOGLYPHS)
    joined = _SINGLE_LETTERS_RE.sub(_join_spaced_letters, translated)
    joined = _DOTTED_RE.sub(_join_spaced_letters, joined)
    return _SPACE_RE.sub(" ", joined).strip()


_SAFE_PATTERNS = [
    re.compile(
        r"(?:او\s*ٹی\s*پی|اوٹیپی|کوڈ|پن|پاس\s*ورڈ)[^۔.!?\n]{0,40}(?:شیئر|بتا|بھیج)\s*(?:نہ|مت)\s*کریں?"
    ),
    re.compile(
        r"\bi\s+(?:have\s+)?(?:sent|shared|showed|gave|forwarded|told)\b[^.!?]{0,40}"
        r"\b(?:otp|code|pin|password)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:never|do\s+not|don'?t|kabhi|never\s+ever)\s+(?:share|give|send|disclose|tell)\b"
        r"[^.!?]{0,40}\b(?:otp|code|pin|password)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:otp|code|pin|password)\b[^.!?]{0,25}\b(?:share|batao|bhejein|bhejna|batana)"
        r"\s*(?:na|mat|nhi|nahi|nahin)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:کبھی|ہرگز)[^۔.!?]{0,40}(?:او\s*ٹی\s*پی|کوڈ|پن|پاس\s*ورڈ)[^۔.!?]{0,25}"
        r"(?:شیئر\s*نہ|کسی\s*کو\s*نہ)"
    ),
    re.compile(
        r"(?:او\s*ٹی\s*پی|کوڈ|پن|پاس\s*ورڈ)[^۔.!?]{0,25}(?:کبھی|کسی\s*کو\s*نہ)"
        r"[^۔.!?]{0,15}(?:شیئر\s*نہ|نہ\s*شیئر|نہ\s*بتا)"
    ),
    re.compile(
        r"\b(?:share|send|tell|disclose|give|forward|batao|batana|batayein|bhejo|bhejein|bhejna)\b"
        r"[^.!?\n]{0,25}\b(?:na|mat|nahi|nahin|nhi)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:never|do\s+not|don'?t|kabhi|kisi\s+ko|kisi\s+ke\s+sath|na|mat)\b"
        r"[^.!?\n]{0,45}\b(?:share|send|tell|disclose|batao|batana|batayein|bhejo|bhejein|bhejna)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:شیئر|بتا|بھیج|فراہم)[^۔.!?\n]{0,18}(?<![\u0600-\u06FF])(?:نہ|مت)(?![\u0600-\u06FF])"
    ),
    re.compile(
        r"(?<![\u0600-\u06FF])(?:نہ|مت)(?![\u0600-\u06FF])[^۔.!?\n]{0,18}(?:شیئر|بتا|بھیج|فراہم)"
    ),
    re.compile(
        r"\b(?:no|not|never|without)\s+(?:any\s+)?(?:delivery\s+|customs\s+|processing\s+|service\s+|extra\s+)?"
        r"(?:fee|charge|payment)\b[^.!?\n]{0,30}",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:koi|koyi)\s+(?:fee|charge|payment)\s+(?:nahi|nahin|nhi)\b[^.!?\n]{0,25}",
        re.IGNORECASE,
    ),
    re.compile(r"(?:کوئی\s+)?(?:فیس|چارجز|ادائیگی)\s+نہیں[^۔.!?\n]{0,25}"),
]


def strip_safe_context(text: str) -> str:
    """Remove clearly self-disclosing or safety-advice clauses before rule matching."""
    out = text
    for pattern in _SAFE_PATTERNS:
        out = pattern.sub(" ", out)
    return out


def variants(text: str) -> list[str]:
    base = normalize_text(text)
    skel = skeleton_text(text)
    squash = squash_text(text)
    comp = compact_text(text)
    out: list[str] = []
    for value in (base, skel, squash, comp):
        if value and value not in out:
            out.append(value)
    return out
