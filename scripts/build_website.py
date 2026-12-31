#!/usr/bin/env python3
"""Static site generator for the FraudWeave website (Python 3 stdlib only).

Reads scripts/site_content_en.py and scripts/site_content_ur.py, then renders
the bilingual static site into website/.
"""
from __future__ import annotations

import html
import importlib
import json
import posixpath
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Config constants
# ---------------------------------------------------------------------------
VERSION = "0.2.3"
VERSION_CODE = 5
APK_NAME = f"FraudWeave-{VERSION}.apk"
REPO_URL = "https://github.com/0xgf-18/FraudWeave"
PROFILE_URL = "https://github.com/0xgf-18"
ISSUES_URL = f"{REPO_URL}/issues"
RELEASES_URL = f"{REPO_URL}/releases"
APK_URL = f"{REPO_URL}/releases/latest/download/{APK_NAME}"
DOWNLOAD_URL = APK_URL

# Release artifact facts for v0.2.3 (versionCode 5).
# Source: android/app/build/outputs/apk/release/app-release.apk (built 2026-12-31).
APK_BYTES = 1_587_241
APK_SHA256 = "9ed5ba2cbc162f5e1a2d8d5da54f5e4337920a8c57df3dc264d37d2e0a4b5c23"
APK_SIZE_LABEL = "1.51 MiB"
RELEASE_DATE = "2026-12-31"
SIGNING_CERT = (
    "9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:"
    "78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19"
)

RELEASE_NOTES_URL = f"{REPO_URL}/blob/main/release/android/RELEASE_NOTES.md"
DOMAIN = "https://0xgf-18.github.io/FraudWeave/"
OG_IMAGE = DOMAIN + "assets/og.png"
THEME_COLOR = "#042f2b"

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
OUT_DIR = REPO_ROOT / "website"
CONTENT_MODULES = ("site_content_en.py", "site_content_ur.py")

KEYS = [
    "index",
    "message-checker",
    "link-checker",
    "screenshot-checker",
    "android-app",
    "how-it-works",
    "research",
    "about",
    "faq",
    "privacy",
    "security",
]

# key -> output paths (relative to website root), sitemap priority, changefreq.
PAGES_SPEC = [
    {"key": "index", "en": "index.html", "ur": "ur/index.html",
     "priority": "1.0", "changefreq": "weekly"},
    {"key": "message-checker", "en": "message-checker/index.html",
     "ur": "ur/message-checker/index.html", "priority": "0.8", "changefreq": "monthly"},
    {"key": "link-checker", "en": "phishing-link-checker/index.html",
     "ur": "ur/phishing-link-checker/index.html", "priority": "0.8", "changefreq": "monthly"},
    {"key": "screenshot-checker", "en": "screenshot-checker/index.html",
     "ur": "ur/screenshot-checker/index.html", "priority": "0.8", "changefreq": "monthly"},
    {"key": "android-app", "en": "android-app/index.html",
     "ur": "ur/android-app/index.html", "priority": "0.8", "changefreq": "monthly"},
    {"key": "how-it-works", "en": "how-it-works/index.html",
     "ur": "ur/how-it-works/index.html", "priority": "0.8", "changefreq": "monthly"},
    {"key": "research", "en": "research/index.html",
     "ur": "ur/research/index.html", "priority": "0.7", "changefreq": "monthly"},
    {"key": "about", "en": "about/index.html",
     "ur": "ur/about/index.html", "priority": "0.7", "changefreq": "monthly"},
    {"key": "faq", "en": "faq/index.html",
     "ur": "ur/faq/index.html", "priority": "0.7", "changefreq": "monthly"},
    {"key": "privacy", "en": "privacy.html",
     "ur": "ur/privacy.html", "priority": "0.4", "changefreq": "yearly"},
    {"key": "security", "en": "security.html",
     "ur": "ur/security.html", "priority": "0.4", "changefreq": "yearly"},
]
SPEC_BY_KEY = {spec["key"]: spec for spec in PAGES_SPEC}

TAGLINES = {
    "en": "Connect the Signals. Stop the Scam.",
    "ur": "سگنلز کو جوڑیں۔ دھوکے کو روکیں۔",
}

