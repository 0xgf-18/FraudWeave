"""W19 data-quality + eval ground-truth builder."""
from __future__ import annotations
import hashlib, json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import write_jsonl, near_duplicate_key  # noqa: E402


def split_for_group(group: str) -> str:
    bucket = int(hashlib.sha256(group.encode("utf-8")).hexdigest()[:8], 16) % 100
    return "train" if bucket < 70 else ("validation" if bucket < 85 else "locked_eval")
V19 = ROOT / "corpus" / "v19"; NORM = V19 / "normalized"; GT = V19 / "ground_truth"


def load(name):
    p = NORM / f"{name}.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def _id(prefix, value):
    return prefix + hashlib.sha256(value.encode("utf-8")).hexdigest()[:14]
def quality_report(ph, op, tr, cc):
    exact = {}; near = {}; domains = Counter(); archetypes = Counter()
    for r in ph:
        h = r.get("html_sha256", "")
        if h:
            exact[h] = exact.get(h, 0) + 1
        k = near_duplicate_key(r.get("visible_text", "")[:3000])
        near[k] = near.get(k, 0) + 1
        domains[r.get("host_group", "")] += 1
        for f in r.get("forms", []):
            archetypes[(f.get("action") == "", tuple(sorted(f.get("inputs", []))))] += 1
    labels = Counter((r.get("source_label") or r.get("label")) for r in ph)
    feats = {"phresh_total": len(ph), "phresh_with_title": sum(bool(r.get("title")) for r in ph),
             "phresh_with_forms": sum(bool(r.get("forms")) for r in ph),
             "phresh_with_password_input": sum("password" in r.get("input_field_types", []) for r in ph),
             "phresh_with_external_form_action": sum(any(f.get("external_action") for f in r.get("forms", [])) for r in ph),
             "phresh_with_external_scripts": sum(bool(r.get("external_script_domains")) for r in ph),
             "phresh_brands_found": sum(bool(r.get("brand_references")) for r in ph),
             "exact_duplicate_html_groups": sum(v > 1 for v in exact.values()),
             "near_duplicate_visible_text_groups": sum(v > 1 for v in near.values()),
             "shared_host_groups": sum(v > 1 for v in domains.values()),
             "form_archetypes": len(archetypes), "commoncrawl_unlabeled": len(cc),
             "openphish_malicious": len(op), "tranco_benign": len(tr),
             "malware_distribution_labeled_separately": 0}
    return {"labels": dict(labels), "features": feats, "provenance_files": len(list((V19 / "provenance").glob("*.json")))}


def main():
    GT.mkdir(parents=True, exist_ok=True)
    uci = load("uci_messages"); op = load("openphish_urls"); tr = load("tranco_urls")
    ph = load("phreshphish_websites"); cc = load("commoncrawl_websites")
    msgs = [{"item_id": _id("w19mes_", r["original_text"]), "track": "messages",
             "group_id": "w19m:" + near_duplicate_key(r["original_text"])[:60], "text": r["original_text"],
             "label": "scam" if r["label"] == "scam" else "benign", "category": r.get("category", ""),
             "language": r.get("language", ""), "source_id": "uci_sms_spam", "license": r.get("license", ""),
             "provenance": r.get("provenance", "")} for r in uci]
    urls = []
    for src, rows in (("openphish", op), ("tranco", tr)):
        for r in rows:
            urls.append({"item_id": _id("w19url_", r["url"]), "track": "urls", "group_id": "w19u:" + r.get("host_group", ""),
                         "url": r["url"], "label": "malicious" if r["label"] == "malicious" else "benign",
                         "category": r.get("category", ""), "language": "en", "source_id": src,
                         "license": r.get("license", ""), "provenance": r.get("provenance", "")})
    for item in msgs + urls:
        item["split"] = split_for_group(item["group_id"])
    write_jsonl(GT / "messages.jsonl", msgs); write_jsonl(GT / "urls.jsonl", urls)
    quality = quality_report(ph, op, tr, cc)
    (V19 / "data_quality_report.json").write_text(json.dumps(quality, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"messages": len(msgs), "urls": len(urls), "websites": len(ph), "quality": quality["labels"]}, sort_keys=True))


if __name__ == "__main__":
    main()
# END2
