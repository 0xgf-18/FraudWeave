import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
import ingest_w19  # noqa: E402


def test_html_extraction_forms_links_and_no_js():
    rec = ingest_w19.extract_web(
        {
            "url": "https://evil.example/login?x=1#frag",
            "html": (
                "<html><head><title>HBL Verify</title><meta name='description' content='login'></head>"
                "<body><h1>HBL account</h1><form action='https://collect.example/post'><input type='password'><input type='text'></form>"
                "<a href='/help'>Help</a><a href='https://other.example/x'>Other</a><script>alert(1)</script></body></html>"
            ),
        }
    )
    assert rec["url"] == "https://evil.example/login?x=1" and rec["canonical_url"] == rec["url"]
    assert rec["title"] == "HBL Verify" and "hbl" in rec["brand_references"]
    assert rec["forms"][0]["external_action"] is True and "password" in rec["input_field_types"]
    assert rec["external_links"] and rec["internal_links"] and rec["html_sha256"]


def test_w19_provenance_and_lock_present():
    root = ROOT / "corpus" / "v19"
    assert (root / "data_quality_report.json").exists()
    assert list((root / "provenance").glob("*.json"))
    lock = json.loads((root / "locked_eval.sha256.json").read_text(encoding="utf-8"))
    assert (
        lock["locked_digest"] == "ead377134d40b530ba58936a928ab1bd74c1bb52fc7daa3cc5e59ba75b4ed71a"
    )