PLACEHOLDERS = {
    "{{VERSION}}": VERSION,
    "{{VERSION_CODE}}": str(VERSION_CODE),
    "{{APK_BYTES}}": f"{APK_BYTES:,}",
    "{{APK_SIZE}}": APK_SIZE_LABEL,
    "{{APK_SHA256}}": APK_SHA256,
    "{{APK_URL}}": APK_URL,
    "{{CERT}}": SIGNING_CERT,
    "{{RELEASE_DATE}}": RELEASE_DATE,
}


# ---------------------------------------------------------------------------
# Path and text helpers
# ---------------------------------------------------------------------------
def url_path_for(file_rel: str) -> str:
    """URL path relative to DOMAIN for an output file."""
    if file_rel.endswith("index.html"):
        return file_rel[: -len("index.html")]
    return file_rel


def abs_url(file_rel: str) -> str:
    return DOMAIN + url_path_for(file_rel)


def prefix_for(file_rel: str) -> str:
    """Relative prefix from the output file's directory to the site root."""
    directory = posixpath.dirname(file_rel)
    if not directory:
        return ""
    return "../" * len(directory.split("/"))


def relative_href(from_file: str, to_file: str) -> str:
    """Relative link between two output files, keeping directory trailing slash."""
    from_dir = posixpath.dirname(from_file) or "."
    rel = posixpath.relpath(to_file, start=from_dir)
    if to_file.endswith("index.html"):
        rel = rel[: -len("index.html")]
        if rel == "":
            rel = "./"
    return rel


def apply_placeholders(text: str) -> str:
    for token, value in PLACEHOLDERS.items():
        text = text.replace(token, value)
    return text


def resolve_at(text: str, prefix: str) -> str:
    """Replace the @/ site-root prefix with the correct relative prefix.

    Also maps friendly content aliases to the canonical output paths:
    @/link-checker/ -> @/phishing-link-checker/, @/privacy -> @/privacy.html,
    @/security -> @/security.html.
    """
    text = re.sub(r"@/link-checker(?=/|$)", "@/phishing-link-checker", text)
    text = re.sub(r"@/privacy/?(?=$|[#?\"'<])", "@/privacy.html", text)
    text = re.sub(r"@/security/?(?=$|[#?\"'<])", "@/security.html", text)
    return text.replace("@/", prefix if prefix else "./")


def strip_tags(text: str) -> str:
    plain = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", plain).strip()


# ---------------------------------------------------------------------------
# Shared page chrome
# ---------------------------------------------------------------------------
NAV_ITEMS = [
    {"key": "home", "en": "Home", "ur": "ہوم", "href": "@/"},
    {"key": "about", "en": "About", "ur": "تعارف", "href": "@/#about"},
]


def render_header(lang: str, key: str, lang_href: str) -> str:
    is_ur = lang == "ur"
    other = "en" if is_ur else "ur"
    tagline = TAGLINES[lang]
    skip_label = "مواد پر جائیں" if is_ur else "Skip to content"
    menu_label = "مینو" if is_ur else "Menu"
    nav_label = "مرکزی نیویگیشن" if is_ur else "Main navigation"
    download_label = "ڈاؤن لوڈ" if is_ur else "Download"
    pill_label = "English" if is_ur else "اردو"
    pill_aria = "Switch to English" if is_ur else "Switch to Urdu"

    links = []
    for item in NAV_ITEMS:
        active = ' aria-current="page"' if item["key"] == "home" and key == "index" else ""
        label = item["ur"] if is_ur else item["en"]
        links.append(f'<a href="{item["href"]}"{active}>{label}</a>')
    nav_links = "\n        ".join(links)

    return f"""<a class="skip-link" href="#main">{skip_label}</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="@/"><img src="@/assets/logo.svg" alt="" width="38" height="38"><span>FraudWeave<small>{tagline}</small></span></a>
    <button class="nav-toggle" type="button" aria-controls="site-nav" aria-expanded="false">{menu_label}</button>
    <nav class="site-nav" id="site-nav" aria-label="{nav_label}">
        {nav_links}
        <a class="btn btn-primary nav-cta" href="@/#download">{download_label}</a>
        <a class="lang-pill" href="{lang_href}" lang="{other}" hreflang="{other}" aria-label="{pill_aria}">{pill_label}</a>
    </nav>
  </div>
</header>"""


