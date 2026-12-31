"""Generate controlled fictional payment receipts and ground-truth variants.

No real organizations, account numbers, transaction IDs or customer data.
Requires Pillow (evaluation-only dependency: pip install Pillow==11.3.0).
"""

from __future__ import annotations

import io
import json
import random
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, TRUTH_DIR, rel, sha256_bytes, sha256_file, stable_id, write_jsonl  # noqa: E402

SEED = 20261231
W, H = 640, 900
FONT_PATH = "C:/Windows/Fonts/arial.ttf"
FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"
ORGS = ["Bazaar Pay", "Indus Wallet", "Karachi Metro Bank", "Sindh Utilities", "Ravi Telecom", "Lahore Grocers", "K2 Transit", "Mehran Demo Co"]
SENDERS = ["Ali Demo", "Sana Demo", "Bilal Demo", "Hina Demo"]
STATUSES = ["Payment Successful", "Payment Received", "Bill Paid"]
TEMPLATE_SPLITS = {"t0": "train", "t1": "train", "t2": "train", "t3": "train", "t4": "validation", "t5": "validation", "t6": "locked_eval", "t7": "locked_eval"}
AI_SPLITS = ["locked_eval", "locked_eval", "validation", "train"]


def font(size: int, bold: bool = False):
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()


def base_receipt(template_index: int, rng: random.Random) -> tuple[Image.Image, dict[str, Any]]:
    org = ORGS[template_index % len(ORGS)]
    sender = SENDERS[template_index % len(SENDERS)]
    amount = rng.choice(["500.00", "1250.00", "2500.00", "4900.00", "7500.00", "12500.00"])
    txn = f"SIM-{20250000 + template_index * 97 + rng.randint(100, 999)}"
    date = f"2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    time_s = f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}"
    status = STATUSES[template_index % len(STATUSES)]
    img = Image.new("RGB", (W, H), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 150], fill=(18, 92, 86))
    d.text((36, 42), org, font=font(34, True), fill=(255, 255, 255))
    d.text((36, 96), "Demo receipt - fictional transaction", font=font(17), fill=(220, 245, 240))
    d.text((36, 190), status, font=font(28, True), fill=(16, 118, 80))
    d.text((36, 246), f"PKR {amount}", font=font(46, True), fill=(15, 23, 42))
    fields = [
        ("Sender", sender), ("Receiver", org), ("Transaction ID", txn),
        ("Date", date), ("Time", time_s), ("Reference", f"REF-{template_index:02d}-{rng.randint(1000, 9999)}"),
    ]
    y = 350
    for key, value in fields:
        d.text((36, y), key, font=font(18), fill=(100, 116, 139))
        d.text((36, y + 26), value, font=font(26), fill=(15, 23, 42))
        y += 76
    d.line([(36, 820), (W - 36, 820)], fill=(203, 213, 225), width=2)
    d.text((36, 842), "Synthetic evaluation corpus - not a real payment proof", font=font(15), fill=(100, 116, 139))
    values = {
        "organization": org, "status": status, "amount": amount, "currency": "PKR",
        "sender": sender, "receiver": org, "transaction_id": txn, "date": date, "time": time_s,
    }
    return img, values
def _png_bytes(img: Image.Image, optimize: bool = False) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=optimize)
    return buf.getvalue()


