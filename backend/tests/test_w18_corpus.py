from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
import build_manifest as bm  # noqa: E402
import evaluate_corpus as ec  # noqa: E402
import import_public as ip  # noqa: E402
from common import host_group_key  # noqa: E402


def test_manifest_lock_integrity_and_no_leakage() -> None:
    manifest, locked = ec.load_verified_manifest("locked_eval")
    items = manifest["items"]
    assert manifest["item_count"] == len(items) >= 100
    assert len(locked) >= 40
    groups: dict[str, set[str]] = {}
    for item in items:
        groups.setdefault(item["group_id"], set()).add(item["split"])
    assert all(len(s) == 1 for s in groups.values())
    tracks = {i["track"] for i in items}
    assert tracks == {"messages", "urls", "websites", "images", "payment_screenshots"}
    langs = {i.get("language") for i in items if i["track"] == "messages"}
    assert {"ur", "roman_urdu", "mixed"} <= langs
    first_seen = {i.get("first_seen") for i in items if i["track"] == "urls"}
    assert {"2025-10", "2025-11", "2025-12"} <= first_seen
    report = json.loads(
        (ROOT / "corpus" / "reports" / "corpus_build.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    assert report["leakage_violations"] == []
    assert report["lock_state"] in {"frozen", "verified_existing_lock"}


def test_dedup_and_leakage_guards() -> None:
    rows = [
        {
            "item_id": "m1",
            "track": "messages",
            "split": "train",
            "group_id": "g1",
            "source_id": "x",
            "text": "Send your OTP now 1234",
            "label": "scam",
        },
        {
            "item_id": "m2",
            "track": "messages",
            "split": "validation",
            "group_id": "g2",
            "source_id": "x",
            "text": "send your otp now 9999",
            "label": "scam",
        },
        {
            "item_id": "u1",
            "track": "urls",
            "split": "train",
            "group_id": "d1",
            "source_id": "x",
            "url": "https://evil.example/a",
        },
        {
            "item_id": "u2",
            "track": "urls",
            "split": "locked_eval",
            "group_id": "d1",
            "source_id": "x",
            "url": "https://evil.example/a",
        },
    ]
    kept, report = bm.process(rows)
    {i["item_id"] for i in kept}
    assert len(kept) == 2
    assert sum(1 for d in report["dropped_duplicates"] if d["reason"] == "near_duplicate_text") == 1
    assert sum(1 for d in report["dropped_duplicates"] if d["reason"] == "exact_duplicate") == 1
    host_rows = [
        {
            "item_id": "a",
            "track": "urls",
            "split": "train",
            "group_id": "g1",
            "source_id": "x",
            "url": "https://bank.example/a",
        },
        {
            "item_id": "b",
            "track": "urls",
            "split": "locked_eval",
            "group_id": "g2",
            "source_id": "x",
            "url": "https://www.bank.example/b",
        },
    ]
    reconciled, _ = bm.process(host_rows)
    assert len({i["split"] for i in reconciled}) == 1
    same_group = [
        {
            "item_id": "c",
            "track": "messages",
            "split": "train",
            "group_id": "shared_group",
            "source_id": "x",
            "text": "Send OTP now",
            "label": "scam",
        },
        {
            "item_id": "d",
            "track": "messages",
            "split": "locked_eval",
            "group_id": "shared_group",
            "source_id": "x",
            "text": "Different message text",
            "label": "benign",
        },
    ]
    with pytest.raises(ValueError, match="leakage"):
        bm.process(same_group)


def test_metric_functions_are_reproducible() -> None:
    m = ec.binary_metrics([True, True, False, False], [True, False, False, True])
    assert m == {
        "n": 4,
        "tp": 1,
        "fn": 1,
        "fp": 1,
        "tn": 1,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
        "fpr": 0.5,
    }
    assert ec.auroc([0.9, 0.8, 0.2, 0.1], [True, True, False, False]) == 1.0
    assert ec.auroc([0.5, 0.5], [True, False]) == 0.5
    assert ec.bbox_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert ec.bbox_iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0


def test_image_and_payment_prediction_scoring() -> None:
    _manifest, items = ec.load_verified_manifest("all")
    payments = [i for i in items if i["track"] == "payment_screenshots"]
    images = [i for i in items if i["track"] == "images"]
    edited = next(i for i in payments if i["ground_truth"]["is_manipulated"])
    original = next(i for i in payments if i["variant"] == "original")
    expected = edited["ground_truth"]["expected_fields"]
    preds = {
        edited["item_id"]: {
            "item_id": edited["item_id"],
            "predicted_bbox": edited["manipulation_bbox"],
            "predicted_fields": dict(expected),
            "predicted_authenticity": "edited",
        },
        original["item_id"]: {
            "item_id": original["item_id"],
            "predicted_fields": {k: "wrong" for k in expected},
            "predicted_authenticity": "authentic_original",
        },
    }
    pay_rep = ec.eval_payments(payments, preds)
    assert pay_rep["field_extraction"]["exact_receipt_match"] == 0.5
    assert pay_rep["field_extraction"]["field_accuracy"]["amount"] == 0.5
    assert pay_rep["localized_manipulation_detection"]["localization_accuracy_iou50"] == 1.0
    assert pay_rep["authenticity_verification_non_original"]["recall"] == 1.0
    img_preds = {
        i["item_id"]: {
            "item_id": i["item_id"],
            "ai_score": 0.95 if i["ground_truth"]["ai_generated"] else 0.05,
        }
        for i in images
    }
    img_rep = ec.eval_images(images, img_preds)
    assert img_rep["image_level_ai_detection"]["auroc"] == 1.0
    assert img_rep["localized_manipulation_detection"] is None
    empty = ec.eval_images(images, {})
    assert empty["detector_available"] is False and empty["image_level_ai_detection"] is None


def test_payment_ground_truth_masks_variants_and_history() -> None:
    manifest, _items = ec.load_verified_manifest("all")
    payments = [i for i in manifest["items"] if i["track"] == "payment_screenshots"]
    variants = {i["variant"] for i in payments}
    assert {
        "original",
        "jpeg_q35",
        "resized_50",
        "cropped",
        "reencoded_png",
        "manipulated_amount",
        "ai_generated_synthetic",
    } <= variants
    edited = [i for i in payments if i["variant"] == "manipulated_amount"]
    assert len(edited) == 8
    for item in edited:
        assert (ROOT / item["mask_path"]).is_file()
        assert item["mask_sha256"] and item["manipulation_bbox"]
        assert item["ground_truth"]["is_manipulated"] is True
        assert item["original_sha256"] != item["sha256"]
        assert any("edit" in step for step in item["transformation_history"])
        assert set(item["ground_truth"]["expected_fields"]) >= {
            "amount",
            "currency",
            "status",
            "transaction_id",
            "date",
        }
    assert all(
        i["original_sha256"] for i in payments if i["source_id"] == "synthetic_payment_receipts"
    )


def test_website_mock_evaluation_is_offline_and_sane() -> None:
    _manifest, items = ec.load_verified_manifest("locked_eval")
    sites = [i for i in items if i["track"] == "websites"]
    rep = ec.eval_websites_mock(sites)
    assert rep["errors"] == []
    assert rep["mock_analyzer_sanity"]["title_matches"] == len(sites)
    assert rep["mock_analyzer_sanity"]["password_form_matches"] == len(sites)
    assert rep["detector_available"] is False and rep["metrics"] is None


def test_public_importers_work_offline(tmp_path: Path) -> None:
    assert host_group_key("www.hbl.com") == "hbl.com"
    assert host_group_key("a.blogspot.com") != host_group_key("b.blogspot.com")
    assert host_group_key("shop.example.co.uk") == "example.co.uk"
    uci = tmp_path / "uci"
    uci.mkdir()
    (uci / "SMSSpamCollection.tsv").write_text(
        "ham\tHello friend\nspam\tWin a prize now\n", encoding="utf-8"
    )
    rows = ip.import_messages("uci_sms_spam", uci, 10)
    assert len(rows) == 2 and {r["label"] for r in rows} == {"benign", "scam"}
    zen = tmp_path / "zen"
    zen.mkdir()
    (zen / "roman.csv").write_text(
        "text,label\nAap ka account block ho gaya OTP bhejo,spam\nKal milte hain,ham\n",
        encoding="utf-8",
    )
    zrows = ip.import_messages("zenodo_roman_urdu_phishing", zen, 10)
    assert len(zrows) == 2 and zrows[0]["language"] == "roman_urdu"

    feed = tmp_path / "feed"
    feed.mkdir()
    (feed / "feed.txt").write_text("https://phish.example/login\n", encoding="utf-8")
    urows = ip.import_urls("openphish", feed, 10)
    assert (
        len(urows) == 1
        and urows[0]["label"] == "malicious"
        and urows[0]["url"] == "https://phish.example/login"
    )

    img_dir = tmp_path / "imgs"
    img_dir.mkdir()
    from PIL import Image

    Image.new("RGB", (16, 16), (10, 120, 200)).save(img_dir / "a.png")
    (img_dir / "index.csv").write_text(
        "path,label,ai_generated,is_manipulated,split,group_id,license\n"
        "a.png,real,false,false,validation,g1,CC0\n",
        encoding="utf-8",
    )
    irows = ip.import_images("genimage", img_dir, 10)
    assert (
        len(irows) == 1
        and irows[0]["split"] == "validation"
        and irows[0]["ground_truth"]["ai_generated"] is False
    )
