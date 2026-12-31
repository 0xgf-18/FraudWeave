"""Import permitted external corpus sources. Network OFF by default; allow-listed data-only downloads only. Never opens/fetches submitted malicious URLs."""
from __future__ import annotations
import argparse, csv, hashlib, io, json, re, sys, urllib.request, zipfile
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CORPUS_ROOT, RAW_DIR, host_group_key, near_duplicate_key, rel, sha256_bytes, sha256_file, stable_id, write_jsonl  # noqa: E402

IMPORTED_DIR = CORPUS_ROOT / "imported"
ENDPOINTS = {
    "uci_sms_spam": "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip",
    "openphish": "https://openphish.com/feed.txt",
    "zenodo_roman_urdu_phishing": "https://zenodo.org/records/21810885/files/phishing_dataset_1000.xlsx?download=1",
    "tranco": "https://tranco-list.eu/download/WNVV9/1000000",
}
URL_RE = re.compile(r"https?://[^\s<>\"',]+", re.I)


def split_for_group(group: str, seed: str = "") -> str:
    bucket = int(hashlib.sha256((seed + "|" + group).encode()).hexdigest()[:8], 16) % 100
    return "train" if bucket < 70 else "validation" if bucket < 85 else "locked_eval"


def row(track: str, source_id: str, group: str, item_seed: str, **extra: Any) -> dict[str, Any]:
    return {"item_id": stable_id(track[:3], source_id, item_seed), "track": track,
            "split": extra.pop("split", split_for_group(group, source_id)),
            "group_id": f"{source_id}:{group}", "source_id": source_id,
            "provenance": f"imported:{source_id}", **extra}