def _bytes_to_img(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def _jpeg_roundtrip(img: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def manipulated_receipt(img: Image.Image, values: dict[str, Any], rng: random.Random) -> tuple[Image.Image, dict[str, Any], list[int]]:
    changed = "150000.00" if float(values["amount"]) < 100000 else "1500.00"
    out = img.copy()
    d = ImageDraw.Draw(out)
    bbox = [30, 236, 470, 316]
    d.rectangle(bbox, fill=(248, 250, 252))
    d.text((36, 246), f"PKR {changed}", font=font(46, True), fill=(15, 23, 42))
    meta = dict(values)
    meta["amount"] = changed
    return out, meta, bbox


def _write(path: Path, data: bytes) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def _row(item_id: str, split: str, group: str, path: Path, variant: str, history: list[str], values: dict[str, Any], *, original_sha: str, is_manipulated: bool = False, ai_generated: bool = False, bbox: list[int] | None = None, mask_path: str | None = None, provenance: str = "synthetic_render") -> dict[str, Any]:
    return {
        "item_id": item_id, "track": "payment_screenshots", "split": split, "group_id": group,
        "source_id": "synthetic_payment_receipts", "variant": variant, "path": rel(path),
        "sha256": sha256_file(path), "original_sha256": original_sha, "mask_path": mask_path,
        "manipulation_bbox": bbox, "transformation_history": history, "provenance": provenance,
        "ground_truth": {
            "expected_fields": values, "is_manipulated": is_manipulated, "ai_generated": ai_generated,
            "payment_authenticity": "synthetic_generated" if ai_generated else ("edited" if is_manipulated else "authentic_original"),
            "expected_verification_status": "not_verified",
        },
    }


def main() -> int:
    rng = random.Random(SEED)
    out = DATA_DIR / "payments"
    masks = out / "masks"
    rows: list[dict[str, Any]] = []
    for i in range(8):
        group = f"pay_template_{i}"
        split = TEMPLATE_SPLITS[f"t{i}"]
        image, values = base_receipt(i, rng)
        orig_path = out / "originals" / f"{group}.png"
        orig_bytes = _write(orig_path, _png_bytes(image, optimize=True))
        orig_sha = sha256_bytes(orig_bytes)
        rows.append(_row(f"{group}_original", split, group, orig_path, "original", ["original_png"], values, original_sha=orig_sha))

        variants: list[tuple[str, str, bytes, list[str], Image.Image | None]] = []
        seq = list(range(1, 5))
        shuffled = rng.sample(seq, len(seq))
        order = ["jpeg_q35", "resized_50", "cropped", "reencoded_png"]
        operations = dict(zip(order, shuffled))
        for name in order:
            step = operations[name]
            buf = io.BytesIO()
            if name == "jpeg_q35":
                data = _jpeg_roundtrip(image, 35)
                ext = "jpg"
            elif name == "resized_50":
                small = image.resize((W // 2, H // 2), Image.Resampling.LANCZOS)
                data = _png_bytes(small)
                ext = "png"
            elif name == "cropped":
                data = _png_bytes(image.crop((20, 20, W - 20, H - 20)))
                ext = "png"
            else:
                decoded = _bytes_to_img(_jpeg_roundtrip(image, 60))
                data = _png_bytes(decoded)
                ext = "png"
            path = out / "variants" / f"{group}_{name}.{ext}"
            _write(path, data)
            history = ["original_png", name, f"sequence:{operations[name]}"] if name == "reencoded_png" else ["original_png", name]
            rows.append(_row(f"{group}_{name}", split, group, path, name, history, values, original_sha=orig_sha))

        edited, edited_values, bbox = manipulated_receipt(image, values, rng)
        edit_path = out / "variants" / f"{group}_manipulated_amount.png"
        edit_bytes = _write(edit_path, _png_bytes(edited))
        mask_img = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask_img).rectangle(bbox, fill=255)
        mask_path = masks / f"{group}_manipulated_amount_mask.png"
        mask_bytes = _write(mask_path, _png_bytes(mask_img))
        row = _row(
            f"{group}_manipulated_amount", split, group, edit_path, "manipulated_amount",
            ["original_png", "edit_amount_region", "replacement_text"],
            edited_values, original_sha=orig_sha, is_manipulated=True, bbox=bbox, mask_path=rel(mask_path),
        )
        row["mask_sha256"] = sha256_bytes(mask_bytes)
        row["edited_region_sha256_before"] = orig_sha
        rows.append(row)

    for j in range(4):
        split = AI_SPLITS[j]
        group = f"ai_synthetic_{j}"
        grad = Image.new("RGB", (W, H), (245, 245, 250))
        px = grad.load()
        for y in range(0, H, 4):
            shade = 235 + ((y * 13 + j * 17) % 19)
            for x in range(0, W, 4):
                tint = 240 + ((x + y + j * 31) % 7)
                for yy in range(y, min(y + 4, H)):
                    for xx in range(x, min(x + 4, W)):
                        px[xx, yy] = (tint, shade, 245)
        d = ImageDraw.Draw(grad)
        org = f"Fictional Wallet {j + 1}"
        vals = {
            "organization": org, "status": "Payment Successful", "amount": f"{5000 + j * 2500}.00",
            "currency": "PKR", "sender": f"Demo User {j + 1}", "receiver": org,
            "transaction_id": f"AI-SYN-{9000 + j}", "date": f"2025-0{(j % 9) + 1}-15", "time": "12:30",
        }
        d.rectangle([0, 0, W, 140], fill=(52, 46, 128))
        d.text((36, 42), org, font=font(32, True), fill=(255, 255, 255))
        d.text((36, 180), vals["status"], font=font(28, True), fill=(20, 110, 75))
        d.text((36, 238), f"{vals['currency']} {vals['amount']}", font=font(44, True), fill=(15, 23, 42))
        y = 340
        for key, val in (("Sender", vals["sender"]), ("Receiver", org), ("Transaction ID", vals["transaction_id"]), ("Date", vals["date"]), ("Reference", f"AIREF-{j}-{rng.randint(100, 999)}")):
            d.text((36, y), key, font=font(17), fill=(100, 116, 139))
            d.text((36, y + 24), val, font=font(25), fill=(15, 23, 42))
            y += 72
        path = out / "ai_generated" / f"{group}.png"
        _write(path, _png_bytes(grad, optimize=True))
        rows.append(_row(
            f"{group}_ai", split, group, path, "ai_generated_synthetic", ["programmatic_ai_like_stand_in"],
            vals, original_sha=sha256_file(path), ai_generated=True, provenance="programmatic_synthetic_ai_like_not_diffusion",
        ))
    count = write_jsonl(TRUTH_DIR / "payments.jsonl", rows)
    print(json.dumps({"generated": count, "ground_truth": rel(TRUTH_DIR / "payments.jsonl")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
