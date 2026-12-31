"""Build normalized corpus manifest, deduplicate, enforce split isolation, freeze locked set."""
from __future__ import annotations
import argparse, hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CORPUS_ROOT, LOCK_FILE, REPORTS_DIR, TRUTH_DIR, canonical_text, host_group_key, near_duplicate_key, read_jsonl, rel, sha256_bytes, write_jsonl  # noqa: E402

IMPORTED_DIR = CORPUS_ROOT / "imported"
MANIFEST = CORPUS_ROOT / "manifest.json"
TRACKS = ("messages", "urls", "websites", "images", "payment_screenshots")


def canonical_item(item: dict[str, Any]) -> str:
    return json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def item_hash(item: dict[str, Any]) -> str:
    return sha256_bytes(canonical_item(item).encode("utf-8"))


def load_items(include_imported: bool = False, truth_dirs: list[Path] | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    paths: list[Path] = []
    for d in (truth_dirs or [TRUTH_DIR]):
        paths.extend(sorted(Path(d).glob("*.jsonl")))
    if include_imported:
        paths.extend(sorted(IMPORTED_DIR.glob("*.jsonl")))
    for path in paths:
        for row in read_jsonl(path):
            row.setdefault("license", "see corpus/sources.json")
            row.setdefault("provenance", "unknown")
            items.append(row)
    return items


def content_key(item: dict[str, Any]) -> str:
    if item.get("sha256"):
        return f"{item['track']}:file:" + str(item["sha256"])
    track = item["track"]
    if track == "messages":
        return "msg:" + canonical_text(item.get("text", ""))
    if track == "urls":
        return "url:" + str(item.get("url", "")).strip().lower()
    if track == "websites":
        return "web:" + str(item.get("html_sha256") or item.get("url", ""))
    return "id:" + str(item.get("item_id"))


def dhash_from_path(path: str) -> str | None:
    try:
        from PIL import Image
        with Image.open(path) as im:
            g = im.convert("L").resize((9, 8))
            px = list(g.getdata())
            bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
            return f"{int(bits, 2):016x}"
    except Exception:
        return None


def hamming(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()
SPLIT_PRIORITY = {"locked_eval": 0, "validation": 1, "train": 2}


def reconcile_host_splits(items: list[dict[str, Any]]) -> None:
    """Keep host/domain in one split across feeds and local fixtures; local fixture split wins."""
    from urllib.parse import urlsplit
    local_host_splits: dict[str, set[str]] = defaultdict(set)
    for item in items:
        if item.get("track") in {"urls", "websites"} and str(item.get("source_id", "")).startswith("local_"):
            host = host_group_key(urlsplit(str(item.get("url") or "")).hostname or "")
            if host:
                local_host_splits[host].add(item["split"])
    target: dict[str, str] = {}
    for item in items:
        if item.get("track") not in {"urls", "websites"}:
            continue
        host = host_group_key(urlsplit(str(item.get("url") or "")).hostname or "")
        if not host:
            continue
        if host in local_host_splits and len(local_host_splits[host]) == 1:
            target[host] = next(iter(local_host_splits[host]))
        elif host not in target:
            bucket = int(hashlib.sha256(f"host|{host}".encode()).hexdigest()[:8], 16) % 100
            target[host] = "train" if bucket < 70 else "validation" if bucket < 85 else "locked_eval"
    for item in items:
        if item.get("track") in {"urls", "websites"}:
            host = host_group_key(urlsplit(str(item.get("url") or "")).hostname or "")
            if host in target:
                item["split"] = target[host]


def process(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reconcile_host_splits(items)
    items = sorted(items, key=lambda r: (r["track"], SPLIT_PRIORITY.get(r["split"], 9), r["item_id"]))
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, str]] = []
    seen_exact: dict[str, str] = {}
    seen_near_text: dict[str, str] = {}
    seen_image_hashes: dict[str, tuple[str, str]] = {}
    for item in items:
        if item.get("track") not in TRACKS:
            raise ValueError(f"unknown track {item.get('track')!r}")
        if item.get("split") not in SPLIT_PRIORITY:
            raise ValueError(f"invalid split on {item.get('item_id')}")
        ek = content_key(item)
        if ek in seen_exact:
            dropped.append({"item_id": item["item_id"], "reason": "exact_duplicate", "kept": seen_exact[ek]})
            continue
        if item["track"] == "messages":
            nk = near_duplicate_key(item.get("text", ""))
            if nk in seen_near_text:
                dropped.append({"item_id": item["item_id"], "reason": "near_duplicate_text", "kept": seen_near_text[nk]})
                continue
            seen_near_text[nk] = item["item_id"]
        if item["track"] == "images" and "variant" not in item:
            if not item.get("dhash") and item.get("path") and Path(item["path"]).exists():
                item["dhash"] = dhash_from_path(item["path"])
            dh = item.get("dhash")
            if dh:
                duplicate_of = None
                for other_id, (other_group, other_dh) in seen_image_hashes.items():
                    if other_group != item["group_id"] and hamming(dh, other_dh) <= 5:
                        duplicate_of = other_id
                        break
                if duplicate_of:
                    dropped.append({"item_id": item["item_id"], "reason": "near_duplicate_image_dhash", "kept": duplicate_of})
                    continue
                seen_image_hashes.setdefault(item["item_id"], (item["group_id"], dh))
        seen_exact[ek] = item["item_id"]
        kept.append(item)
    leaked: list[str] = []
    group_splits: dict[str, set[str]] = defaultdict(set)
    host_splits: dict[str, set[str]] = defaultdict(set)
    from urllib.parse import urlsplit
    for item in kept:
        group_splits[item["group_id"]].add(item["split"])
        target = item.get("url") or item.get("host")
        if not target and item["track"] in {"urls", "websites"}:
            target = item.get("url")
        if target and item["track"] in {"urls", "websites"}:
            host = host_group_key(urlsplit(target).hostname or "")
            if host:
                host_splits[host].add(item["split"])
    for key, splits in list(group_splits.items()) + list(host_splits.items()):
        if len(splits) > 1:
            leaked.append(f"{key}:{sorted(splits)}")
    if leaked:
        raise ValueError("split leakage detected: " + "; ".join(sorted(leaked)))
    report = {
        "dropped_duplicates": dropped, "leakage_violations": leaked,
        "group_count": len(group_splits), "host_count": len(host_splits),
        "by_split": dict(Counter(i["split"] for i in kept)),
        "by_track": {t: dict(Counter(i["split"] for i in kept if i["track"] == t)) for t in TRACKS},
        "by_source": dict(Counter(i["source_id"] for i in kept)),
        "languages": dict(Counter(i.get("language") for i in kept if i["track"] == "messages")),
    }
    return kept, report
def locked_map(items: list[dict[str, Any]]) -> dict[str, str]:
    return {i["item_id"]: item_hash(i) for i in sorted(items, key=lambda x: x["item_id"]) if i["split"] == "locked_eval"}


def verify_or_freeze_lock(locked: dict[str, str], freeze: bool, refreeze: bool, lock_path: Path = LOCK_FILE) -> str:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists() and not refreeze:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        if data.get("items") != locked:
            raise RuntimeError(f"locked_eval changed or differs from {lock_path.name}; refusing. Do not tune on locked set.")
        return "verified_existing_lock"
    if lock_path.exists() and not freeze:
        return "unlocked_build_lock_present"
    payload = {"schema": "corpus-lock-v2", "split": "locked_eval", "items": locked,
               "locked_digest": sha256_bytes(canonical_item(locked).encode())}
    lock_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return "frozen" if freeze else "lock_created"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", action="store_true", help="freeze locked_eval hashes on first build")
    ap.add_argument("--refreeze", action="store_true")
    ap.add_argument("--include-imported", action="store_true", help="merge licensed raw imports; writes gitignored external manifest+lock")
    ap.add_argument("--truth-dir", type=Path, action="append", default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--lock-file", type=Path, default=None)
    ap.add_argument("--dataset-kind", default=None)
    args = ap.parse_args(argv)
    items = load_items(include_imported=args.include_imported, truth_dirs=args.truth_dir)
    kept, report = process(items)
    locked = locked_map(kept)
    manifest_path = args.out or (IMPORTED_DIR / "manifest_external.json" if args.include_imported else MANIFEST)
    lock_path = args.lock_file or (IMPORTED_DIR / "locked_eval_external.sha256.json" if args.include_imported else LOCK_FILE)
    IMPORTED_DIR.mkdir(parents=True, exist_ok=True)
    lock_state = verify_or_freeze_lock(locked, args.freeze, args.refreeze, lock_path)
    digest = sha256_bytes("\n".join(canonical_item(i) for i in kept).encode("utf-8"))
    manifest = {"schema_version": "scamstop-corpus-v1", "dataset_sha256": digest, "item_count": len(kept),
                "splits": ["train", "validation", "locked_eval"], "items": kept}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report.update({"manifest_sha256": digest, "item_count": len(kept), "lock_state": lock_state,
                   "locked_eval_items": len(locked), "locked_eval_digest": sha256_bytes(canonical_item(locked).encode()),
                   "include_imported": args.include_imported})
    if args.include_imported:
        report_path = IMPORTED_DIR / "corpus_build_external.jsonl"
    elif args.out is not None or args.truth_dir:
        report_path = manifest_path.parent / "corpus_build.jsonl"
    else:
        report_path = REPORTS_DIR / "corpus_build.jsonl"
    write_jsonl(report_path, [report])
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
