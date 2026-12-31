#!/usr/bin/env python3
"""Static website audit for the FraudWeave GitHub Pages site (W26/W28)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "website"
OUT_JSON = ROOT / "docs" / "w26" / "audit.json"
OUT_MD = ROOT / "docs" / "reports" / "site-audit.md"
BASE = "https://0xgf-18.github.io/FraudWeave"
DOMAIN = BASE + "/"
PREFIX = "/FraudWeave"
OLD_PUBLIC_SIZE = 1569192
EXPECTED_NEW_APK_SIZE = 1587241

EXPECTED_PAGES = sorted([
    "404.html", "index.html", "privacy.html", "security.html",
    "about/index.html", "android-app/index.html", "faq/index.html",
    "how-it-works/index.html", "message-checker/index.html",
    "phishing-link-checker/index.html", "research/index.html",
    "screenshot-checker/index.html",
    "ur/index.html", "ur/privacy.html", "ur/security.html",
    "ur/about/index.html", "ur/android-app/index.html", "ur/faq/index.html",
    "ur/how-it-works/index.html", "ur/message-checker/index.html",
    "ur/phishing-link-checker/index.html", "ur/research/index.html",
    "ur/screenshot-checker/index.html",
])
EXPECTED_SCREENSHOTS = [
    "about-developer.webp", "about-fraudweave.webp", "about-updates.webp",
    "history.webp", "install-walkthrough.webp", "link-check.webp",
    "message-check.webp", "screenshot-check.webp", "urdu-interface.webp",
]
EXPECTED_FEATURE_TITLES = [
    "Message Scam Detection", "Phishing Link Analysis",
    "Screenshot Caption Checking", "Explainable Risk Results",
    "Local Check History", "Complaint Evidence Export",
]
NAV_LABELS = {
    "en": ["Home", "About", "Download"],
    "ur": ["\u06c1\u0648\u0645", "\u062a\u0639\u0627\u0631\u0641", "\u0688\u0627\u0624\u0646 \u0644\u0648\u0688"],
}
FIREFOX_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) "
              "Gecko/20100101 Firefox/128.0")
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
VISIBLE_SKIP = {"script", "style", "noscript", "template", "svg"}


# --------------------------------------------------------------------------
# Tiny DOM
# --------------------------------------------------------------------------
class Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent=None):
        self.tag = tag
        self.attrs = attrs
        self.children: list = []
        self.parent = parent

    @property
    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def iter_elements(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.iter_elements()

    def find_all(self, tag: str | None = None, cls: str | None = None,
                 id_: str | None = None):
        for el in self.iter_elements():
            if tag is not None and el.tag != tag:
                continue
            if id_ is not None and el.attrs.get("id") != id_:
                continue
            if cls is not None and cls not in el.classes:
                continue
            yield el

    def find(self, tag: str | None = None, cls: str | None = None,
             id_: str | None = None):
        return self._find(tag, cls, id_)

    def _find(self, tag, cls, id_):
        for el in self.iter_elements():
            if tag is not None and el.tag != tag:
                continue
            if id_ is not None and el.attrs.get("id") != id_:
                continue
            if cls is not None and cls not in el.classes:
                continue
            return el
        return None

    def raw_text(self) -> str:
        return "".join(c for c in self.children if isinstance(c, str))

    def text_content(self, skip_tags: set[str] | None = None,
                     skip_aria_hidden: bool = False) -> str:
        skip = VISIBLE_SKIP if skip_tags is None else skip_tags
        parts: list[str] = []

        def walk(node):
            if isinstance(node, str):
                parts.append(node)
                return
            if node.tag in skip:
                return
            if skip_aria_hidden and node.attrs.get("aria-hidden") == "true":
                return
            for child in node.children:
                walk(child)

        for child in self.children:
            walk(child)
        return re.sub(r"\s+", " ", " ".join(parts)).strip()


class DOMBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k.lower(): (v if v is not None else "") for k, v in attrs},
                    self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k.lower(): (v if v is not None else "") for k, v in attrs},
                    self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_dom(raw: str) -> Node:
    b = DOMBuilder()
    b.feed(raw)
    b.close()
    return b.root


def url_path(rel: str) -> str:
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def rel_to_disk(rel: str) -> Path:
    return SITE / rel


# --------------------------------------------------------------------------
# URL resolution
# --------------------------------------------------------------------------
def resolve_url(page_rel: str, href: str) -> dict:
    """Resolve a href/src found on page_rel. Returns kind/target/fragment/url."""
    out = {"raw": href, "kind": "ignored", "target": None, "fragment": "",
           "url": href}
    raw = (href or "").strip()
    if not raw:
        out["kind"] = "empty"
        return out
    low = raw.lower()
    if low.startswith(("mailto:", "tel:", "javascript:", "data:", "sms:", "blob:")):
        return out
    if raw.startswith("@/"):
        out["kind"] = "placeholder"
        return out
    parsed0 = urlparse(raw)
    if parsed0.scheme in ("http", "https"):
        host = parsed0.netloc.lower()
        if host == "0xgf-18.github.io" and (parsed0.path == PREFIX or
                                             parsed0.path.startswith(PREFIX + "/")):
            path = parsed0.path
            fragment = unquote(parsed0.fragment)
            full = raw
        else:
            out["kind"] = "external"
            out["url"] = raw
            return out
    elif raw.startswith("//"):
        out["kind"] = "external"
        return out
    elif parsed0.scheme == "":
        base = BASE + (url_path(page_rel) if page_rel else "/")
        joined = urljoin(base, raw)
        pj = urlparse(joined)
        path = pj.path
        fragment = unquote(pj.fragment)
        full = joined
    else:
        return out
    out["fragment"] = fragment
    out["url"] = full
    if not (path == PREFIX or path.startswith(PREFIX + "/")):
        out["kind"] = "broken"
        out["resolved_path"] = path
        return out
    sub = unquote(path[len(PREFIX):]).lstrip("/")
    if sub == "":
        candidate = "index.html"
    elif sub.endswith("/"):
        candidate = sub + "index.html"
    elif (SITE / sub).is_file():
        candidate = sub
    elif (SITE / (sub + "/index.html")).is_file():
        candidate = sub + "/index.html"
    else:
        candidate = sub
    if (SITE / candidate).is_file():
        out["kind"] = "internal"
        out["target"] = candidate
    else:
        out["kind"] = "broken"
        out["resolved_path"] = candidate
    return out


def absolute_site_rel(url: str) -> str | None:
    if not url:
        return None
    p = urlparse(url)
    if p.netloc.lower() != "0xgf-18.github.io":
        return None
    if not (p.path == PREFIX or p.path.startswith(PREFIX + "/")):
        return None
    sub = unquote(p.path[len(PREFIX):]).lstrip("/")
    if sub == "" or sub.endswith("/"):
        sub += "index.html"
    return sub


# --------------------------------------------------------------------------
# Audit helpers
# --------------------------------------------------------------------------
class Audit:
    def __init__(self):
        self.issues: list[dict] = []

    def add(self, severity: str, check: str, message: str, page: str | None = None,
            **extra):
        item = {"severity": severity, "check": check, "message": message}
        if page:
            item["page"] = page
        item.update(extra)
        self.issues.append(item)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def image_info(path: Path) -> dict:
    info = {"bytes": path.stat().st_size, "width": None, "height": None,
            "format": None}
    suffix = path.suffix.lower()
    if suffix == ".svg":
        txt = path.read_text(encoding="utf-8", errors="replace")[:4000]
        m = re.search(r"<svg[^>]*>", txt, re.IGNORECASE)
        head = m.group(0) if m else txt
        wm = re.search(r'\bwidth="([0-9.]+)', head)
        hm = re.search(r'\bheight="([0-9.]+)', head)
        vb = re.search(r'viewBox="([0-9.\s-]+)"', head)
        if wm:
            info["width"] = int(float(wm.group(1)))
        if hm:
            info["height"] = int(float(hm.group(1)))
        if vb and (info["width"] is None or info["height"] is None):
            parts = vb.group(1).split()
            if len(parts) == 4:
                info["width"] = int(float(parts[2]))
                info["height"] = int(float(parts[3]))
        info["format"] = "SVG"
        return info
    try:
        from PIL import Image
        with Image.open(path) as im:
            info["width"], info["height"] = im.size
            info["format"] = im.format
    except Exception as exc:  # Pillow missing or unreadable file
        info["format_error"] = f"{type(exc).__name__}: {exc}"
    return info


def ld_walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from ld_walk(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from ld_walk(item)


def ld_types(obj) -> set[str]:
    found: set[str] = set()
    for node in ld_walk(obj):
        t = node.get("@type")
        if isinstance(t, str):
            found.add(t)
        elif isinstance(t, list):
            found.update(str(x) for x in t)
    return found


def has_type(obj, wanted: str) -> list[dict]:
    hits = []
    for node in ld_walk(obj):
        t = node.get("@type")
        if t == wanted or (isinstance(t, list) and wanted in t):
            hits.append(node)
    return hits


def shingles(text: str, n: int = 5) -> set[tuple]:
    tokens = re.findall(r"[\w\u0600-\u06FF\u0750-\u077F]+", text.lower(), re.UNICODE)
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def pair_counterpart(rel: str) -> str:
    if rel.startswith("ur/"):
        return rel[3:]
    return "ur/" + rel


def is_urdu(rel: str) -> bool:
    return rel.startswith("ur/")


def fmt_bytes(n) -> str:
    if n is None:
        return "n/a"
    return f"{n:,}"


# --------------------------------------------------------------------------
# Main audit
# --------------------------------------------------------------------------
def run_audit(args) -> dict:
    audit = Audit()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    html_files = sorted(SITE.rglob("*.html"))
    actual_pages = sorted(p.relative_to(SITE).as_posix() for p in html_files)
    missing_pages = sorted(set(EXPECTED_PAGES) - set(actual_pages))
    extra_pages = sorted(set(actual_pages) - set(EXPECTED_PAGES))
    if missing_pages:
        audit.add("error", "pages", "Missing expected HTML pages: " + ", ".join(missing_pages))
    if extra_pages:
        audit.add("warning", "pages", "Unexpected extra HTML pages: " + ", ".join(extra_pages))
    if "404.html" not in actual_pages:
        audit.add("error", "pages", "404.html is missing")

    parsed: dict[str, dict] = {}
    ids_by_page: dict[str, set[str]] = {}
    for path in html_files:
        rel = path.relative_to(SITE).as_posix()
        raw = path.read_text(encoding="utf-8", errors="replace")
        dom = parse_dom(raw)
        parsed[rel] = {"file": path, "raw": raw, "dom": dom,
                       "url_path": url_path(rel), "bytes": path.stat().st_size}
        ids = {el.attrs["id"] for el in dom.iter_elements() if el.attrs.get("id")}
        ids_by_page[rel] = ids

    pages: list[dict] = []
    page_by_rel: dict[str, dict] = {}
    external_map: dict[str, dict] = {}
    css_files = sorted(SITE.rglob("*.css"))
    css_raws: dict[str, str] = {}
    for css in css_files:
        css_raws[css.relative_to(SITE).as_posix()] = css.read_text(encoding="utf-8", errors="replace")

    def add_external(url: str, source: str):
        url = url.strip()
        if not url:
            return
        entry = external_map.setdefault(url, {"url": url, "sources": set()})
        entry["sources"].add(source)

    internal_link_stats = {"checked": 0, "broken_targets": [], "broken_anchors": []}
    placeholders_remaining: list[dict] = []
    pages_data: list[dict] = []
    headings_by_page: dict[str, list[int]] = {}

    for rel in actual_pages:
        info = parsed[rel]
        dom: Node = info["dom"]
        raw: str = info["raw"]
        head = dom.find("head") or dom
        body = dom.find("body") or dom
        is404 = rel == "404.html"

        # placeholders
        if "@/" in raw:
            hits = sorted(set(re.findall(r"@/[A-Za-z0-9_./#?=&%-]*", raw)))
            placeholders_remaining.append({"page": rel, "token": "@", "hits": hits[:10]})
            audit.add("error", "placeholders", f"Unresolved '@/' placeholder(s): {', '.join(hits[:5])}", rel)
        brace_hits = sorted(set(re.findall(r"\{\{[A-Z0-9_]+\}\}", raw)))
        if brace_hits:
            placeholders_remaining.append({"page": rel, "token": "{{}}", "hits": brace_hits[:10]})
            audit.add("error", "placeholders", "Unresolved template placeholder(s): " + ", ".join(brace_hits), rel)

        # head metadata
        metas = []
        for m in dom.find_all("meta"):
            key = (m.attrs.get("property") or m.attrs.get("name") or "").strip().lower()
            metas.append((key, m.attrs.get("content", "").strip(),
                          "property" if m.attrs.get("property") else "name"))
        title_node = dom.find("title")
        title = title_node.text_content(skip_tags=set()) if title_node else ""
        desc = next((v for k, v, a in metas if k == "description" and a == "name"), "")
        viewport = next((v for k, v, a in metas if k == "viewport" and a == "name"), "")
        robots = next((v for k, v, a in metas if k == "robots" and a == "name"), "")
        og = {k: v for k, v, a in metas if k.startswith("og:")}
        twitter = {k: v for k, v, a in metas if k.startswith("twitter:")}

        canonical = ""
        hreflang: dict[str, str] = {}
        stylesheets: list[str] = []
        icons: list[str] = []
        for link in dom.find_all("link"):
            rel_tokens = link.attrs.get("rel", "").lower().split()
            if "canonical" in rel_tokens:
                canonical = link.attrs.get("href", "").strip()
            if "alternate" in rel_tokens and link.attrs.get("hreflang"):
                hreflang[link.attrs["hreflang"].strip().lower()] = link.attrs.get("href", "").strip()
            if "stylesheet" in rel_tokens:
                stylesheets.append(link.attrs.get("href", "").strip())
            if "icon" in rel_tokens or "apple-touch-icon" in rel_tokens:
                icons.append(link.attrs.get("href", "").strip())

        # JSON-LD
        jsonld_blocks = []
        jsonld_valid = True
        jsonld_errors: list[str] = []
        for s in dom.find_all("script"):
            if s.attrs.get("type", "").strip().lower() == "application/ld+json":
                text = s.raw_text().strip()
                try:
                    data = json.loads(text)
                    jsonld_blocks.append({"valid": True, "data": data, "types": sorted(ld_types(data))})
                except Exception as exc:
                    jsonld_valid = False
                    jsonld_errors.append(str(exc))
                    jsonld_blocks.append({"valid": False, "error": str(exc)})

        # headings
        heading_nodes = []
        for el in dom.iter_elements():
            if len(el.tag) == 2 and el.tag[0] == "h" and el.tag[1] in "123456":
                heading_nodes.append(el)
        heading_levels = [int(el.tag[1]) for el in heading_nodes]
        h1s = [el.text_content() for el in heading_nodes if el.tag == "h1"]
        heading_issues: list[str] = []
        if heading_levels:
            if heading_levels[0] != 1:
                heading_issues.append(f"first heading is h{heading_levels[0]}, expected h1")
            prev = heading_levels[0]
            for pos, lv in enumerate(heading_levels[1:], start=1):
                if lv > prev + 1:
                    txt = heading_nodes[pos].text_content()[:50]
                    heading_issues.append(f"heading level skips h{prev}->h{lv} at '{txt}'")
                prev = lv
        else:
            heading_issues.append("no headings found")
        headings_by_page[rel] = heading_levels

        # images
        imgs = list(dom.find_all("img"))
        missing_alt, missing_width, missing_height, missing_loading = [], [], [], []
        img_srcs = []
        for img in imgs:
            src = img.attrs.get("src", "")
            img_srcs.append(src)
            if "alt" not in img.attrs:
                missing_alt.append(src)
            if not img.attrs.get("width", "").strip():
                missing_width.append(src)
            if not img.attrs.get("height", "").strip():
                missing_height.append(src)
            if not img.attrs.get("loading", "").strip():
                missing_loading.append(src)

        inline_scripts = [s for s in dom.find_all("script") if "src" not in s.attrs]
        inline_scripts_with_type = sum(
            1 for s in inline_scripts if s.attrs.get("type", "").strip().lower() != "application/ld+json")
        inline_style_tags = list(dom.find_all("style"))

        # external resources on this page
        external_resources: list[dict] = []
        for el in dom.iter_elements():
            if el.tag in ("script", "img", "source", "video", "audio", "iframe"):
                src = el.attrs.get("src", "").strip()
                poster = el.attrs.get("poster", "").strip()
                for u in [src, poster]:
                    if not u:
                        continue
                    p = urlparse(u)
                    if p.scheme in ("http", "https") and not (
                            p.netloc.lower() == "0xgf-18.github.io" and
                            (p.path == PREFIX or p.path.startswith(PREFIX + "/"))):
                        external_resources.append({"tag": el.tag, "url": u})
                        add_external(u, rel)
            elif el.tag == "link":
                rel_tokens = el.attrs.get("rel", "").lower().split()
                if "canonical" in rel_tokens or "alternate" in rel_tokens:
                    continue
                href = el.attrs.get("href", "").strip()
                p = urlparse(href)
                if p.scheme in ("http", "https") and not (
                        p.netloc.lower() == "0xgf-18.github.io" and
                        (p.path == PREFIX or p.path.startswith(PREFIX + "/"))):
                    external_resources.append({"tag": "link", "url": href})

        html_root = dom.find("html") or dom
        lang_attr = html_root.attrs.get("lang", "").strip().lower()
        dir_attr = html_root.attrs.get("dir", "").strip().lower()

        # internal anchors and links
        page_links = []
        for a in dom.find_all("a"):
            if "href" not in a.attrs:
                continue
            href = a.attrs["href"]
            res = resolve_url(rel, href)
            page_links.append({"href": href, "resolved": res["kind"], "target": res["target"]})
            if res["kind"] == "external":
                add_external(href, rel)
            elif res["kind"] == "internal":
                internal_link_stats["checked"] += 1
                target = res["target"]
                if target in ids_by_page and res["fragment"] and res["fragment"].lower() != "top":
                    if res["fragment"] not in ids_by_page[target]:
                        rec = {"page": rel, "href": href, "target": target,
                               "fragment": res["fragment"]}
                        internal_link_stats["broken_anchors"].append(rec)
                        audit.add("error", "broken_anchor",
                                  f"Broken anchor '{href}' -> {target}#{res['fragment']} (id not found)",
                                  rel)
            elif res["kind"] == "broken":
                rec = {"page": rel, "href": href, "resolved_path": res.get("resolved_path")}
                internal_link_stats["broken_targets"].append(rec)
                audit.add("error", "broken_link",
                          f"Broken internal link '{href}' -> {res.get('resolved_path')}", rel)
            elif res["kind"] == "placeholder":
                places = {"page": rel, "href": href}
                audit.add("error", "broken_link", f"Placeholder link left in page: {href}", rel)

        # local resource references
        resource_refs: list[dict] = []
        for el in dom.iter_elements():
            refs: list[tuple[str, str]] = []
            if el.tag == "img" and el.attrs.get("src"):
                refs.append(("img", el.attrs["src"]))
            elif el.tag == "script" and el.attrs.get("src"):
                refs.append(("script", el.attrs["src"]))
            elif el.tag == "link":
                rel_tokens = el.attrs.get("rel", "").lower().split()
                if any(t in ("stylesheet", "icon", "preload", "modulepreload",
                             "manifest", "apple-touch-icon") for t in rel_tokens):
                    if el.attrs.get("href"):
                        refs.append(("link:" + ",".join(rel_tokens), el.attrs["href"]))
            elif el.tag in ("source", "video", "audio", "iframe"):
                if el.attrs.get("src"):
                    refs.append((el.tag, el.attrs["src"]))
                if el.attrs.get("poster"):
                    refs.append((el.tag + ":poster", el.attrs["poster"]))
                if el.attrs.get("srcset"):
                    for candidate in el.attrs["srcset"].split(","):
                        u = candidate.strip().split(" ")[0]
                        if u:
                            refs.append((el.tag + ":srcset", u))
            for kind, u in refs:
                url = u.strip()
                if not url:
                    continue
                p = urlparse(url)
                if p.scheme in ("http", "https") and not (
                        p.netloc.lower() == "0xgf-18.github.io" and
                        (p.path == PREFIX or p.path.startswith(PREFIX + "/"))):
                    add_external(url, rel)
                    continue
                if url.startswith("data:"):
                    continue
                res = resolve_url(rel, url)
                resource_refs.append({"kind": kind, "ref": url,
                                      "target": res["target"], "status": res["kind"]})
                if res["kind"] != "internal":
                    audit.add("error", "broken_resource",
                              f"Broken local resource <{kind}> '{url}' -> {res.get('resolved_path', res['kind'])}",
                              rel)

        # external CSS links etc flagged later
        page_rec = {
            "path": rel,
            "url_path": url_path(rel),
            "bytes": info["bytes"],
            "lang": lang_attr,
            "dir": dir_attr or None,
            "title": title,
            "title_length": len(title),
            "description": desc,
            "description_length": len(desc),
            "canonical": canonical or None,
            "hreflang": hreflang,
            "viewport": viewport or None,
            "robots": robots or None,
            "og": og,
            "twitter": twitter,
            "jsonld": {
                "block_count": len(jsonld_blocks),
                "valid": jsonld_valid,
                "errors": jsonld_errors,
                "types": sorted({t for b in jsonld_blocks if b.get("valid") for t in b.get("types", [])}),
            },
            "h1_count": len(h1s),
            "h1": h1s,
            "heading_levels": heading_levels,
            "heading_issues": heading_issues,
            "images": {
                "count": len(imgs),
                "missing_alt": missing_alt,
                "missing_width": missing_width,
                "missing_height": missing_height,
                "missing_loading": missing_loading,
            },
            "image_srcs": img_srcs,
            "inline_script_count": len(inline_scripts),
            "inline_script_non_jsonld_count": inline_scripts_with_type,
            "inline_style_tag_count": len(inline_style_tags),
            "external_resources": external_resources,
            "stylesheets": stylesheets,
            "feeds": [],
        }
        pages.append(page_rec)
        page_by_rel[rel] = page_rec

        # ---------------- page-level issues & SEO checks ----------------
        if not title:
            audit.add("error", "title", "Missing <title>", rel)
        elif not (15 <= len(title) <= 65):
            audit.add("warning", "title_length",
                      f"Title length {len(title)} outside 15-65: '{title}'", rel)
        if not desc:
            audit.add("error", "description", "Missing meta description", rel)
        elif not (50 <= len(desc) <= 160):
            audit.add("warning", "description_length",
                      f"Meta description length {len(desc)} outside 50-160", rel)
        if not viewport:
            audit.add("warning", "viewport", "Missing viewport meta", rel)

        expected_lang = "ur" if is_urdu(rel) else "en"
        if not lang_attr:
            audit.add("error", "lang", "Missing <html lang>", rel)
        elif lang_attr != expected_lang:
            audit.add("error", "lang", f"<html lang='{lang_attr}'> expected '{expected_lang}'", rel)
        if expected_lang == "ur" and dir_attr != "rtl":
            audit.add("error", "dir", f"Urdu page missing dir='rtl' (got '{dir_attr or 'none'}')", rel)
        if expected_lang == "en" and dir_attr not in ("", "ltr"):
            audit.add("warning", "dir", f"English page has unexpected dir='{dir_attr}'", rel)

        if len(h1s) != 1:
            audit.add("error", "h1", f"Expected 1 <h1>, found {len(h1s)}", rel)
        if heading_issues:
            audit.add("warning", "heading_order", "Heading order: " + "; ".join(heading_issues), rel)
        if missing_alt:
            audit.add("warning", "image_alt", f"Images missing alt attribute: {len(missing_alt)} ({', '.join(missing_alt[:3])})", rel)
        if missing_width or missing_height:
            audit.add("warning", "image_dimensions",
                      f"Images missing width/height: {len(missing_width)}/{len(missing_height)}", rel)
        if missing_loading:
            audit.add("info", "image_loading",
                      f"{len(missing_loading)} image(s) omit loading attribute ({', '.join(missing_loading[:3])})", rel)

        if is404:
            # Intentionally minimal error page: no nav/canonical/hreflang/OG/JSON-LD.
            continue

        expected_canon = BASE + url_path(rel)
        if not canonical:
            audit.add("error", "canonical", "Missing canonical link", rel)
        elif canonical != expected_canon:
            audit.add("error", "canonical", f"Canonical '{canonical}' != expected '{expected_canon}'", rel)

        og_required = ["og:title", "og:description", "og:type", "og:url",
                       "og:image", "og:site_name", "og:locale"]
        missing_og = [k for k in og_required if not og.get(k)]
        if missing_og:
            audit.add("error", "og_tags", "Missing OG tag(s): " + ", ".join(missing_og), rel)
        tw_required = ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]
        missing_tw = [k for k in tw_required if not twitter.get(k)]
        if missing_tw:
            audit.add("error", "twitter_tags", "Missing Twitter tag(s): " + ", ".join(missing_tw), rel)
        if og.get("og:url") and canonical and og.get("og:url") != canonical:
            audit.add("warning", "og_tags", f"og:url '{og.get('og:url')}' != canonical '{canonical}'", rel)
        expected_locale = "ur_PK" if expected_lang == "ur" else "en_US"
        if og.get("og:locale") and og["og:locale"] != expected_locale:
            audit.add("warning", "og_tags", f"og:locale '{og['og:locale']}' expected '{expected_locale}'", rel)
        if og.get("og:title") and title and og["og:title"] != title:
            audit.add("warning", "og_tags", "og:title differs from <title>", rel)
        if og.get("og:description") and desc and og["og:description"] != desc:
            audit.add("warning", "og_tags", "og:description differs from meta description", rel)
        if og.get("og:site_name") and og["og:site_name"] != "FraudWeave":
            audit.add("warning", "og_tags", f"og:site_name is '{og['og:site_name']}'", rel)
        for key, val in (("og:image", og.get("og:image")), ("twitter:image", twitter.get("twitter:image"))):
            if val:
                if not val.startswith("https://"):
                    audit.add("error", "og_tags", f"{key} is not an absolute https URL: {val}", rel)
                else:
                    target_rel = absolute_site_rel(val)
                    if not target_rel or not (SITE / target_rel).is_file():
                        audit.add("error", "og_tags", f"{key} target does not exist locally: {val}", rel)

        # hreflang parity and values
        counterpart = pair_counterpart(rel)
        if is_urdu(rel):
            en_rel, ur_rel = counterpart, rel
        else:
            en_rel, ur_rel = rel, counterpart
        expected_alt = {
            "en": BASE + url_path(en_rel),
            "ur": BASE + url_path(ur_rel),
            "x-default": BASE + url_path(en_rel),
        }
        if hreflang != expected_alt:
            missing = [k for k in ("en", "ur", "x-default") if k not in hreflang]
            wrong = [k for k in ("en", "ur", "x-default")
                     if k in hreflang and hreflang[k] != expected_alt[k]]
            extra = sorted(set(hreflang) - set(expected_alt))
            detail = []
            if missing:
                detail.append("missing " + ",".join(missing))
            if wrong:
                detail.append("mismatch " + ",".join(f"{k}={hreflang[k]}" for k in wrong))
            if extra:
                detail.append("extra " + ",".join(extra))
            audit.add("error", "hreflang", "hreflang invalid: " + "; ".join(detail), rel)
        if not (SITE / counterpart).is_file():
            audit.add("error", "language_parity", f"Missing {expected_lang} counterpart: {counterpart}", rel)

        # JSON-LD validation
        if not jsonld_blocks:
            audit.add("error", "jsonld", "No JSON-LD block found", rel)
        else:
            if not jsonld_valid:
                audit.add("error", "jsonld", "JSON-LD parse error: " + "; ".join(jsonld_errors), rel)
            all_objs = []
            for b in jsonld_blocks:
                if b.get("valid"):
                    all_objs.extend(ld_walk(b["data"]))
            types = ld_types([b["data"] for b in jsonld_blocks if b.get("valid")])
            required_types = {"SoftwareApplication", "WebSite"}
            if rel not in ("index.html", "ur/index.html"):
                required_types.add("BreadcrumbList")
            missing_types = sorted(required_types - types)
            if missing_types:
                audit.add("error", "jsonld", "Missing JSON-LD type(s): " + ", ".join(missing_types), rel)
            app_nodes = [n for n in all_objs
                         if n.get("@type") == "SoftwareApplication" or
                         (isinstance(n.get("@type"), list) and "SoftwareApplication" in n.get("@type"))]
            if app_nodes:
                app = app_nodes[0]
                missing_fields = []
                for field in ("name", "operatingSystem", "applicationCategory", "softwareVersion", "offers", "author", "downloadUrl"):
                    if not app.get(field):
                        missing_fields.append(field)
                if missing_fields:
                    audit.add("error", "jsonld", "SoftwareApplication missing field(s): " + ", ".join(missing_fields), rel)
                else:
                    if app.get("name") != "FraudWeave":
                        audit.add("warning", "jsonld", f"SoftwareApplication.name is '{app.get('name')}'", rel)
                    if "Android" not in str(app.get("operatingSystem", "")):
                        audit.add("warning", "jsonld", f"SoftwareApplication.operatingSystem unexpected: {app.get('operatingSystem')}", rel)
                    if app.get("offers") and str(app["offers"].get("price")) != "0":
                        audit.add("warning", "jsonld", f"SoftwareApplication offers.price is {app['offers'].get('price')}", rel)
                    author = app.get("author") or {}
                    if isinstance(author, dict) and author.get("name") != "Fahad":
                        audit.add("warning", "jsonld", f"SoftwareApplication.author.name is {author.get('name')}", rel)
            site_nodes = [n for n in all_objs if n.get("@type") == "WebSite"]
            if site_nodes:
                site_node = site_nodes[0]
                miss = [f for f in ("name", "url") if not site_node.get(f)]
                if miss:
                    audit.add("warning", "jsonld", "WebSite missing field(s): " + ", ".join(miss), rel)
            breadcrumbs = [n for n in all_objs if n.get("@type") == "BreadcrumbList"]
            if rel not in ("index.html", "ur/index.html") and breadcrumbs:
                items = breadcrumbs[0].get("itemListElement")
                if not isinstance(items, list) or not items:
                    audit.add("warning", "jsonld", "BreadcrumbList has no itemListElement", rel)
                else:
                    for idx, item in enumerate(items):
                        if not isinstance(item, dict) or not item.get("position") or not item.get("name"):
                            audit.add("warning", "jsonld", f"Breadcrumb item {idx} missing position/name", rel)
                            break

        # ---------- nav check ----------
        nav = next(dom.find_all("nav", cls="site-nav"), None)
        if nav is None:
            audit.add("error", "nav", "Missing main nav.site-nav", rel)
        else:
            nav_anchors = list(nav.find_all("a"))
            content_links = [a for a in nav_anchors if "lang-pill" not in a.classes]
            labels = [a.text_content() for a in content_links]
            expected_labels = NAV_LABELS[expected_lang]
            if len(content_links) != 3:
                audit.add("error", "nav",
                          f"Main nav has {len(content_links)} links excluding language pill; expected 3", rel)
            if [l.strip() for l in labels] != expected_labels:
                audit.add("error", "nav",
                          f"Main nav labels {labels!r} != expected {expected_labels!r}", rel)
            # Generator spec: nav items are Home @/, About @/#about, Download @/#download
            # in both language trees; the language pill switches locale.
            expected_targets = [BASE + "/", BASE + "/#about", BASE + "/#download"]
            actual_targets = []
            for a in content_links:
                joined = urljoin(BASE + url_path(rel), a.attrs.get("href", ""))
                actual_targets.append(joined)
            if actual_targets != expected_targets:
                audit.add("error", "nav",
                          f"Main nav targets {actual_targets} != expected {expected_targets}", rel)
            lang_pills = [a for a in nav_anchors if "lang-pill" in a.classes]
            if len(lang_pills) != 1:
                audit.add("error", "nav", f"Expected 1 language pill in nav, found {len(lang_pills)}", rel)
            else:
                pill = lang_pills[0]
                pill_lang = pill.attrs.get("lang", "").lower()
                target_lang = "ur" if expected_lang == "en" else "en"
                if pill_lang != target_lang or counterpart not in [pill.attrs.get("href", "")]:
                    if pill_lang != target_lang:
                        audit.add("error", "nav", f"Language pill lang '{pill_lang}' expected '{target_lang}'", rel)
                pill_join = urljoin(BASE + url_path(rel), pill.attrs.get("href", ""))
                if pill_lang == target_lang and pill_join != BASE + url_path(counterpart):
                    audit.add("error", "nav",
                              f"Language pill target '{pill_join}' expected '{BASE + url_path(counterpart)}'", rel)

    # ------------------------------------------------------------------
    # Unique titles/descriptions
    # ------------------------------------------------------------------
    title_map = defaultdict(list)
    desc_map = defaultdict(list)
    for p in pages:
        if p["title"]:
            title_map[p["title"].strip().lower()].append(p["path"])
        if p["description"]:
            desc_map[p["description"].strip().lower()].append(p["path"])
    duplicate_titles = [{"value": k, "pages": v} for k, v in title_map.items() if len(v) > 1]
    duplicate_descriptions = [{"value": k, "pages": v} for k, v in desc_map.items() if len(v) > 1]
    for d in duplicate_titles:
        audit.add("warning", "duplicate_title",
                  "Duplicate title across pages: " + ", ".join(d["pages"]))
    for d in duplicate_descriptions:
        audit.add("warning", "duplicate_description",
                  "Duplicate meta description across pages: " + ", ".join(d["pages"]))

    # ------------------------------------------------------------------
    # Homepage required sections/copy (English index.html)
    # ------------------------------------------------------------------
    home_checks: list[dict] = []
    home_info: dict = {"found": "index.html" in parsed}
    if "index.html" in parsed:
        dom = parsed["index.html"]["dom"]
        raw = parsed["index.html"]["raw"]
        body = dom.find("body") or dom
        body_text = body.text_content()
        h1s = [el.text_content() for el in dom.iter_elements() if el.tag == "h1"]

        def hc(name: str, ok: bool, detail: str):
            home_checks.append({"name": name, "ok": bool(ok), "detail": detail})
            if not ok:
                audit.add("error", "homepage", f"Homepage check failed ({name}): {detail}", "index.html")

        hc("h1", "Stop. Think. Verify." in h1s,
           "H1 must be 'Stop. Think. Verify.' (found: " + "; ".join(h1s) + ")")
        hc("tagline", "Connect the Signals. Stop the Scam." in body_text,
           "tagline 'Connect the Signals. Stop the Scam.' present in homepage text")
        lead = ("Protect yourself from suspicious messages and deceptive links with a free, "
                "privacy-first Android scam checker.")
        hc("hero_lead", lead in body_text, "hero lead copy present")

        features = dom.find("section", id_="features") or dom.find(id_="features")
        feature_cards = []
        if features is not None:
            feature_cards = [el for el in features.find_all("article")
                             if "card" in el.classes]
        titles = [el.text_content() for a in feature_cards
                  for el in a.find_all("h3")]
        missing_titles = [t for t in EXPECTED_FEATURE_TITLES if t not in titles]
        hc("feature_cards",
           features is not None and len(feature_cards) == 6 and not missing_titles,
           f"6 feature cards expected; found {len(feature_cards)} cards, titles={len(titles)}, missing={missing_titles}")
        home_info["feature_card_count"] = len(feature_cards)
        home_info["feature_titles"] = titles

        how = dom.find("section", id_="how-it-works") or dom.find(id_="how-it-works")
        step_items = list(how.find_all("li")) if how is not None else []
        hc("three_steps", how is not None and len(step_items) == 3,
           f"#how-it-works with 3 steps expected; found {len(step_items)} list items")
        home_info["how_it_works_steps"] = len(step_items)

        dl = dom.find("section", id_="download") or dom.find(id_="download")
        dl_text = dl.text_content() if dl is not None else ""
        sha_match = re.search(r"\b[0-9a-fA-F]{64}\b", dl_text)
        dl_sha = sha_match.group(0).lower() if sha_match else None
        install_steps = len(list(dl.find_all("li"))) if dl is not None else 0
        hc("download_sha256",
           dl is not None and ("sha-256" in dl_text.lower()) and bool(dl_sha) and
           ("0.2.3" in dl_text) and ("1,587,241" in dl_text),
           f"#download with version 0.2.3, size 1,587,241 and SHA-256 (sha={'present' if dl_sha else 'missing'})")
        home_info["download_sha256"] = dl_sha
        home_info["install_steps"] = install_steps

        about = dom.find("section", id_="about") or dom.find(id_="about")
        about_text = about.text_content() if about is not None else ""
        hc("about_developer",
           about is not None and "Fahad" in about_text and "0xGF18" in about_text,
           "#about contains Fahad and 0xGF18")

        privacy = dom.find("section", id_="privacy") or dom.find(id_="privacy")
        priv_text = privacy.text_content() if privacy is not None else ""
        priv_items = list(privacy.find_all("li")) if privacy is not None else []
        priv_heads = [h.text_content().lower() for li in priv_items for h in li.find_all("h3")]
        priv_ok = (privacy is not None and len(priv_items) == 3 and
                   any("privacy" in h for h in priv_heads) and
                   any("offline" in h for h in priv_heads) and
                   any("limit" in h for h in priv_heads))
        hc("privacy_points", priv_ok,
           f"#privacy with 3 points expected; found {len(priv_items)} items: {priv_heads}")
        home_info["privacy_points"] = len(priv_items)

        footer = dom.find("footer")
        footer_text = footer.text_content() if footer is not None else ""
        footer_links = list(footer.find_all("a")) if footer is not None else []
        footer_cols = list(footer.find_all(cls="footer-col")) if footer is not None else []
        footer_has_credit = ("Fahad" in footer_text and "0xGF18" in footer_text)
        footer_has_copy = bool(re.search(r"\u00a9\s*2026\s+FraudWeave", footer_text))
        footer_has_disclaimer = "not affiliated" in footer_text.lower()
        minimal_ok = (footer is not None and len(footer_cols) <= 3 and
                      len(footer_links) <= 15 and footer_has_credit and
                      footer_has_copy and footer_has_disclaimer)
        hc("footer_minimal", minimal_ok,
           f"footer present={footer is not None}, link columns={len(footer_cols)}, links={len(footer_links)}, "
           f"copyright={footer_has_copy}, credit={footer_has_credit}, disclaimer={footer_has_disclaimer}")
        home_info["footer"] = {
            "present": footer is not None,
            "columns": len(footer_cols),
            "links": len(footer_links),
            "has_copyright": footer_has_copy,
            "has_credit": footer_has_credit,
            "has_disclaimer": footer_has_disclaimer,
        }
    else:
        home_checks.append({"name": "index", "ok": False, "detail": "index.html not found"})
        audit.add("error", "homepage", "index.html not found; homepage checks skipped")

    # ------------------------------------------------------------------
    # Language parity detail
    # ------------------------------------------------------------------
    parity_pairs = []
    parity_mismatches = []
    for p in pages:
        rel = p["path"]
        if rel == "404.html" or is_urdu(rel):
            continue
        ur_rel = "ur/" + rel
        en_p, ur_p = page_by_rel.get(rel), page_by_rel.get(ur_rel)
        item = {"en": rel, "ur": ur_rel, "en_exists": en_p is not None,
                "ur_exists": ur_p is not None, "en_hreflang_ok": False,
                "ur_hreflang_ok": False}
        if en_p and ur_p:
            en_url = BASE + url_path(rel)
            ur_url = BASE + url_path(ur_rel)
            exp = {"en": en_url, "ur": ur_url, "x-default": en_url}
            item["en_hreflang_ok"] = en_p["hreflang"] == exp
            item["ur_hreflang_ok"] = ur_p["hreflang"] == exp
        if not (item["en_exists"] and item["ur_exists"] and
                item["en_hreflang_ok"] and item["ur_hreflang_ok"]):
            parity_mismatches.append(item)
        parity_pairs.append(item)

    # ------------------------------------------------------------------
    # Images inventory
    # ------------------------------------------------------------------
    assets_dir = SITE / "assets"
    asset_files = sorted(p for p in assets_dir.rglob("*") if p.is_file()
                         and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"))
    all_page_raw = "\n".join(parsed[r]["raw"] for r in actual_pages)
    all_css_raw = "\n".join(css_raws.values())
    images: list[dict] = []
    for path in asset_files:
        rel_asset = path.relative_to(SITE).as_posix()
        info = image_info(path)
        used_in = []
        basename = path.name
        for r, pinfo in parsed.items():
            if basename in pinfo["raw"]:
                used_in.append(r)
        if basename in all_css_raw and "css" not in used_in:
            used_in.append("css")
        flags = []
        if info["bytes"] > 200 * 1024:
            flags.append("over_200kb")
        if info["width"] is not None and info["width"] > 1600:
            flags.append("oversized_width")
        if not used_in:
            flags.append("unused")
        rec = {"path": rel_asset, "bytes": info["bytes"],
               "width": info["width"], "height": info["height"],
               "format": info["format"], "used": bool(used_in),
               "used_in": used_in, "flags": flags}
        if "format_error" in info:
            rec["format_error"] = info["format_error"]
        images.append(rec)
        if "over_200kb" in flags:
            audit.add("warning", "image_weight", f"Image exceeds 200 KB: {rel_asset} ({info['bytes']:,} bytes)")
        if "oversized_width" in flags:
            audit.add("warning", "image_dimensions", f"Image wider than 1600 px: {rel_asset} ({info['width']}x{info['height']})")
        if "unused" in flags:
            audit.add("warning", "unused_image", f"Image is referenced nowhere in site HTML/CSS: {rel_asset} ({info['bytes']:,} bytes)")

    screenshots = [im for im in images if im["path"].startswith("assets/screenshots/")]
    screenshot_checks = []
    for name in EXPECTED_SCREENSHOTS:
        rel_asset = "assets/screenshots/" + name
        rec = next((im for im in images if im["path"] == rel_asset), None)
        entry = {"name": name, "exists": rec is not None,
                 "bytes": rec["bytes"] if rec else None,
                 "width": rec["width"] if rec else None,
                 "height": rec["height"] if rec else None,
                 "used": rec["used"] if rec else False,
                 "expected_dimensions_ok": bool(rec and rec["width"] == 540 and rec["height"] == 1203)}
        screenshot_checks.append(entry)
        if not entry["exists"]:
            audit.add("error", "screenshots", f"Expected screenshot missing: {rel_asset}")
        elif not entry["expected_dimensions_ok"]:
            audit.add("warning", "screenshots",
                      f"Screenshot {name} dimensions {entry['width']}x{entry['height']} (expected 540x1203)")
        elif not entry["used"]:
            audit.add("warning", "screenshots", f"Screenshot {name} is not referenced in site HTML")
    extra_shot_files = sorted(im["path"] for im in screenshots
                              if Path(im["path"]).name not in EXPECTED_SCREENSHOTS)
    og_image = next((im for im in images if im["path"] == "assets/og.png"), None)
    if og_image is None:
        audit.add("error", "og_image", "assets/og.png is missing")
    elif (og_image["width"], og_image["height"]) != (1200, 630):
        audit.add("warning", "og_image",
                  f"assets/og.png is {og_image['width']}x{og_image['height']}, expected 1200x630")

    # ------------------------------------------------------------------
    # CSS checks
    # ------------------------------------------------------------------
    css_scan = []
    css_external_refs: list[dict] = []
    for css_rel, css_text in css_raws.items():
        css_path = SITE / css_rel
        external_urls = []
        for m in re.finditer(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", css_text, re.IGNORECASE):
            ref = m.group(2).strip()
            if ref.startswith("data:") or ref.startswith("#"):
                continue
            if re.match(r"^(https?:)?//", ref):
                external_urls.append(ref)
                css_external_refs.append({"css": css_rel, "url": ref})
                audit.add("warning", "external_resource", f"External URL in CSS: {ref}")
                continue
            clean = ref.split("?")[0].split("#")[0]
            target = (css_path.parent / unquote(clean)).resolve()
            try:
                target.relative_to(SITE.resolve())
                ok = target.is_file()
            except ValueError:
                ok = False
            if not ok:
                audit.add("error", "broken_resource", f"Missing CSS url() target '{ref}' in {css_rel}")
        imports = re.findall(r"@import\s+(?:url\()?['\"]?([^'\");\s]+)", css_text, re.IGNORECASE)
        for imp in imports:
            if re.match(r"^(https?:)?//", imp):
                css_external_refs.append({"css": css_rel, "url": imp})
                audit.add("warning", "external_resource", f"External @import in CSS: {imp}")
        css_scan.append({
            "path": css_rel,
            "bytes": css_path.stat().st_size,
            "external_urls": external_urls,
            "imports": imports,
            "font_face_count": len(re.findall(r"@font-face", css_text, re.IGNORECASE)),
            "has_focus_visible": ":focus-visible" in css_text,
            "has_reduced_motion": "prefers-reduced-motion" in css_text,
            "media_queries": re.findall(r"@media[^{]+", css_text),
        })
        if "@/" in css_text:
            audit.add("error", "placeholders", f"Unresolved '@/' placeholder in {css_rel}")
    for item in css_external_refs:
        add_external(item["url"], item["css"])

    # ------------------------------------------------------------------
    # Internal links stats from pages
    # ------------------------------------------------------------------
    broken_targets = internal_link_stats["broken_targets"]
    broken_anchors = internal_link_stats["broken_anchors"]

    # ------------------------------------------------------------------
    # Sitemap + robots
    # ------------------------------------------------------------------
    sitemap_path = SITE / "sitemap.xml"
    sitemap_info = {
        "exists": sitemap_path.is_file(),
        "url_count": 0,
        "urls": [],
        "missing_from_sitemap": [],
        "extra_in_sitemap": [],
        "nonexistent_targets": [],
        "alternate_mismatches": [],
        "parse_error": None,
    }
    if sitemap_path.is_file():
        try:
            tree = ET.parse(sitemap_path)
            root = tree.getroot()
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
                  "xhtml": "http://www.w3.org/1999/xhtml"}
            sitemap_locs: list[str] = []
            for url_el in root.findall("sm:url", ns):
                loc = (url_el.findtext("sm:loc", default="", namespaces=ns) or "").strip()
                if not loc:
                    continue
                sitemap_locs.append(loc)
                alts = {}
                for alt in url_el.findall("xhtml:link", ns):
                    alts[alt.attrib.get("hreflang", "").strip().lower()] = alt.attrib.get("href", "").strip()
                target_rel = absolute_site_rel(loc)
                loc_exists = bool(target_rel and (SITE / target_rel).is_file())
                if not loc_exists:
                    sitemap_info["nonexistent_targets"].append(loc)
                exp_alt = None
                if target_rel and target_rel != "404.html":
                    if is_urdu(target_rel):
                        en_rel, ur_rel = target_rel[3:], target_rel
                    else:
                        en_rel, ur_rel = target_rel, "ur/" + target_rel
                    exp_alt = {"en": BASE + url_path(en_rel),
                               "ur": BASE + url_path(ur_rel),
                               "x-default": BASE + url_path(en_rel)}
                alt_ok = (exp_alt is None or alts == exp_alt)
                if not alt_ok:
                    sitemap_info["alternate_mismatches"].append({"loc": loc, "found": alts, "expected": exp_alt})
                sitemap_info["urls"].append({"loc": loc, "exists": loc_exists,
                                             "file": target_rel, "alternates": alts,
                                             "alternates_ok": alt_ok})
            sitemap_info["url_count"] = len(sitemap_locs)
            expected_urls = {BASE + url_path(r) for r in actual_pages if r != "404.html"}
            loc_set = set(sitemap_locs)
            sitemap_info["missing_from_sitemap"] = sorted(expected_urls - loc_set)
            sitemap_info["extra_in_sitemap"] = sorted(loc_set - expected_urls)
        except Exception as exc:
            sitemap_info["parse_error"] = str(exc)
            audit.add("error", "sitemap", f"sitemap.xml parse error: {exc}")
    else:
        audit.add("error", "sitemap", "sitemap.xml is missing")
    if sitemap_info["parse_error"] is None:
        for loc in sitemap_info["nonexistent_targets"]:
            audit.add("error", "sitemap", f"Sitemap URL has no local file: {loc}")
        for loc in sitemap_info["missing_from_sitemap"]:
            audit.add("error", "sitemap", f"Page missing from sitemap.xml: {loc}")
        for loc in sitemap_info["extra_in_sitemap"]:
            audit.add("error", "sitemap", f"Sitemap URL has no matching HTML page: {loc}")
        for mm in sitemap_info["alternate_mismatches"]:
            audit.add("warning", "sitemap", f"Sitemap alternates mismatch for {mm['loc']}: {mm['found']}")

    robots_path = SITE / "robots.txt"
    robots_text = robots_path.read_text(encoding="utf-8", errors="replace") if robots_path.is_file() else ""
    sitemap_refs = re.findall(r"(?im)^\s*Sitemap:\s*(\S+)\s*$", robots_text)
    expected_sitemap_url = BASE + "/sitemap.xml"
    robots_ok = expected_sitemap_url in sitemap_refs
    if not robots_path.is_file():
        audit.add("error", "robots", "robots.txt is missing")
    elif not robots_ok:
        audit.add("error", "robots", f"robots.txt does not reference {expected_sitemap_url} (found: {sitemap_refs})")

    # ------------------------------------------------------------------
    # Duplicate content (5-word shingles, within same language, main text)
    # ------------------------------------------------------------------
    texts: dict[str, set] = {}
    for rel in actual_pages:
        dom = parsed[rel]["dom"]
        main = dom.find("main") or dom.find("body") or dom
        text = main.text_content()
        texts[rel] = shingles(text, 5)
    dup_pairs = []
    top_pairs = []
    rels = sorted(actual_pages)
    for i in range(len(rels)):
        for j in range(i + 1, len(rels)):
            a, b = rels[i], rels[j]
            if is_urdu(a) != is_urdu(b):
                continue
            sa, sb = texts[a], texts[b]
            if not sa or not sb:
                continue
            inter = len(sa & sb)
            union = len(sa | sb)
            jac = inter / union if union else 0.0
            cont = inter / min(len(sa), len(sb)) if min(len(sa), len(sb)) else 0.0
            rec = {"a": a, "b": b, "jaccard": round(jac, 4),
                   "containment": round(cont, 4),
                   "shingles": [len(sa), len(sb)], "shared": inter}
            top_pairs.append(rec)
            if jac > 0.65 or cont > 0.65:
                dup_pairs.append(rec)
    top_pairs.sort(key=lambda r: max(r["jaccard"], r["containment"]), reverse=True)
    dup_pairs.sort(key=lambda r: max(r["jaccard"], r["containment"]), reverse=True)
    for d in dup_pairs:
        audit.add("warning", "duplicate_content",
                  f"Similar content {d['a']} vs {d['b']} (jaccard={d['jaccard']}, containment={d['containment']})")

    # ------------------------------------------------------------------
    # External links
    # ------------------------------------------------------------------
    external_links = []
    for url in sorted(external_map):
        entry = {"url": url, "sources": sorted(external_map[url]["sources"]),
                 "status": None, "classification": "not_checked"}
        external_links.append(entry)
    if args.check_external:
        for entry in external_links:
            check_url = entry["url"].split("#")[0]
            req = urllib.request.Request(check_url, headers={
                "User-Agent": FIREFOX_UA,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
            }, method="GET")
            status = None
            error = None
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    status = getattr(resp, "status", resp.getcode())
            except urllib.error.HTTPError as exc:
                status = exc.code
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
            entry["status"] = status
            if error:
                entry["classification"] = "error"
                entry["error"] = error
                audit.add("warning", "external_link",
                          f"External link could not be checked: {entry['url']} ({error})")
            elif status in (200, 301, 302) or (status is not None and 200 <= status < 300):
                entry["classification"] = "ok"
            elif status in (403, 429):
                entry["classification"] = "blocked_reachable"
                audit.add("info", "external_link",
                          f"External link reachable but blocked ({status}): {entry['url']}")
            else:
                entry["classification"] = "bad_status"
                audit.add("warning", "external_link",
                          f"External link returned HTTP {status}: {entry['url']}")

    # ------------------------------------------------------------------
    # Performance observations
    # ------------------------------------------------------------------
    weights = sorted([(p["path"], p["bytes"]) for p in pages], key=lambda x: x[1], reverse=True)
    html_sizes = [p["bytes"] for p in pages]
    css_total = sum(c["bytes"] for c in css_scan)
    images_total = sum(im["bytes"] for im in images)
    external_resource_count = sum(len(p["external_resources"]) for p in pages)
    inline_scripts_total = sum(p["inline_script_count"] for p in pages)
    inline_non_jsonld_total = sum(p["inline_script_non_jsonld_count"] for p in pages)
    performance = {
        "page_count": len(pages),
        "html_total_bytes": sum(html_sizes),
        "html_min_bytes": min(html_sizes) if html_sizes else 0,
        "html_max_bytes": max(html_sizes) if html_sizes else 0,
        "html_median_bytes": int(statistics.median(html_sizes)) if html_sizes else 0,
        "page_weights": [{"path": r, "bytes": b} for r, b in weights],
        "css_files": css_scan,
        "css_total_bytes": css_total,
        "images_total_bytes": images_total,
        "asset_file_count": len(images),
        "external_resource_requests": external_resource_count,
        "external_css_refs": css_external_refs,
        "inline_script_count_total": inline_scripts_total,
        "inline_non_jsonld_script_count_total": inline_non_jsonld_total,
        "no_external_fonts_or_frameworks": (external_resource_count == 0 and len(css_external_refs) == 0),
    }

    # ------------------------------------------------------------------
    # APK comparison
    # ------------------------------------------------------------------
    new_apk_path = Path(args.apk) if args.apk else ROOT / "release" / "android" / "FraudWeave-0.2.3.apk"
    old_apk_path = Path(args.old_apk) if args.old_apk else ROOT / "release" / "android" / "scamstop-0.2.0-release-unsigned.apk"
    apk = {
        "new": {"path": str(new_apk_path), "exists": new_apk_path.is_file(),
                "bytes": None, "sha256": None},
        "old_build": {"path": str(old_apk_path), "exists": old_apk_path.is_file(),
                      "bytes": None},
        "old_public_0_2_1": {"bytes": args.old_public_size},
        "deltas": {},
    }
    if new_apk_path.is_file():
        apk["new"]["bytes"] = new_apk_path.stat().st_size
        apk["new"]["sha256"] = sha256_file(new_apk_path)
        apk["new"]["matches_expected_1582532"] = apk["new"]["bytes"] == EXPECTED_NEW_APK_SIZE
        if apk["new"]["bytes"] != EXPECTED_NEW_APK_SIZE:
            audit.add("warning", "apk",
                      f"New APK size {apk['new']['bytes']:,} differs from expected {EXPECTED_NEW_APK_SIZE:,}")
    else:
        audit.add("warning", "apk", f"APK not found at {new_apk_path}")
    if old_apk_path.is_file():
        apk["old_build"]["bytes"] = old_apk_path.stat().st_size
    if apk["new"]["bytes"] is not None and apk["old_build"]["bytes"]:
        delta = apk["new"]["bytes"] - apk["old_build"]["bytes"]
        apk["deltas"]["vs_old_build"] = {
            "delta_bytes": delta,
            "delta_pct": round(delta / apk["old_build"]["bytes"] * 100, 2),
        }
    if apk["new"]["bytes"] is not None and args.old_public_size:
        delta = apk["new"]["bytes"] - args.old_public_size
        apk["deltas"]["vs_public_0_2_1"] = {
            "old_bytes": args.old_public_size,
            "new_bytes": apk["new"]["bytes"],
            "delta_bytes": delta,
            "delta_pct": round(delta / args.old_public_size * 100, 2),
            "matches_expected_delta_13340": delta == 13340,
        }
    if args.old_public_size and apk["new"]["bytes"] is not None and args.old_public_size != OLD_PUBLIC_SIZE:
        apk["deltas"]["vs_public_0_2_1"]["note"] = f"constant override; default is {OLD_PUBLIC_SIZE}"

    # Check homepage download SHA matches real APK
    if home_info.get("download_sha256") and apk["new"]["sha256"]:
        if home_info["download_sha256"] != apk["new"]["sha256"]:
            audit.add("error", "homepage",
                      "Homepage download SHA-256 does not match release APK", "index.html")
        home_info["download_sha256_matches_apk"] = home_info["download_sha256"] == apk["new"]["sha256"]

    # ------------------------------------------------------------------
    # Summary + JSON
    # ------------------------------------------------------------------
    sev_counts = Counter(i["severity"] for i in audit.issues)
    checks_counts = Counter(i["check"] for i in audit.issues)
    summary = {
        "severity_counts": {
            "error": sev_counts.get("error", 0),
            "warning": sev_counts.get("warning", 0),
            "info": sev_counts.get("info", 0),
        },
        "total_issues": len(audit.issues),
        "issues_by_check": dict(sorted(checks_counts.items())),
        "page_count": len(pages),
        "expected_page_count": len(EXPECTED_PAGES),
        "missing_pages": missing_pages,
        "extra_pages": extra_pages,
        "internal_links_checked": internal_link_stats["checked"],
        "broken_links": len(broken_targets),
        "broken_anchors": len(broken_anchors),
        "placeholders_remaining": len(placeholders_remaining),
        "nav_issues": checks_counts.get("nav", 0),
        "homepage_failed_checks": [c["name"] for c in home_checks if not c["ok"]],
        "duplicate_title_groups": len(duplicate_titles),
        "duplicate_description_groups": len(duplicate_descriptions),
        "duplicate_content_pairs": len(dup_pairs),
        "sitemap_url_count": sitemap_info["url_count"],
        "sitemap_missing": len(sitemap_info["missing_from_sitemap"]),
        "sitemap_extra": len(sitemap_info["extra_in_sitemap"]),
        "sitemap_nonexistent": len(sitemap_info["nonexistent_targets"]),
        "robots_ok": robots_ok,
        "external_links_count": len(external_links),
        "external_links_checked": bool(args.check_external),
        "screenshot_checks_passed": sum(1 for s in screenshot_checks if s["exists"] and s["expected_dimensions_ok"]),
        "css_bytes": css_total,
        "html_total_bytes": performance["html_total_bytes"],
        "images_total_bytes": images_total,
        "apk_new_bytes": apk["new"]["bytes"],
        "apk_delta_vs_0_2_1": apk["deltas"].get("vs_public_0_2_1", {}).get("delta_bytes"),
        "apk_delta_pct_vs_0_2_1": apk["deltas"].get("vs_public_0_2_1", {}).get("delta_pct"),
    }

    data = {
        "generated_at": generated_at,
        "site_root": str(SITE),
        "domain": DOMAIN,
        "options": {
            "check_external": bool(args.check_external),
            "apk": str(new_apk_path),
            "old_apk": str(old_apk_path),
            "old_public_size": args.old_public_size,
        },
        "summary": summary,
        "pages": pages,
        "homepage": {"checks": home_checks, "info": home_info},
        "navigation": {
            "expected_labels": NAV_LABELS,
            "note": "404.html is intentionally minimal and has no main nav.",
        },
        "internal_links": {
            "checked": internal_link_stats["checked"],
            "broken_targets": broken_targets,
            "broken_anchors": broken_anchors,
            "placeholders": placeholders_remaining,
        },
        "language_parity": {"pairs": parity_pairs, "mismatches": parity_mismatches},
        "sitemap": sitemap_info,
        "robots": {"exists": robots_path.is_file(), "text": robots_text,
                   "sitemap_refs": sitemap_refs, "ok": robots_ok},
        "images": {
            "assets": images,
            "screenshots": screenshot_checks,
            "extra_screenshot_files": extra_shot_files,
            "og_image": og_image,
        },
        "duplicate_content": {
            "method": "5-word shingles over visible <main> text, same language only",
            "threshold": 0.65,
            "flagged": dup_pairs,
            "top_pairs": top_pairs[:10],
        },
        "external_links": external_links,
        "performance": performance,
        "apk": apk,
        "issues": audit.issues,
    }
    return data


# --------------------------------------------------------------------------
# Markdown renderer
# --------------------------------------------------------------------------
def render_markdown(data: dict) -> str:
    s = data["summary"]
    perf = data["performance"]
    lines: list[str] = []
    lines += [
        "# FraudWeave Website Audit",
        "",
        f"Generated: {data['generated_at']} by `scripts/audit_website.py`.",
        f"Scope: `website/` ({s['page_count']} HTML pages), static audit; "
        f"external links {'checked' if s['external_links_checked'] else 'listed only (not requested)'}.",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| HTML pages found | {s['page_count']} (expected {s['expected_page_count']}) |",
        f"| Errors | {s['severity_counts']['error']} |",
        f"| Warnings | {s['severity_counts']['warning']} |",
        f"| Info | {s['severity_counts']['info']} |",
        f"| Total issues | {s['total_issues']} |",
        f"| Internal links checked | {s['internal_links_checked']} |",
        f"| Broken internal link targets | {s['broken_links']} |",
        f"| Broken #anchors | {s['broken_anchors']} |",
        f"| Unresolved `@/` or template placeholders | {s['placeholders_remaining']} |",
        f"| Nav issues | {s['nav_issues']} |",
        f"| Homepage failed checks | {len(s['homepage_failed_checks'])} {s['homepage_failed_checks'] or ''} |",
        f"| Duplicate title groups / description groups | {s['duplicate_title_groups']} / {s['duplicate_description_groups']} |",
        f"| Duplicate content pairs > 0.65 | {s['duplicate_content_pairs']} |",
        f"| Sitemap URLs | {s['sitemap_url_count']} (missing {s['sitemap_missing']}, extra {s['sitemap_extra']}, nonexistent {s['sitemap_nonexistent']}) |",
        f"| robots.txt sitemap reference | {'ok' if s['robots_ok'] else 'missing/mismatch'} |",
        f"| External links found | {s['external_links_count']} |",
        f"| Screenshot checks passed | {s['screenshot_checks_passed']}/{len(data['images']['screenshots'])} |",
        f"| HTML total bytes | {perf['html_total_bytes']:,} |",
        f"| CSS total bytes | {perf['css_total_bytes']:,} |",
        f"| Image assets total bytes | {perf['images_total_bytes']:,} |",
        f"| APK new bytes | {fmt_bytes(data['apk']['new']['bytes'])} |",
        "",
    ]

    # Homepage
    lines += ["## Homepage and navigation", "",
              "| Homepage check | Result | Detail |", "|---|---|---|"]
    for c in data["homepage"]["checks"]:
        lines.append(f"| {c['name']} | {'PASS' if c['ok'] else 'FAIL'} | {c['detail'].replace('|', '/')} |")
    lines += ["", "Main nav is checked on every page except 404: only Home, About and Download links "
              "plus the language pill are allowed. All 22 non-404 pages were checked against the "
              "expected labels and targets.", ""]

    # SEO
    lines += ["## SEO", ""]
    lines += ["| Page | Title len | Desc len | Canonical | OG | Twitter | JSON-LD parse | JSON-LD types | H1s |",
              "|---|---|---|---|---|---|---|---|---|"]
    for p in data["pages"]:
        og_ok = all(p["og"].get(k) for k in ("og:title", "og:description", "og:type", "og:url", "og:image", "og:site_name", "og:locale"))
        tw_ok = all(p["twitter"].get(k) for k in ("twitter:card", "twitter:title", "twitter:description", "twitter:image"))
        jl_ok = p["jsonld"]["valid"] and p["jsonld"]["block_count"] > 0
        lines.append(
            f"| {p['path']} | {p['title_length']} | {p['description_length']} | "
            f"{'yes' if p['canonical'] else 'no'} | {'ok' if og_ok else 'missing'} | "
            f"{'ok' if tw_ok else 'missing'} | {'ok' if jl_ok else ('n/a' if p['path'] == '404.html' else 'fail')} | "
            f"{', '.join(p['jsonld']['types']) or '-'} | {p['h1_count']} |")
    lines += [
        "",
        "- Title length target 15-65, meta description target 50-160. Out-of-range values are warnings, not failures of the site build.",
        "- 404.html is intentionally minimal (`noindex`, English-only, no canonical/hreflang/OG/JSON-LD/nav) and is excluded from SEO parity checks.",
        "",
        "### Sitemap and robots",
        "",
        f"- `website/sitemap.xml`: {data['sitemap']['url_count']} URLs, all mapping to local files: "
        f"{'yes' if not data['sitemap']['nonexistent_targets'] else 'NO'}.",
        f"- Missing from sitemap: {data['sitemap']['missing_from_sitemap'] or 'none'}.",
        f"- Extra in sitemap: {data['sitemap']['extra_in_sitemap'] or 'none'}.",
        f"- Sitemap alternate mismatches: {len(data['sitemap']['alternate_mismatches'])}.",
        f"- `robots.txt` sitemap reference: `{', '.join(data['robots']['sitemap_refs']) or 'none'}` -> {'ok' if data['robots']['ok'] else 'FAIL'}.",
        "",
        "### Language parity",
        "",
        f"- EN/UR pairs: {len(data['language_parity']['pairs'])}, mismatches: {len(data['language_parity']['mismatches'])}.",
        "- Every non-404 page checked for reciprocal `en`, `ur`, `x-default` hreflang; `x-default` must equal the English URL.",
        "",
    ]
    if data["language_parity"]["mismatches"]:
        for mm in data["language_parity"]["mismatches"]:
            lines.append(f"- Mismatch: `{mm}`")
        lines.append("")

    # Links & duplication
    lines += ["## Internal links, duplicate content, external links", ""]
    lines.append(f"- Internal links checked: {data['internal_links']['checked']}; broken targets: "
                 f"{len(data['internal_links']['broken_targets'])}; broken anchors: "
                 f"{len(data['internal_links']['broken_anchors'])}; placeholder leftovers: "
                 f"{len(data['internal_links']['placeholders'])}.")
    for b in data["internal_links"]["broken_targets"]:
        lines.append(f"  - broken target: `{b['page']}` -> `{b['href']}`")
    for b in data["internal_links"]["broken_anchors"]:
        lines.append(f"  - broken anchor: `{b['page']}` -> `{b['href']}`")
    dc = data["duplicate_content"]
    lines.append(f"- Duplicate content: {len(dc['flagged'])} pair(s) above threshold 0.65 "
                 f"(5-word shingles over visible `<main>` text, same language).")
    if dc["flagged"]:
        for d in dc["flagged"]:
            lines.append(f"  - `{d['a']}` vs `{d['b']}`: jaccard {d['jaccard']}, containment {d['containment']}")
    elif dc["top_pairs"]:
        t = dc["top_pairs"][0]
        lines.append(f"  - Highest pair: `{t['a']}` vs `{t['b']}`: jaccard {t['jaccard']}, containment {t['containment']}.")
    lines.append(f"- External links listed: {len(data['external_links'])}.")
    if data["external_links"]:
        lines += ["", "| External URL | Sources | Status | Classification |", "|---|---|---|---|"]
        for e in data["external_links"]:
            lines.append(f"| {e['url']} | {', '.join(e['sources'][:4])}{'...' if len(e['sources']) > 4 else ''} | "
                         f"{e['status'] if e['status'] is not None else '-'} | {e['classification']} |")
    lines.append("")

    # Performance
    lines += ["## Performance observations", "",
              f"- Pages: {perf['page_count']}. HTML total: {perf['html_total_bytes']:,} bytes; "
              f"min {perf['html_min_bytes']:,}, median {perf['html_median_bytes']:,}, max {perf['html_max_bytes']:,}.",
              f"- CSS: {perf['css_total_bytes']:,} bytes across {len(perf['css_files'])} file(s) "
              f"({', '.join(c['path'] + ' ' + format(c['bytes'], ',') + ' B' for c in perf['css_files'])}).",
              f"- Images/assets inventory: {perf['asset_file_count']} files, {perf['images_total_bytes']:,} bytes.",
              f"- External resource requests in pages: {perf['external_resource_requests']}; "
              f"external CSS URLs: {len(perf['external_css_refs'])}; external fonts or JS frameworks: "
              f"{'none found' if perf['no_external_fonts_or_frameworks'] else 'PRESENT'}.",
              f"- Inline `<script>` blocks: {perf['inline_script_count_total']} total "
              f"({perf['inline_non_jsonld_script_count_total']} non-JSON-LD); "
              f"JSON-LD blocks are data, not executable JS.",
              "", "Heaviest pages by HTML bytes:", "", "| Page | Bytes |", "|---|---|"]
    for item in perf["page_weights"][:6]:
        lines.append(f"| {item['path']} | {item['bytes']:,} |")
    lines.append("")

    # Images
    lines += ["## Images", "", "| Asset | Bytes | Dimensions | Used | Flags |", "|---|---|---|---|---|"]
    for im in data["images"]["assets"]:
        dims = f"{im['width']}x{im['height']}" if im["width"] else "n/a"
        lines.append(f"| {im['path']} | {im['bytes']:,} | {dims} | {'yes' if im['used'] else 'NO'} | "
                     f"{', '.join(im['flags']) or '-'} |")
    lines.append("")
    lines += ["## Accessibility signals", ""]
    no_alt = sum(1 for p in data["pages"] if p["images"]["missing_alt"])
    no_dims = sum(1 for p in data["pages"] if p["images"]["missing_width"] or p["images"]["missing_height"])
    no_load = sum(p["images"]["missing_loading"].__len__() for p in data["pages"])
    h1_bad = [p["path"] for p in data["pages"] if p["h1_count"] != 1]
    head_issues = [p["path"] for p in data["pages"] if p["heading_issues"]]
    lines.append(f"- Pages with `<img>` missing `alt`: {no_alt}.")
    lines.append(f"- Pages with `<img>` missing width/height: {no_dims}.")
    lines.append(f"- Image instances missing `loading`: {no_load} (logos only; loading is not required for above-the-fold logos).")
    lines.append(f"- Pages with H1 count != 1: {h1_bad or 'none'}.")
    lines.append(f"- Pages with heading-order notes: {head_issues or 'none'}.")
    lines.append("")

    # APK
    apk = data["apk"]
    lines += ["## APK size comparison", ""]
    if apk["new"]["bytes"] is not None:
        lines.append(f"- Release APK `{Path(apk['new']['path']).name}`: {apk['new']['bytes']:,} bytes; "
                     f"SHA-256 `{apk['new']['sha256']}`.")
    else:
        lines.append(f"- Release APK not found at `{apk['new']['path']}`.")
    if apk["old_build"]["bytes"] is not None:
        d = apk["deltas"].get("vs_old_build", {})
        lines.append(f"- Previous in-repo build {Path(apk['old_build']['path']).name}: "
                     f"{apk['old_build']['bytes']:,} bytes; new vs old build: "
                     f"{d.get('delta_bytes', 0):+,} bytes ({d.get('delta_pct', 0):+.2f}%).")
    pub = apk["deltas"].get("vs_public_0_2_1")
    if pub:
        lines.append(f"- Public v0.2.1 constant: {pub['old_bytes']:,} bytes; v0.2.3 new: "
                     f"{pub['new_bytes']:,} bytes; delta: {pub['delta_bytes']:+,} bytes "
                     f"({pub['delta_pct']:+.2f}%).")
    lines.append("")

    # Issues
    lines += ["## Issues", ""]
    grouped = defaultdict(list)
    for issue in data["issues"]:
        grouped[issue["severity"]].append(issue)
    for sev in ("error", "warning", "info"):
        items = grouped.get(sev, [])
        lines.append(f"### {sev.capitalize()} ({len(items)})")
        lines.append("")
        if not items:
            lines.append("- none")
        else:
            for it in items:
                pg = f" `{it['page']}`" if it.get("page") else ""
                lines.append(f"- [{it['check']}]{pg} {it['message']}")
        lines.append("")
    lines += [
        "## Notes",
        "",
        "- Static audit only: no browser rendering, Lighthouse score, or real-device layout test was run.",
        "- External link GET checks are optional (`--check-external`); 403/429 responses are reported as blocked but reachable.",
        "- Page weights measure HTML bytes only; CSS and image totals are listed separately.",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Audit the FraudWeave static website.")
    ap.add_argument("--check-external", action="store_true",
                    help="Perform live GET checks for external links (15s timeout).")
    ap.add_argument("--apk", default=None, help="New APK path override.")
    ap.add_argument("--old-apk", default=None, help="Old build APK path override.")
    ap.add_argument("--old-public-size", type=int, default=OLD_PUBLIC_SIZE,
                    help="Public v0.2.1 APK size in bytes (default 1569192).")
    args = ap.parse_args()
    data = run_audit(args)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(render_markdown(data), encoding="utf-8")
    s = data["summary"]
    print("FraudWeave website audit")
    print(f"pages={s['page_count']} errors={s['severity_counts']['error']} "
          f"warnings={s['severity_counts']['warning']} info={s['severity_counts']['info']}")
    print(f"links_checked={s['internal_links_checked']} broken_links={s['broken_links']} "
          f"broken_anchors={s['broken_anchors']} placeholders={s['placeholders_remaining']}")
    print(f"nav_issues={s['nav_issues']} homepage_failed={s['homepage_failed_checks']}")
    print(f"sitemap_urls={s['sitemap_url_count']} missing={s['sitemap_missing']} "
          f"extra={s['sitemap_extra']} robots_ok={s['robots_ok']}")
    print(f"duplicate_content_pairs={s['duplicate_content_pairs']} "
          f"html_bytes={s['html_total_bytes']} css_bytes={s['css_bytes']}")
    if s["apk_new_bytes"]:
        print(f"apk_bytes={s['apk_new_bytes']:,} delta_vs_0.2.1={s['apk_delta_vs_0_2_1']:+,} "
              f"({s['apk_delta_pct_vs_0_2_1']:+.2f}%)")
    print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"audit_website.py failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