FOOTER_TEXT = {
    "en": {
        "disclaimer": "FraudWeave is an independent project and is not affiliated with any bank, government body, or payment provider.",
        "lang_label": "اردو",
        "explore": "Explore",
        "project": "Project",
        "download": "Download",
        "how": "How it works",
        "faq": "FAQ",
        "about": "About",
        "research": "Research and evaluations",
        "privacy": "Privacy Policy",
        "security": "Security information",
        "github": "GitHub source",
        "releases": "Release history",
        "support": "Support",
        "built": "Built by Fahad (0xGF18)",
    },
    "ur": {
        "disclaimer": "FraudWeave ایک آزاد منصوبہ ہے اور کسی بینک، حکومتی ادارے یا ادائیگی فراہم کنندہ سے وابستہ نہیں ہے۔",
        "lang_label": "English",
        "explore": "دریافت کریں",
        "project": "پروجیکٹ",
        "download": "ڈاؤن لوڈ",
        "how": "طریقہ کار",
        "faq": "سوالات",
        "about": "ڈویلپر کے بارے میں",
        "research": "ریسرچ اور جانچ",
        "privacy": "پرائیویسی پالیسی",
        "security": "سیکیورٹی معلومات",
        "github": "GitHub سورس",
        "releases": "ریلیز کی تاریخ",
        "support": "مدد",
        "built": "تعمیر از Fahad (0xGF18)",
    },
}


def render_footer(lang: str, lang_href: str) -> str:
    t = FOOTER_TEXT[lang]
    other = "en" if lang == "ur" else "ur"
    return f"""<footer class="site-footer">
  <div class="wrap">
    <div class="footer-grid">
      <div class="footer-brand">
        <a class="footer-logo" href="@/"><img src="@/assets/logo.svg" alt="" width="30" height="30"><strong>FraudWeave</strong></a>
        <p>{TAGLINES[lang]}</p>
        <p class="footer-credit">{t["built"]}</p>
      </div>
      <div class="footer-col">
        <h4>{t["explore"]}</h4>
        <ul>
          <li><a href="@/#download">{t["download"]}</a></li>
          <li><a href="@/how-it-works/">{t["how"]}</a></li>
          <li><a href="@/faq/">{t["faq"]}</a></li>
          <li><a href="@/about/">{t["about"]}</a></li>
          <li><a href="@/research/">{t["research"]}</a></li>
        </ul>
      </div>
      <div class="footer-col">
        <h4>{t["project"]}</h4>
        <ul>
          <li><a href="{REPO_URL}">{t["github"]}</a></li>
          <li><a href="{RELEASES_URL}">{t["releases"]}</a></li>
          <li><a href="{ISSUES_URL}">{t["support"]}</a></li>
          <li><a href="@/privacy.html">{t["privacy"]}</a></li>
          <li><a href="@/security.html">{t["security"]}</a></li>
        </ul>
      </div>
    </div>
    <div class="footer-bottom">
      <p>© 2026 FraudWeave · {t["built"]}</p>
      <p><a href="{lang_href}" lang="{other}" hreflang="{other}">{t["lang_label"]}</a> · {t["disclaimer"]}</p>
    </div>
  </div>
</footer>"""


INLINE_JS = """<script>
(function () {
  var toggle = document.querySelector('.nav-toggle');
  var nav = document.getElementById('site-nav');
  if (!toggle || !nav) return;
  toggle.addEventListener('click', function () {
    var open = nav.getAttribute('data-open') === 'true';
    if (open) {
      nav.removeAttribute('data-open');
    } else {
      nav.setAttribute('data-open', 'true');
    }
    toggle.setAttribute('aria-expanded', String(!open));
  });
  nav.addEventListener('click', function (event) {
    var target = event.target;
    if (target && target.closest && target.closest('a')) {
      nav.removeAttribute('data-open');
      toggle.setAttribute('aria-expanded', 'false');
    }
  });
})();
</script>"""


