"""W19 continuous public web intelligence ingestion. Network OFF unless flags given.
Never visits/fetches malicious URLs; only allow-listed dataset/API endpoints are queried for data.
Parses stored HTML with stdlib HTMLParser; never executes JS. Raw stays gitignored.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, sys, urllib.parse, urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import host_group_key, near_duplicate_key, write_jsonl  # noqa: E402

V19 = ROOT / "corpus" / "v19"
RAW = ROOT / "corpus" / "raw" / "v19"
NORM = V19 / "normalized"
RETRIEVED = "2026-12-31"
UA = {"User-Agent": "ScamStopCorpusW19/1.0 (data-only; no page rendering)"}


def _url_parts(raw_url: str, base: str = "") -> tuple[str, str, str]:
    u = urllib.parse.urljoin(base, raw_url.strip()) if base else raw_url.strip()
    p = urllib.parse.urlsplit(u)
    if p.scheme.lower() not in {"http", "https"}:
        return u, "", ""
    host = (p.hostname or "").lower()
    netloc = host + (f":{p.port}" if p.port and not ((p.scheme == "http" and p.port == 80) or (p.scheme == "https" and p.port == 443)) else "")
    clean = urllib.parse.urlunsplit((p.scheme.lower(), netloc, p.path or "/", p.query, ""))
    return clean, host, host_group_key(host)
class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""; self.meta = {}; self.canonical = ""; self.text = []
        self.anchors = []; self.forms = []; self.scripts = []; self.resources = []
        self._skip = 0; self._a = None; self._form = None; self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            if tag == "script" and a.get("src"):
                self.scripts.append(a["src"])
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and (a.get("name") or a.get("property")):
            self.meta[(a.get("name") or a.get("property")).lower()] = (a.get("content") or "")[:500]
        elif tag == "link":
            if (a.get("rel") or "").lower() == "canonical" and a.get("href"):
                self.canonical = a["href"]
            if a.get("href") and (a.get("rel") or "").lower() in ("stylesheet", "icon", "preload"):
                self.resources.append(a["href"])
        elif tag == "a" and a.get("href"):
            self._a = [a["href"], ""]
        elif tag == "form":
            self._form = {"action": a.get("action", ""), "method": (a.get("method") or "get").lower(), "inputs": []}
        elif tag in ("input", "select", "textarea") and self._form is not None:
            self._form["inputs"].append(a.get("type", tag).lower())
        elif tag in ("img", "iframe") and a.get("src"):
            self.resources.append(a["src"])

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False
        elif tag == "a" and self._a is not None:
            self.anchors.append({"href": self._a[0], "text": " ".join(self._a[1].split())[:300]})
            self._a = None
        elif tag == "form" and self._form is not None:
            self.forms.append(self._form); self._form = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip:
            return
        if self._a is not None:
            self._a[1] += data
        if data.strip():
            self.text.append(data.strip())
BRANDS = ["hbl", "meezan", "ubl", "easypaisa", "jazzcash", "sadapay", "bank alfalah", "faysal", "mcb", "paypal", "binance", "nayapay"]


def extract_web(rec: dict, html_dir: Path | None = None) -> dict:
    html = rec.get("html", "")
    raw_bytes = html.encode("utf-8", "replace")
    sha = hashlib.sha256(raw_bytes).hexdigest()
    url, host, key = _url_parts(rec.get("url", ""))
    p = PageParser()
    try:
        p.feed(html[:2_000_000])
    except Exception:
        pass
    text = re.sub(r"\s+", " ", " ".join(p.text))[:80_000]
    base = url
    canon, _, _ = _url_parts(p.canonical, base) if p.canonical else (url, "", "")
    internal, external, anchors, forms = [], [], [], []
    for a in p.anchors[:2000]:
        target, thost, _ = _url_parts(a["href"], base)
        if not target:
            continue
        item = {"text": a["text"], "href": target}
        anchors.append(item)
        (internal if thost == host else external).append(item)
    for f in p.forms[:200]:
        action, ahost, _ = _url_parts(f.get("action") or "", base)
        forms.append({"action": action, "method": f.get("method", "get"), "inputs": f["inputs"][:100],
                      "external_action": bool(ahost and ahost != host)})
    ext_scripts = sorted({_url_parts(s, base)[2] or _url_parts(s, base)[1] for s in p.scripts if _url_parts(s, base)[1] and _url_parts(s, base)[1] != host})
    ext_res = sorted({_url_parts(s, base)[2] or _url_parts(s, base)[1] for s in p.resources if _url_parts(s, base)[1] and _url_parts(s, base)[1] != host})
    hay = (url + " " + p.title + " " + text).casefold()
    found_brands = sorted({b for b in BRANDS if b in hay})
    lang = "ur" if re.search(r"[\u0600-\u06FF]", text) else ("roman_urdu" if re.search(r"\b(?:aap|ka|ki|hai|karein|nahi)\b", text, re.I) else "en")
    html_path = ""
    if html_dir is not None:
        html_dir.mkdir(parents=True, exist_ok=True)
        hp = html_dir / f"{sha}.html"
        if not hp.exists():
            hp.write_bytes(raw_bytes)
        html_path = hp.relative_to(ROOT).as_posix()
    return {**{k: v for k, v in rec.items() if k != "html"}, "original_url": rec.get("url", ""), "url": url,
            "canonical_url": canon or url, "host_group": key, "title": " ".join(p.title.split())[:500],
            "meta_description": p.meta.get("description", ""), "meta": p.meta, "visible_text": text,
            "html_sha256": sha, "html_bytes": len(raw_bytes), "html_path": html_path,
            "anchors": anchors[:1000], "internal_links": internal[:500], "external_links": external[:500],
            "forms": forms, "input_field_types": sorted({t for f in forms for t in f["inputs"]}),
            "external_script_domains": ext_scripts[:200], "external_resource_domains": ext_res[:200],
            "brand_references": found_brands, "language": rec.get("language") or lang,
            "provenance": rec.get("provenance", ""), "license": rec.get("license", ""),
            "source_timestamp": rec.get("source_timestamp") or rec.get("date") or ""}
PHRESH_URL = "https://huggingface.co/datasets/phreshphish/phreshphish/resolve/main/data/test-000.parquet"
ALLOWED_NET = {"huggingface.co", "datasets-server.huggingface.co", "zenodo.org", "index.commoncrawl.org", "data.commoncrawl.org", "www.nccia.gov.pk", "nccia.gov.pk", "openphish.com", "www.openphish.com", "phishtank.org", "data.phishtank.com", "urlhaus-api.abuse.ch", "urlhaus.abuse.ch"}


def download_allowlisted(url: str, dest: Path) -> None:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host not in ALLOWED_NET:
        raise ValueError(f"host not allowlisted: {host}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f, length=1024 * 1024)
    tmp.replace(dest)


def ingest_phresh(limit: int, allow: bool) -> list[dict]:
    import pyarrow.parquet as pq
    raw = RAW / "phreshphish" / "test-000.parquet"
    if not raw.exists():
        if not allow:
            return []
        download_allowlisted(PHRESH_URL, raw)
    rows = []
    pf = pq.ParquetFile(raw)
    for batch in pf.iter_batches(batch_size=40, columns=["sha256", "url", "html", "label", "target", "date", "lang"]):
        for r in batch.to_pylist():
            if len(rows) >= limit:
                break
            lab = str(r.get("label") or "").lower()
            base = {"source_id": "phreshphish", "dataset_version": "v1.0.1", "retrieved_at": RETRIEVED,
                    "source_label": lab, "label": "malicious" if lab == "phish" else "benign" if lab == "benign" else "unknown",
                    "category": "phishing" if lab == "phish" else "benign_web", "target_brand": r.get("target") or "",
                    "source_timestamp": str(r.get("date") or ""), "language": str(r.get("lang") or ""),
                    "row_sha256": str(r.get("sha256") or ""), "url": str(r.get("url") or ""), "html": str(r.get("html") or ""),
                    "license": "CC BY 4.0; anti-phishing research terms; commercial-use rights must be verified before commercial deployment",
                    "provenance": f"phreshphish/phreshphish v1.0.1 test-000 :: sha256={r.get('sha256')}"}
            rows.append(extract_web(base, RAW / "phreshphish" / "html"))
        if len(rows) >= limit:
            break
    return rows
def text_record(text: str, source_id: str, label: str, category: str, provenance: str, license: str,
                language: str = "", source_timestamp: str = "") -> dict:
    urls = re.findall(r"https?://[^\s<>'\"]+", text)
    phones = re.findall(r"(?<!\d)(?:\+?92|0)?3\d{2}[\s-]?\d{7}(?!\d)", text)
    amounts = re.findall(r"(?:PKR|Rs\.?|روپے)\s*[\d,]+|\b\d[\d,]{2,}\b", text)
    lang = language or ("ur" if re.search(r"[\u0600-\u06FF]", text) else ("roman_urdu" if re.search(r"\b(?:aap|ka|ki|hai|karein|nahi|bhejo)\b", text, re.I) else "en"))
    return {"source_id": source_id, "original_text": text, "language": lang, "urls": urls,
            "entities": {"phones": phones[:20], "amounts": amounts[:20]}, "label": label, "category": category,
            "dedupe_key": near_duplicate_key(text), "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_timestamp": source_timestamp, "provenance": provenance, "license": license}


def ingest_reused_text(source: str, imported_name: str, limit: int) -> list[dict]:
    p = ROOT / "corpus" / "imported" / imported_name
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if len(out) >= limit:
            break
        r = json.loads(line)
        out.append(text_record(r["text"], source, r.get("label", "unknown"), r.get("category", ""), r.get("provenance", ""),
                               r.get("license", ""), r.get("language", ""), ""))
    return out


def ingest_reused_urls(source: str, imported_name: str, limit: int) -> list[dict]:
    p = ROOT / "corpus" / "imported" / imported_name
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if len(out) >= limit:
            break
        r = json.loads(line)
        url, host, key = _url_parts(r.get("url", ""))
        out.append({"source_id": source, "original_url": r.get("url", ""), "url": url, "canonical_url": url,
                    "host_group": key, "label": r.get("label", "unknown"), "category": r.get("category", ""),
                    "source_timestamp": r.get("first_seen", ""), "retrieved_at": RETRIEVED,
                    "provenance": r.get("provenance", ""), "license": r.get("license", "")})
    return out
def parse_warc_bytes(data: bytes, source_ts: str = "") -> list[dict]:
    if data[:2] == b"\x1f\x8b":
        import gzip
        try:
            data = gzip.decompress(data)
        except Exception:
            pass
    out, pos = [], 0
    while True:
        i = data.find(b"WARC/1.", pos)
        if i < 0:
            break
        j = data.find(b"WARC/1.", i + 7)
        chunk = data[i:j if j > 0 else len(data)]
        head, _, body = chunk.partition(b"\r\n\r\n")
        hs = {}
        for line in head.decode("utf-8", "replace").splitlines()[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                hs[k.strip().lower()] = v.strip()
        pos = j if j > 0 else len(data)
        if hs.get("warc-type") not in {"response", "conversion", "resource"}:
            continue
        target = hs.get("warc-target-uri", "")
        if body.startswith(b"HTTP/"):
            body = body.partition(b"\r\n\r\n")[2]
            if body[:2] == b"\x1f\x8b":
                import gzip
                try:
                    body = gzip.decompress(body)
                except Exception:
                    continue
        if b"<html" in body[:2000].lower() or b"<!doctype html" in body[:2000].lower():
            html = body.decode("utf-8", "replace")
            out.append(extract_web({"url": target, "html": html, "source_id": "commoncrawl", "label": "unknown",
                                    "category": "unlabeled_web_corpus", "source_timestamp": hs.get("warc-date", source_ts),
                                    "language": "", "provenance": f"Common Crawl WARC record :: {hs.get('warc-record-id', '')}",
                                    "license": "Common Crawl Terms of Use; unlabeled; raw gitignored"}, RAW / "commoncrawl" / "html"))
    return out


def fetch_commoncrawl_net(limit: int) -> None:
    import urllib.error
    urls = ["example.com", "example.org", "iana.org"]
    dest = RAW / "commoncrawl"; dest.mkdir(parents=True, exist_ok=True)
    for domain in urls[:limit]:
        try:
            q = "https://index.commoncrawl.org/CC-MAIN-2026-51-index?" + urllib.parse.urlencode({"url": domain, "output": "json", "limit": 1})
            raw = urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=75).read().decode("utf-8", "replace")
            rec = json.loads(raw.splitlines()[0])
            fn, off, ln = rec["filename"], int(rec["offset"]), int(rec["length"])
            if not fn.startswith("crawl-data/") or ln <= 0 or ln > 5_000_000:
                continue
            req = urllib.request.Request("https://data.commoncrawl.org/" + fn, headers={**UA, "Range": f"bytes={off}-{off + ln - 1}"})
            data = urllib.request.urlopen(req, timeout=90).read()
            (dest / f"{rec.get('timestamp', 'record')}_{domain.replace('.', '_')}.warc").write_bytes(data)
        except Exception as exc:
            print(f"commoncrawl {domain} failed: {exc}", file=sys.stderr)


def ingest_commoncrawl(limit: int, allow: bool) -> list[dict]:
    rows = []
    if allow and not list((RAW / "commoncrawl").glob("*.warc*")):
        fetch_commoncrawl_net(limit)
    for path in sorted((RAW / "commoncrawl").glob("*.warc*")):
        data = path.read_bytes()
        rows.extend(parse_warc_bytes(data))
        if len(rows) >= limit:
            return rows[:limit]
    return rows[:limit]
def ingest_phishtank(limit: int) -> list[dict]:
    import csv
    out = []
    for path in sorted((RAW / "phishtank").glob("*.csv")):
        with path.open(encoding="utf-8", errors="replace", newline="") as f:
            for r in csv.DictReader(f):
                if len(out) >= limit:
                    return out
                if str(r.get("verified", "")).lower() not in {"yes", "true", "1"}:
                    continue
                url, host, key = _url_parts(r.get("url", ""))
                out.append({"source_id": "phishtank", "original_url": r.get("url", ""), "url": url, "canonical_url": url,
                            "host_group": key, "label": "malicious", "category": "verified_phishing",
                            "target_brand": r.get("target", ""), "source_timestamp": r.get("submission_time", ""),
                            "retrieved_at": RETRIEVED, "provenance": f"PhishTank verified export phish_id={r.get('phish_id', '')}",
                            "license": "PhishTank terms; no raw redistribution"})
    return out


def ingest_urlhaus(limit: int) -> list[dict]:
    out = []
    for path in sorted((RAW / "urlhaus").glob("*.json*")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for r in data.get("urls", data if isinstance(data, list) else []):
            if len(out) >= limit:
                return out
            url, host, key = _url_parts(r.get("url", ""))
            out.append({"source_id": "urlhaus", "original_url": r.get("url", ""), "url": url, "canonical_url": url,
                        "host_group": key, "label": "malware_distribution", "category": "malware_url",
                        "threat": r.get("threat", ""), "tags": r.get("tags") or [], "source_timestamp": r.get("date_added", ""),
                        "retrieved_at": RETRIEVED, "provenance": f"URLhaus API/export id={r.get('id', '')}; malware label distinct from phishing",
                        "license": "abuse.ch terms; no raw redistribution"})
    return out
def ingest_nccia(allow: bool) -> list[dict]:
    url = "https://www.nccia.gov.pk/safety.html"
    raw_path = RAW / "nccia" / "safety.html"
    if not raw_path.exists():
        if not allow:
            return []
        try:
            download_allowlisted(url, raw_path)
        except Exception as exc:
            print(f"nccia fetch failed: {exc}", file=sys.stderr)
            return []
    html = raw_path.read_text(encoding="utf-8", errors="replace")
    p = PageParser(); p.feed(html[:2_000_000])
    text = re.sub(r"\s+", " ", " ".join(p.text))[:60_000]
    anchors = [{"text": a["text"], "href": urllib.parse.urljoin(url, a["href"])} for a in p.anchors[:200]]
    return [{"source_id": "nccia_cyber_safety_centre", "original_url": url, "canonical_url": url,
             "title": " ".join(p.title.split()), "visible_text": text, "anchors": anchors,
             "label": "educational_guidance_not_scam_sample", "category": "official_guidance",
             "language": "en" if not re.search(r"[\u0600-\u06FF]", text) else "ur",
             "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(), "html_bytes": len(html.encode("utf-8")),
             "html_path": raw_path.relative_to(ROOT).as_posix(), "retrieved_at": RETRIEVED,
             "provenance": "NCCIA Cyber Safety Centre public safety guidance; not individually verified scam message",
             "license": "Government public guidance; do not redistribute raw page; reference only"}]
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="all", choices=["all", "phreshphish", "commoncrawl", "phishtank", "openphish", "urlhaus", "uci_sms_spam", "nccia"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--allow-network", action="store_true")
    ap.add_argument("--accept-licenses", action="store_true")
    args = ap.parse_args(argv)
    allow = args.allow_network and args.accept_licenses
    NORM.mkdir(parents=True, exist_ok=True)
    prov_dir = V19 / "provenance"; prov_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    def save(name, rows, lic, prov_bits):
        if rows:
            write_jsonl(NORM / f"{name}.jsonl", rows)
            counts[name] = len(rows)
        else:
            counts[name] = 0
        meta = {"source": name, "count": len(rows), "retrieved_at": RETRIEVED, "license": lic, "provenance": prov_bits,
                "raw_dir": (RAW / name).relative_to(ROOT).as_posix(), "normalized_file": f"corpus/v19/normalized/{name}.jsonl",
                "normalized_sha256": hashlib.sha256((NORM / f"{name}.jsonl").read_bytes()).hexdigest() if rows else ""}
        (prov_dir / f"{name}.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.source in ("all", "phreshphish"):
        save("phreshphish_websites", ingest_phresh(args.limit or 120, allow), "CC BY 4.0 anti-phishing research terms", "phreshphish/phreshphish v1.0.1 test-000.parquet")
    if args.source in ("all", "uci_sms_spam"):
        save("uci_messages", ingest_reused_text("uci_sms_spam", "uci_sms_spam.jsonl", args.limit or 6000), "CC BY 4.0", "UCI SMS Spam Collection imported rows re-normalized")
    if args.source in ("all", "openphish"):
        save("openphish_urls", ingest_reused_urls("openphish", "openphish.jsonl", args.limit or 200), "OpenPhish terms; raw not redistributed", "OpenPhish community feed imported rows; retrieval timestamp recorded")
    if args.source in ("all", "phreshphish", "openphish"):
        save("tranco_urls", ingest_reused_urls("tranco", "tranco.jsonl", 1500), "Tranco research terms; raw not redistributed", "Tranco WNVV9 imported rows")
    if args.source in ("all", "commoncrawl"):
        save("commoncrawl_websites", ingest_commoncrawl(args.limit or 20, allow), "Common Crawl Terms of Use; unlabeled", "WARC/WET local raw records; unlabeled web corpus")
    if args.source in ("all", "phishtank"):
        save("phishtank_urls", ingest_phishtank(args.limit or 500), "PhishTank terms; verified export required", "official export only; API key/download terms required")
    if args.source in ("all", "urlhaus"):
        save("urlhaus_urls", ingest_urlhaus(args.limit or 500), "abuse.ch terms; Auth-Key/export required", "community API/export only; malware label distinct")
    if args.source in ("all", "nccia"):
        save("nccia_guidance", ingest_nccia(allow), "reference only; government guidance not verified scam samples", "NCCIA safety page")
    print(json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
