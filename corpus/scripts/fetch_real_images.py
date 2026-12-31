"""Fetch a small licensed real-sample image subset for W18.1 (never bundles raw files).

Synthbuster: Zenodo 10066460, CC BY-NC-SA 4.0 (research/non-commercial only) - read via HTTP range zip.
Real human-manipulated examples: Wikimedia Commons files with recorded license/author provenance.
Network OFF unless --allow-network --accept-licenses. Raw files land in gitignored corpus/raw/w181_real/.
"""
from __future__ import annotations
import argparse, hashlib, io, json, sys, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "corpus" / "raw" / "w181_real"
SYNTH_URL = "https://zenodo.org/records/10066460/files/synthbuster.zip?download=1"


class HttpRangeFile(io.RawIOBase):
    def __init__(self, url: str, size: int):
        self.url, self.size, self.pos = url, size, 0

    def seek(self, offset: int, whence: int = 0) -> int:
        base = 0 if whence == 0 else self.pos if whence == 1 else self.size
        self.pos = max(0, min(self.size, base + offset))
        return self.pos

    def tell(self) -> int:
        return self.pos

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.size - self.pos
        if n <= 0 or self.pos >= self.size:
            return b""
        end = min(self.size - 1, self.pos + n - 1)
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}", "User-Agent": "ScamStopCorpus/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        self.pos += len(data)
        return data

    def readinto(self, buffer) -> int:
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


def list_synth() -> list[str]:
    req = urllib.request.Request(SYNTH_URL, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        size = int(r.headers["Content-Length"])
    zf = zipfile.ZipFile(io.BufferedReader(HttpRangeFile(SYNTH_URL, size), buffer_size=1024 * 1024))
    return zf.namelist()
def search_commons(query: str, limit: int = 12) -> list[dict]:
    import urllib.parse
    params = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrsearch": query, "gsrnamespace": 6,
                                     "gsrlimit": limit, "prop": "imageinfo", "iiprop": "url|extmetadata|mime", "format": "json"})
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + params, headers={"User-Agent": "ScamStopCorpus/1.0 (research corpus)"})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    out = []
    for page in data.get("query", {}).get("pages", {}).values():
        ii = (page.get("imageinfo") or [{}])[0]
        out.append({"title": page.get("title"), "url": ii.get("url"), "mime": ii.get("mime"), "meta": ii.get("extmetadata", {})})
    return out
SYNTH_MODELS = ["dalle2", "dalle3", "firefly", "glide", "midjourney-v5", "stable-diffusion-1-3",
                "stable-diffusion-1-4", "stable-diffusion-2", "stable-diffusion-xl"]


def fetch_synth() -> list[dict]:
    req = urllib.request.Request(SYNTH_URL, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        size = int(r.headers["Content-Length"])
    zf = zipfile.ZipFile(io.BufferedReader(HttpRangeFile(SYNTH_URL, size), buffer_size=1024 * 1024))
    names = zf.namelist()
    rows = []
    for model in SYNTH_MODELS:
        candidates = sorted(n for n in names if f"/{model}/" in n and n.lower().endswith((".png", ".jpg", ".jpeg")))
        if not candidates:
            continue
        name = candidates[0]
        data = zf.read(name)
        dest = OUT / "synthbuster" / model / Path(name).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        rows.append({"path": dest.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(data).hexdigest(),
                     "track": "images", "drawer": "synthbuster_real_ai", "generator": model, "source_id": "synthbuster",
                     "license": "CC BY-NC-SA 4.0 (research/non-commercial; Bammey et al., Zenodo 10066460)",
                     "commercial_use": False, "provenance": f"https://zenodo.org/records/10066460 :: {name}",
                     "retrieved_at": "2026-12-31"})
    return rows
def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ScamStopCorpus/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def fetch_imd() -> list[dict]:
    rows = []
    for offset, count in ((1000, 8), (0, 4)):
        url = f"https://datasets-server.huggingface.co/rows?dataset=ThaneJoss/IMD2020&config=imd2020&split=full&offset={offset}&length={count}"
        data = json.load(urllib.request.urlopen(url, timeout=60))
        for entry in data.get("rows", []):
            rec = entry["row"]
            if offset == 1000 and int(rec.get("label", 0)) != 1:
                continue
            img_url = (rec.get("image") or {}).get("src")
            if not img_url:
                continue
            sid = str(rec.get("sample_id", f"{offset}_{entry.get('row_idx')}")).replace("/", "_")
            raw = _get(img_url)
            dest = OUT / "imd2020" / (sid if sid.lower().endswith((".png", ".jpg", ".jpeg")) else sid + ".png")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            item = {"path": dest.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
                    "track": "images", "drawer": "imd2020_real_manipulation", "source_id": "imd2020_real_life",
                    "is_manipulated": bool(int(rec.get("label", 0))), "is_ai_generated": False,
                    "upstream_group": str(rec.get("source_image_path", "")).split("/")[0],
                    "license": "IMD2020 research use only; verify upstream terms before redistribution",
                    "commercial_use": False, "provenance": f"IMD2020 real-life subset via HF ThaneJoss/IMD2020 :: {rec.get('sample_id')}",
                    "retrieved_at": "2026-12-31"}
            mask = rec.get("mask")
            if isinstance(mask, dict) and mask.get("src"):
                mraw = _get(mask["src"])
                mdest = dest.with_name(dest.stem + "_mask.png")
                mdest.write_bytes(mraw)
                item["mask_path"] = mdest.relative_to(ROOT).as_posix()
                item["mask_sha256"] = hashlib.sha256(mraw).hexdigest()
            rows.append(item)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-network", action="store_true")
    ap.add_argument("--accept-licenses", action="store_true")
    args = ap.parse_args(argv)
    if not (args.allow_network and args.accept_licenses):
        print("network/license flags required; see corpus/SOURCES.md")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    rows = fetch_synth() + fetch_imd()
    manifest = OUT / "manifest.jsonl"
    manifest.write_text("\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n", encoding="utf-8")
    print(json.dumps({"synthbuster": sum(r["source_id"] == "synthbuster" for r in rows),
                      "imd2020": sum(r["source_id"] == "imd2020_real_life" for r in rows)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