# ---------------------------------------------------------------------------
# Structured data
# ---------------------------------------------------------------------------
def build_json_ld(lang: str, key: str, desc: str, h1_text: str, canonical: str, spec: dict) -> str:
    graph = [
        {
            "@type": "SoftwareApplication",
            "name": "FraudWeave",
            "description": desc,
            "operatingSystem": "Android 8.0+",
            "applicationCategory": "SecurityApplication",
            "softwareVersion": VERSION,
            "downloadUrl": APK_URL,
            "url": DOMAIN,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "author": {
                "@type": "Person",
                "name": "Fahad",
                "alternateName": "0xGF18",
                "url": PROFILE_URL,
            },
        },
        {
            "@type": "WebSite",
            "name": "FraudWeave",
            "url": DOMAIN,
            "inLanguage": lang,
        },
    ]
    if key != "index":
        home_file = spec["en"] if lang == "en" else spec["ur"]
        # Home item is always the language home, not the current subpage.
        home_url = DOMAIN if lang == "en" else abs_url(SPEC_BY_KEY["index"]["ur"])
        graph.append({
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": 1,
                    "name": "Home" if lang == "en" else "ہوم",
                    "item": home_url,
                },
                {
                    "@type": "ListItem",
                    "position": 2,
                    "name": h1_text,
                    "item": canonical,
                },
            ],
        })
    payload = {"@context": "https://schema.org", "@graph": graph}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/")


# ---------------------------------------------------------------------------
# Page renderer
# ---------------------------------------------------------------------------
def render_page(key: str, lang: str, page: dict, all_pages: dict) -> tuple[str, str]:
    spec = SPEC_BY_KEY[key]
    en_file = spec["en"]
    ur_file = spec["ur"]
    current_file = en_file if lang == "en" else ur_file
    other_file = ur_file if lang == "en" else en_file
    prefix = prefix_for(current_file)
    lang_href = relative_href(current_file, other_file)

    title = apply_placeholders(str(page.get("title", "")))
    desc = apply_placeholders(str(page.get("desc", "")))
    kicker = str(page.get("kicker", ""))
    h1 = str(page.get("h1", ""))
    lead = str(page.get("lead", ""))
    body = str(page.get("body", ""))

    canonical = abs_url(current_file)
    en_abs = abs_url(en_file)
    ur_abs = abs_url(ur_file)
    h1_text = strip_tags(apply_placeholders(h1))
    desc_plain = strip_tags(desc)
    title_esc = html.escape(strip_tags(title), quote=True)
    desc_esc = html.escape(desc_plain, quote=True)

    if lang == "ur":
        html_attr = '<html lang="ur" dir="rtl">'
        og_locale = "ur_PK"
        og_locale_alt = "en_US"
    else:
        html_attr = '<html lang="en">'
        og_locale = "en_US"
        og_locale_alt = "ur_PK"

    og_title = html.escape(strip_tags(title), quote=True)
    json_ld = build_json_ld(lang, key, desc_plain, h1_text, canonical, spec)

    body_class = ' class="home"' if key == "index" else ""
    if key == "index":
        hero_block = ""
    else:
        hero_block = f"""<section class="page-hero">
    <div class="wrap">
      <p class="kicker">{kicker}</p>
      <h1>{h1}</h1>
      <p class="lead">{lead}</p>
    </div>
  </section>"""

    header = render_header(lang, key, lang_href)
    footer = render_footer(lang, lang_href)

    doc = f"""<!DOCTYPE html>
{html_attr}
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title_esc}</title>
  <meta name="description" content="{desc_esc}">
  <link rel="canonical" href="{canonical}">
  <link rel="alternate" hreflang="en" href="{en_abs}">
  <link rel="alternate" hreflang="ur" href="{ur_abs}">
  <link rel="alternate" hreflang="x-default" href="{en_abs}">
  <meta name="theme-color" content="{THEME_COLOR}">
  <link rel="icon" type="image/svg+xml" href="@/assets/logo.svg">
  <link rel="stylesheet" href="@/assets/style.css">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="FraudWeave">
  <meta property="og:title" content="{og_title}">
  <meta property="og:description" content="{desc_esc}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{OG_IMAGE}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="FraudWeave — Connect the Signals. Stop the Scam.">
  <meta property="og:locale" content="{og_locale}">
  <meta property="og:locale:alternate" content="{og_locale_alt}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{og_title}">
  <meta name="twitter:description" content="{desc_esc}">
  <meta name="twitter:image" content="{OG_IMAGE}">
  <script type="application/ld+json">
  {json_ld}
  </script>
</head>
<body{body_class}>
{header}

<main id="main">
{hero_block}{body}
</main>

{footer}

{INLINE_JS}
</body>
</html>
"""
    doc = apply_placeholders(doc)
    doc = resolve_at(doc, prefix)
    return current_file, doc


