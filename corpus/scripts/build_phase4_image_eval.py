"""Build the Phase 4 locked image-authenticity evaluation manifest.

Locked selection:
- official locked_eval split from corpus/ground_truth/payments.jsonl (templates 6,7)
- untouched IMD2020 authentic/forged samples (development-inspected files excluded)
- untouched Synthbuster generators (dalle3 excluded: used during smoke testing)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "corpus" / "phase4_image"
DEV_EXCLUDED = {
    "corpus/data/payments/originals/pay_template_0.png": "used for development smoke tests",
    "corpus/data/payments/variants/pay_template_0_*": "used for development smoke tests",
    "corpus/data/payments/ai_generated/ai_synthetic_*": "only 4 samples; train/validation ones excluded, locked two retained",
    "corpus/raw/w181_real/imd2020/imd20_au_00006_orig.png": "used for development smoke tests",
    "corpus/raw/w181_real/imd2020/imd20_tp_forged_c95je2e_0*": "signal calibration",
    "corpus/raw/w181_real/imd2020/imd20_tp_forged_c95kdy8_0*": "signal calibration",
    "corpus/raw/w181_real/imd2020/imd20_tp_forged_c95ku3b_0*": "signal calibration",
    "corpus/raw/w181_real/synthbuster/dalle3/*": "used for development smoke tests",
}
SOURCE_META = {
    "synthetic_payment_receipts": {
        "name": "Controlled synthetic payment receipts (this repo)",
        "url": "corpus/scripts/generate_payments.py",
        "license": "Project-generated synthetic data (CC0; fictional orgs/txn IDs only)",
    },
    "imd2020": {
        "name": "IMD2020 image manipulation dataset (real-life subset via HF ThaneJoss/IMD2020)",
        "url": "https://staff.utia.cas.cz/novozada/db",
        "license": "IMD2020 research use only; verify upstream terms before redistribution/commercial use",
    },
    "synthbuster": {
        "name": "Synthbuster synthetic image dataset (Bammey et al., 9 generators)",
        "url": "https://zenodo.org/records/10066460",
        "license": "CC BY-NC-SA 4.0 (research/non-commercial only; commercial use prohibited)",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def dims(path: Path) -> tuple[int | None, int | None]:
    try:
        from PIL import Image
        with Image.open(path) as img:
            return img.size
    except Exception:
        return None, None


def add(rows: list[dict[str, Any]], path: Path, item_id: str, category: str,
        source: str, **extra: Any) -> None:
    w, h = dims(path)
    rows.append({
        "item_id": item_id, "path": rel(path), "sha256": sha256(path),
        "size_bytes": path.stat().st_size, "width": w, "height": h,
        "media_type": "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png",
        "category": category, "split": "phase4_locked_eval", "source_id": source,
        "source": SOURCE_META[source], **extra,
    })
def main() -> int:
    rows: list[dict[str, Any]] = []
    payments = [json.loads(line) for line in
                (ROOT / "corpus" / "ground_truth" / "payments.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()]
    for row in payments:
        if row.get("split") != "locked_eval" or row.get("track") != "payment_screenshots":
            continue
        path = ROOT / row["path"]
        variant = row.get("variant")
        gt = row.get("ground_truth") or {}
        if variant == "original":
            category, is_tampered, ai_gen = "receipt_original", False, False
        elif variant == "manipulated_amount":
            category, is_tampered, ai_gen = "receipt_amount_modified", True, False
        elif variant == "ai_generated_synthetic":
            category, is_tampered, ai_gen = "receipt_ai_generated", False, True
        else:
            category, is_tampered, ai_gen = "receipt_benign_variant", False, False
        add(rows, path, row["item_id"], category, "synthetic_payment_receipts",
            group_id=row.get("group_id"), variant=variant, is_tampered=is_tampered,
            ai_generated=ai_gen, benign_processing=(category == "receipt_benign_variant"),
            language="en", payment_authenticity=gt.get("payment_authenticity"),
            expected_fields=gt.get("expected_fields"), expected_verification_status=gt.get("expected_verification_status"),
            mask_path=(rel(ROOT / row["mask_path"]) if row.get("mask_path") and (ROOT / row["mask_path"]).is_file() else None),
            manipulation_bbox=row.get("manipulation_bbox"))

    used_imd = {"imd20_au_00006_orig.png", "imd20_tp_forged_c95je2e_0.png", "imd20_tp_forged_c95kdy8_0.png",
                "imd20_tp_forged_c95ku3b_0.png"}
    imd_dir = ROOT / "corpus" / "raw" / "w181_real" / "imd2020"
    for path in sorted(imd_dir.glob("*.png")):
        if path.name in used_imd or path.name.endswith("_mask.png"):
            continue
        forged = "_forged_" in path.name
        mask_path = None
        if forged:
            candidate = imd_dir / path.name.replace(".png", "_mask.png")
            mask_path = rel(candidate) if candidate.is_file() else None
        add(rows, path, f"phase4_{path.stem}", "photo_spliced" if forged else "photo_authentic",
            "imd2020", is_tampered=forged, ai_generated=False, benign_processing=False,
            mask_path=mask_path, manipulation_bbox=None, language=None)
    sb_root = ROOT / "corpus" / "raw" / "w181_real" / "synthbuster"
    for gen_dir in sorted(p for p in sb_root.iterdir() if p.is_dir()):
        if gen_dir.name == "dalle3":
            continue
        images = sorted(p for p in gen_dir.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
        if not images:
            continue
        path = images[0]
        add(rows, path, f"phase4_synthbuster_{gen_dir.name}", "photo_ai_generated", "synthbuster",
            generator=gen_dir.name, is_tampered=False, ai_generated=True, benign_processing=False,
            mask_path=None, manipulation_bbox=None, language=None)

    OUT.mkdir(parents=True, exist_ok=True)
    categories: dict[str, int] = {}
    for row in rows:
        categories[row["category"]] = categories.get(row["category"], 0) + 1
    manifest = {
        "schema": "phase4-image-locked-v1", "split": "phase4_locked_eval",
        "description": "Locked Phase 4 image-authenticity benchmark; do not tune on these items.",
        "item_count": len(rows), "category_counts": dict(sorted(categories.items())),
        "development_exclusions": DEV_EXCLUDED, "items": rows,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    lock = {row["path"]: row["sha256"] for row in rows}
    for row in rows:
        if row.get("mask_path"):
            lock[row["mask_path"]] = sha256(ROOT / row["mask_path"])
    (OUT / "locked_eval.sha256.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "exclusions.json").write_text(json.dumps(DEV_EXCLUDED, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"items": len(rows), "categories": dict(sorted(categories.items()))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())