def read_texts(raw: Path) -> list[tuple[str, str]]:
    """Return (name, text) including zip members as text/simple csv."""
    out: list[tuple[str, str]] = []
    for p in sorted(raw.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                for name in z.namelist():
                    base_name = Path(name).name.lower()
                    if base_name in {"smsspamcollection", "readme"} and base_name == "readme":
                        continue
                    if base_name.endswith((".txt", ".tsv", ".csv")) or base_name == "smsspamcollection":
                        out.append((name, z.read(name).decode("utf-8", "replace")))
        elif p.suffix.lower() in {".txt", ".tsv", ".csv", ".jsonl"}:
            out.append((p.name, p.read_text(encoding="utf-8", errors="replace")))
    return out
def _label(value: str, benign_words: set[str]) -> str:
    v = value.strip().casefold()
    return "benign" if v in benign_words else "scam"


def import_messages(source_id: str, raw: Path, limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    benign = {"ham", "0", "benign", "legit", "legitimate", "false", "not_spam"}
    if source_id == "zenodo_roman_urdu_phishing" and any(raw.rglob("*.xlsx")):
        import openpyxl
        for xp in sorted(raw.rglob("*.xlsx")):
            wb = openpyxl.load_workbook(xp, read_only=True, data_only=True)
            ws = wb[wb.sheetnames[0]]
            header = [str(c or "").strip().casefold() for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
            ti = header.index("raw_text") if "raw_text" in header else 0
            li = header.index("labels") if "labels" in header else 1
            si = header.index("source_type") if "source_type" in header else None
            for rec in ws.iter_rows(min_row=2, values_only=True):
                if len(rows) >= limit or rec is None:
                    break
                msg = " ".join(str(rec[ti] or "").split())
                if not msg:
                    continue
                lab = _label(str(rec[li]), benign) if str(rec[li]).strip() not in {"1", "1.0"} else "scam"
                category = str(rec[si]).strip() if si is not None and si < len(rec) and rec[si] else "roman_urdu_phishing"
                key = near_duplicate_key(msg)
                group = "tpl_" + hashlib.sha256(" ".join(key.split()[:6]).encode()).hexdigest()[:10]
                rows.append(row("messages", source_id, group, f"{xp.name}:{rec[0]}:{msg}", doc=xp.name, text=msg,
                                label=lab, language="roman_urdu", category=category, dedupe_key=key,
                                license="CC BY 4.0 (Zenodo 21810885)",
                                provenance="imported:zenodo_roman_urdu_phishing:CC-BY-4.0:not_redistributed"))
        return rows
    for name, text in read_texts(raw):
        if source_id == "uci_sms_spam":
            pairs = []
            for line in text.splitlines():
                if "\t" in line:
                    lab, msg = line.split("\t", 1)
                    pairs.append((lab, msg))
        else:
            pairs = []
            try:
                sample = text[:2048]
                delim = "\t" if "\t" in sample else ","
                rdr = csv.DictReader(io.StringIO(text), delimiter=delim)
                for rec in rdr:
                    low = {str(k).strip().casefold(): v for k, v in rec.items() if k}
                    msg = next((low[k] for k in ("text", "message", "sms", "body", "content") if low.get(k)), "")
                    lab = next((low[k] for k in ("label", "class", "category", "spam", "target") if low.get(k) is not None), "scam")
                    if str(msg).strip():
                        pairs.append((str(lab), str(msg)))
            except csv.Error:
                pairs = []
            if not pairs:
                for line in text.splitlines():
                    parts = line.split("\t")
                    if len(parts) >= 2:
                        pairs.append((parts[-1], "\t".join(parts[:-1])))
        for lab, msg in pairs:
            msg = " ".join(msg.split())
            if not msg or len(rows) >= limit:
                continue
            key = near_duplicate_key(msg)
            category = "phishing_sms" if source_id != "uci_sms_spam" else ("spam" if _label(lab, benign) == "scam" else "ham")
            group = "tpl_" + hashlib.sha256(" ".join(key.split()[:5]).encode()).hexdigest()[:10]
            rows.append(row("messages", source_id, group, msg, doc=name, text=msg, label=_label(lab, benign),
                            language="roman_urdu" if source_id != "uci_sms_spam" else "en",
                            category=category, dedupe_key=key, license="see corpus/sources.json",
                            provenance=f"imported:{source_id}:licensed_raw_not_redistributed"))
    return rows
def registrable(host: str) -> str:
    parts = host.lower().strip(".").split(".")
    if len(parts) >= 3 and parts[-2] in {"com", "gov", "org", "net"} and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def import_urls(source_id: str, raw: Path, limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name, text in read_texts(raw):
        for line in text.splitlines():
            if len(rows) >= limit:
                break
            url = ""
            if source_id == "tranco":
                bits = [b.strip() for b in line.split(",")]
                if len(bits) >= 2 and "." in bits[1] and " " not in bits[1]:
                    url = "https://" + bits[1] + "/"
            else:
                m = URL_RE.search(line)
                if m:
                    url = m.group(0).rstrip(".,);]\"'")
            if not url:
                continue
            from urllib.parse import urlsplit
            try:
                host = (urlsplit(url).hostname or "").lower()
            except ValueError:
                continue
            if not host:
                continue
            label = "benign" if source_id == "tranco" else "malicious"
            dm = re.search(r"(20\d\d)[-/](\d\d)[-/]\d\d", line)
            month = f"{dm.group(1)}-{dm.group(2)}" if dm else "unknown"
            rows.append(row("urls", source_id, host_group_key(host), url, doc=name, url=url, label=label,
                            category=f"{source_id}_{'legit' if label == 'benign' else 'threat'}",
                            first_seen=month, provenance=f"imported:{source_id}:raw_not_redistributed",
                            license="see corpus/sources.json"))
    return rows
def dhash(path: Path) -> str | None:
    try:
        from PIL import Image
        with Image.open(path) as im:
            g = im.convert("L").resize((9, 8))
            px = list(g.getdata())
            bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
            return f"{int(bits, 2):016x}"
    except Exception:
        return None


def import_images(source_id: str, raw: Path, limit: int) -> list[dict[str, Any]]:
    index = raw / "index.csv"
    if not index.exists():
        return []
    rows: list[dict[str, Any]] = []
    for rec in csv.DictReader(index.open(encoding="utf-8")):
        if len(rows) >= limit:
            break
        low = {str(k).strip().casefold(): (v or "").strip() for k, v in rec.items() if k}
        candidate = (raw / low.get("path", "")).resolve()
        if not candidate.is_file() or raw.resolve() not in candidate.parents:
            continue
        group = low.get("group_id") or source_id + "_group"
        split = low.get("split") or split_for_group(group, source_id)
        mask = (raw / low["mask_path"]).resolve() if low.get("mask_path") else None
        if mask is not None and (not mask.is_file() or raw.resolve() not in mask.parents):
            mask = None
        def _safe_rel(p: Path) -> str:
            try:
                return rel(p)
            except ValueError:
                return p.as_posix()
        rows.append(row("images", source_id, group, str(candidate), split=split,
                        path=_safe_rel(candidate), sha256=sha256_file(candidate), dhash=dhash(candidate),
                        mask_path=_safe_rel(mask) if mask else None,
                        ground_truth={"ai_generated": low.get("ai_generated", "false").lower() in {"1", "true", "yes"},
                                      "is_manipulated": low.get("is_manipulated", "false").lower() in {"1", "true", "yes"},
                                      "label": low.get("label", "")},
                        c2pa_present=low.get("c2pa_present", "false").lower() in {"1", "true", "yes"},
                        license=low.get("license", "see upstream"), provenance=f"imported:{source_id}:raw_not_redistributed"))
    return rows
MESSAGE_SOURCES = {"uci_sms_spam", "zenodo_roman_urdu_phishing"}
URL_SOURCES = {"phishtank", "openphish", "urlhaus", "tranco"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", action="append", required=True)
    ap.add_argument("--raw-dir", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--allow-network", action="store_true")
    ap.add_argument("--accept-licenses", action="store_true")
    args = ap.parse_args(argv)
    summary: dict[str, int] = {}
    for source in args.source:
        raw = (args.raw_dir / source) if args.raw_dir else (RAW_DIR / source)
        raw.mkdir(parents=True, exist_ok=True)
        endpoints = dict(ENDPOINTS)
        import os
        if os.environ.get("CORPUS_ZENODO_URL"):
            endpoints["zenodo_roman_urdu_phishing"] = os.environ["CORPUS_ZENODO_URL"]
        if os.environ.get("CORPUS_TRANCO_URL"):
            endpoints["tranco"] = os.environ["CORPUS_TRANCO_URL"]
        if not any(raw.iterdir()) and args.allow_network and args.accept_licenses and source in endpoints:
            req = urllib.request.Request(endpoints[source], headers={"User-Agent": "ScamStopCorpusImporter/1.0 (data-only; no page rendering)"})
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - allow-listed data endpoints
                data = resp.read(32 * 1024 * 1024)
            if ".xlsx" in endpoints[source].lower():
                filename = "download.xlsx"
            elif source == "tranco":
                filename = "download.csv"
            else:
                filename = "download.zip" if data[:2] == b"PK" else "download.txt"
            (raw / filename).write_bytes(data)
        if not any(raw.iterdir()):
            print(f"{source}: raw directory empty; drop licensed files into {raw} (network disabled or not allow-listed)")
            summary[source] = 0
            continue
        if source in MESSAGE_SOURCES:
            rows = import_messages(source, raw, args.limit)
        elif source in URL_SOURCES:
            rows = import_urls(source, raw, args.limit)
        else:
            rows = import_images(source, raw, args.limit)
        out = IMPORTED_DIR / f"{source}.jsonl"
        write_jsonl(out, rows)
        summary[source] = len(rows)
        print(f"{source}: imported {len(rows)} -> {rel(out)}")
    return 0 if all(v >= 0 for v in summary.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