# ---------------------------------------------------------------------------
# Static extras
# ---------------------------------------------------------------------------
def render_sitemap() -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for spec in PAGES_SPEC:
        en_abs = abs_url(spec["en"])
        ur_abs = abs_url(spec["ur"])
        for loc in (en_abs, ur_abs):
            lines.extend([
                "  <url>",
                f"    <loc>{loc}</loc>",
                f'    <xhtml:link rel="alternate" hreflang="en" href="{en_abs}"/>',
                f'    <xhtml:link rel="alternate" hreflang="ur" href="{ur_abs}"/>',
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{en_abs}"/>',
                f"    <lastmod>{RELEASE_DATE}</lastmod>",
                f"    <changefreq>{spec['changefreq']}</changefreq>",
                f"    <priority>{spec['priority']}</priority>",
                "  </url>",
            ])
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def render_robots() -> str:
    return f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}sitemap.xml\n"


def render_404() -> str:
    base = "/FraudWeave/"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex">
  <title>Page not found — FraudWeave</title>
  <meta name="description" content="The page you were looking for was not found. Return to the FraudWeave home page or download the Android app.">
  <meta name="theme-color" content="{THEME_COLOR}">
  <link rel="icon" type="image/svg+xml" href="{base}assets/logo.svg">
  <link rel="stylesheet" href="{base}assets/style.css">
</head>
<body class="error-page">
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{base}"><img src="{base}assets/logo.svg" alt="" width="38" height="38"><span>FraudWeave<small>Connect the Signals. Stop the Scam.</small></span></a>
  </div>
</header>
<main id="main">
  <section class="hero">
    <div class="wrap">
      <p class="kicker">404</p>
      <h1>Page not found</h1>
      <p class="lead">The page you were looking for does not exist or has moved. Go back to the home page or download FraudWeave for Android.</p>
      <div class="actions">
        <a class="btn btn-primary" href="{base}android-app/">Download for Android</a>
        <a class="btn btn-ghost" href="{base}">Back to home</a>
      </div>
    </div>
  </section>
</main>
<footer class="site-footer">
  <div class="wrap">
    <div class="footer-bottom">
      <p>© 2026 FraudWeave · Built by Fahad (0xGF18)</p>
      <p>Not affiliated with any bank or government.</p>
    </div>
  </div>
</footer>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def load_content() -> tuple[dict, dict] | None:
    missing = [name for name in CONTENT_MODULES if not (SCRIPT_DIR / name).exists()]
    if missing:
        print(
            "Missing content module(s): " + ", ".join(f"scripts/{name}" for name in missing)
            + ". Nothing written.",
            file=sys.stderr,
        )
        return None

    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    importlib.invalidate_caches()
    loaded = {}
    for lang, module_name in (("en", "site_content_en"), ("ur", "site_content_ur")):
        module = importlib.import_module(module_name)
        pages = getattr(module, "PAGES", None)
        if not isinstance(pages, dict):
            raise SystemExit(f"{module_name}.py must define PAGES as a dict")
        missing_keys = [key for key in KEYS if key not in pages]
        if missing_keys:
            raise SystemExit(f"{module_name}.PAGES is missing keys: {', '.join(missing_keys)}")
        for key in KEYS:
            entry = pages[key]
            absent = [field for field in ("title", "desc", "kicker", "h1", "lead", "body") if field not in entry]
            if absent:
                raise SystemExit(f"{module_name}.PAGES[{key!r}] missing fields: {', '.join(absent)}")
        loaded[lang] = pages
    return loaded["en"], loaded["ur"]


def main() -> int:
    content = load_content()
    if content is None:
        return 1
    en_pages, ur_pages = content

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    written = []

    for key in KEYS:
        for lang, pages in (("en", en_pages), ("ur", ur_pages)):
            file_rel, doc = render_page(key, lang, pages[key], pages)
            target = OUT_DIR / file_rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(doc, encoding="utf-8", newline="\n")
            written.append(file_rel)

    extras = [
        ("sitemap.xml", render_sitemap()),
        ("robots.txt", render_robots()),
        ("404.html", render_404()),
    ]
    for file_rel, text in extras:
        target = OUT_DIR / file_rel
        target.write_text(text, encoding="utf-8", newline="\n")
        written.append(file_rel)

    print(f"Wrote {len(written)} files to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
