"""Shared helpers for the reproducible ScamStop evaluation corpus."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Iterable

CORPUS_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = CORPUS_ROOT.parent
RAW_DIR = CORPUS_ROOT / "raw"
DATA_DIR = CORPUS_ROOT / "data"
TRUTH_DIR = CORPUS_ROOT / "ground_truth"
REPORTS_DIR = CORPUS_ROOT / "reports"
LOCK_FILE = CORPUS_ROOT / "locked_eval.sha256.json"
SPLITS = ("train", "validation", "locked_eval")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def host_group_key(host: str) -> str:
    """Domain-leakage grouping key; multi-tenant hosting subdomains stay distinct."""
    h = (host or "").lower().strip(".")
    if h.startswith("www."):
        h = h[4:]
    parts = h.split(".")
    multi_tenant = {"blogspot.com", "github.io", "gitbook.io", "pages.dev", "vercel.app", "netlify.app",
                    "web.app", "firebaseapp.com", "appspot.com", "herokuapp.com", "wordpress.com", "weebly.com"}
    for suffix in multi_tenant:
        if h.endswith("." + suffix):
            return h
    cc2 = {"co.uk", "co.jp", "com.pk", "org.pk", "gov.pk", "edu.pk", "com.au", "co.in", "com.br", "co.za", "com.sg", "com.my"}
    if len(parts) >= 3 and ".".join(parts[-2:]) in cc2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else h


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
    return count


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rel(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT).as_posix()


def canonical_text(text: str) -> str:
    return " ".join(text.casefold().split())


def near_duplicate_key(text: str) -> str:
    """Normalize common SMS obfuscation/spacing for near-duplicate checks."""
    import re
    import unicodedata

    folded = unicodedata.normalize("NFKC", text).casefold()
    folded = "".join(ch for ch in folded if unicodedata.category(ch) != "Cf")
    folded = re.sub(r"https?://\S+", "<url>", folded)
    folded = re.sub(r"\d+", "<num>", folded)
    folded = re.sub(r"[^a-z\u0600-\u06ff<>]+", " ", folded)
    return " ".join(folded.split())


def assert_locked_not_tuned(split_dir: str) -> None:
    """Training/tuning code must never read the locked evaluation split."""
    if os.environ.get("CORPUS_ALLOW_LOCKED") == "1" and split_dir != "locked_eval":
        raise RuntimeError("CORPUS_ALLOW_LOCKED only valid for evaluation runner, not training")
