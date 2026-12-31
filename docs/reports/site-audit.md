# FraudWeave Website Audit

Generated: 2026-12-31T15:17:45Z by `scripts/audit_website.py`.
Scope: `website/` (23 HTML pages), static audit; external links listed only (not requested).

## Summary

| Metric | Value |
|---|---|
| HTML pages found | 23 (expected 23) |
| Errors | 0 |
| Warnings | 24 |
| Info | 23 |
| Total issues | 47 |
| Internal links checked | 412 |
| Broken internal link targets | 0 |
| Broken #anchors | 0 |
| Unresolved `@/` or template placeholders | 0 |
| Nav issues | 0 |
| Homepage failed checks | 0  |
| Duplicate title groups / description groups | 0 / 0 |
| Duplicate content pairs > 0.65 | 0 |
| Sitemap URLs | 22 (missing 0, extra 0, nonexistent 0) |
| robots.txt sitemap reference | ok |
| External links found | 12 |
| Screenshot checks passed | 9/9 |
| HTML total bytes | 253,975 |
| CSS total bytes | 24,141 |
| Image assets total bytes | 760,834 |
| APK new bytes | 1,608,561 |

## Homepage and navigation

| Homepage check | Result | Detail |
|---|---|---|
| h1 | PASS | H1 must be 'Stop. Think. Verify.' (found: Stop. Think. Verify.) |
| tagline | PASS | tagline 'Connect the Signals. Stop the Scam.' present in homepage text |
| hero_lead | PASS | hero lead copy present |
| feature_cards | PASS | 6 feature cards expected; found 6 cards, titles=6, missing=[] |
| three_steps | PASS | #how-it-works with 3 steps expected; found 3 list items |
| download_sha256 | PASS | #download with version 0.2.4, size 1,608,561 and SHA-256 (sha=present) |
| about_developer | PASS | #about contains Fahad and 0xGF18 |
| privacy_points | PASS | #privacy with 3 points expected; found 3 items: ['privacy-first processing', 'offline-first android functionality', 'transparent detection limitations'] |
| footer_minimal | PASS | footer present=True, link columns=2, links=12, copyright=True, credit=True, disclaimer=True |

Main nav is checked on every page except 404: only Home, About and Download links plus the language pill are allowed. All 22 non-404 pages were checked against the expected labels and targets.

## SEO

| Page | Title len | Desc len | Canonical | OG | Twitter | JSON-LD parse | JSON-LD types | H1s |
|---|---|---|---|---|---|---|---|---|
| 404.html | 27 | 108 | no | missing | missing | n/a | - | 1 |
| about/index.html | 33 | 143 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| android-app/index.html | 31 | 145 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| faq/index.html | 39 | 152 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| how-it-works/index.html | 20 | 149 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| index.html | 48 | 150 | yes | ok | ok | ok | Offer, Person, SoftwareApplication, WebSite | 1 |
| message-checker/index.html | 28 | 143 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| phishing-link-checker/index.html | 25 | 148 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| privacy.html | 27 | 144 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| research/index.html | 34 | 153 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| screenshot-checker/index.html | 37 | 147 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| security.html | 21 | 150 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/about/index.html | 46 | 97 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/android-app/index.html | 34 | 137 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/faq/index.html | 23 | 144 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/how-it-works/index.html | 32 | 133 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/index.html | 37 | 142 | yes | ok | ok | ok | Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/message-checker/index.html | 26 | 140 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/phishing-link-checker/index.html | 24 | 149 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/privacy.html | 29 | 149 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/research/index.html | 28 | 152 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/screenshot-checker/index.html | 31 | 146 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |
| ur/security.html | 32 | 164 | yes | ok | ok | ok | BreadcrumbList, ListItem, Offer, Person, SoftwareApplication, WebSite | 1 |

- Title length target 15-65, meta description target 50-160. Out-of-range values are warnings, not failures of the site build.
- 404.html is intentionally minimal (`noindex`, English-only, no canonical/hreflang/OG/JSON-LD/nav) and is excluded from SEO parity checks.

### Sitemap and robots

- `website/sitemap.xml`: 22 URLs, all mapping to local files: yes.
- Missing from sitemap: none.
- Extra in sitemap: none.
- Sitemap alternate mismatches: 0.
- `robots.txt` sitemap reference: `https://0xgf-18.github.io/FraudWeave/sitemap.xml` -> ok.

### Language parity

- EN/UR pairs: 11, mismatches: 0.
- Every non-404 page checked for reciprocal `en`, `ur`, `x-default` hreflang; `x-default` must equal the English URL.

## Internal links, duplicate content, external links

- Internal links checked: 412; broken targets: 0; broken anchors: 0; placeholder leftovers: 0.
- Duplicate content: 0 pair(s) above threshold 0.65 (5-word shingles over visible `<main>` text, same language).
  - Highest pair: `ur/android-app/index.html` vs `ur/security.html`: jaccard 0.1039, containment 0.2204.
- External links listed: 12.

| External URL | Sources | Status | Classification |
|---|---|---|---|
| https://github.com/0xgf-18 | about/index.html, index.html, ur/about/index.html, ur/index.html | - | not_checked |
| https://github.com/0xgf-18/AGent | about/index.html, ur/about/index.html | - | not_checked |
| https://github.com/0xgf-18/FraudWeave | about/index.html, android-app/index.html, faq/index.html, how-it-works/index.html... | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/blob/main/docs/privacy-policy.md | ur/privacy.html | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/blob/main/docs/threat-model.md | security.html, ur/security.html | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/issues | about/index.html, android-app/index.html, faq/index.html, how-it-works/index.html... | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/releases | about/index.html, android-app/index.html, faq/index.html, how-it-works/index.html... | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/releases/latest | android-app/index.html, ur/android-app/index.html | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/releases/latest/download/FraudWeave-0.2.4.apk | index.html, ur/index.html | - | not_checked |
| https://github.com/0xgf-18/FraudWeave/tree/main/docs | research/index.html, ur/research/index.html | - | not_checked |
| https://github.com/0xgf-18/preston-past-papers | about/index.html, ur/about/index.html | - | not_checked |
| https://github.com/0xgf-18/unpacker-by-fahad | about/index.html, ur/about/index.html | - | not_checked |

## Performance observations

- Pages: 23. HTML total: 253,975 bytes; min 1,598, median 11,125, max 18,093.
- CSS: 24,141 bytes across 1 file(s) (assets/style.css 24,141 B).
- Images/assets inventory: 14 files, 760,834 bytes.
- External resource requests in pages: 0; external CSS URLs: 0; external fonts or JS frameworks: none found.
- Inline `<script>` blocks: 44 total (22 non-JSON-LD); JSON-LD blocks are data, not executable JS.

Heaviest pages by HTML bytes:

| Page | Bytes |
|---|---|
| ur/index.html | 18,093 |
| index.html | 14,840 |
| research/index.html | 14,249 |
| ur/research/index.html | 14,194 |
| ur/android-app/index.html | 13,528 |
| ur/privacy.html | 11,827 |

## Images

| Asset | Bytes | Dimensions | Used | Flags |
|---|---|---|---|---|
| assets/developer-avatar.webp | 3,902 | 240x240 | yes | - |
| assets/logo.svg | 682 | 108x108 | yes | - |
| assets/og.png | 40,357 | 1200x630 | yes | - |
| assets/screenshots/about-developer.webp | 60,532 | 540x1203 | yes | - |
| assets/screenshots/about-fraudweave.webp | 67,952 | 540x1203 | yes | - |
| assets/screenshots/about-updates.webp | 52,284 | 540x1203 | yes | - |
| assets/screenshots/check.png | 171,483 | 720x1604 | NO | unused |
| assets/screenshots/history.png | 114,576 | 720x1604 | NO | unused |
| assets/screenshots/history.webp | 45,770 | 540x1203 | NO | unused |
| assets/screenshots/install-walkthrough.webp | 31,538 | 540x1203 | yes | - |
| assets/screenshots/link-check.webp | 42,544 | 540x1203 | yes | - |
| assets/screenshots/message-check.webp | 44,130 | 540x1203 | yes | - |
| assets/screenshots/screenshot-check.webp | 44,618 | 540x1203 | yes | - |
| assets/screenshots/urdu-interface.webp | 40,466 | 540x1203 | yes | - |

## Accessibility signals

- Pages with `<img>` missing `alt`: 0.
- Pages with `<img>` missing width/height: 0.
- Image instances missing `loading`: 47 (logos only; loading is not required for above-the-fold logos).
- Pages with H1 count != 1: none.
- Pages with heading-order notes: ['about/index.html', 'android-app/index.html', 'faq/index.html', 'how-it-works/index.html', 'message-checker/index.html', 'phishing-link-checker/index.html', 'privacy.html', 'research/index.html', 'screenshot-checker/index.html', 'security.html', 'ur/about/index.html', 'ur/faq/index.html', 'ur/how-it-works/index.html', 'ur/message-checker/index.html', 'ur/phishing-link-checker/index.html', 'ur/privacy.html', 'ur/research/index.html', 'ur/screenshot-checker/index.html', 'ur/security.html'].

## APK size comparison

- Release APK `FraudWeave-0.2.4.apk`: 1,608,561 bytes; SHA-256 `23efc31b40c3b2274c571bd6b355e5ead45e57a3908d2197ec2e38b81ac395ef`.
- Previous in-repo build scamstop-0.2.0-release-unsigned.apk: 1,492,972 bytes; new vs old build: +115,589 bytes (+7.74%).
- Public v0.2.1 constant: 1,569,192 bytes; v0.2.3 new: 1,608,561 bytes; delta: +39,369 bytes (+2.51%).

## Issues

### Error (0)

- none

### Warning (24)

- [heading_order] `about/index.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `android-app/index.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `faq/index.html` Heading order: heading level skips h1->h3 at 'Is FraudWeave available now?'; heading level skips h2->h4 at 'Explore'
- [heading_order] `how-it-works/index.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `message-checker/index.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `phishing-link-checker/index.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `privacy.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `research/index.html` Heading order: heading level skips h1->h3 at '1 · Public Android release regression'; heading level skips h2->h4 at 'Explore'
- [heading_order] `screenshot-checker/index.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `security.html` Heading order: heading level skips h2->h4 at 'Explore'
- [heading_order] `ur/about/index.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [heading_order] `ur/faq/index.html` Heading order: heading level skips h1->h3 at 'کیا FraudWeave دستیاب ہے اور کہاں سے ملے گی؟'
- [heading_order] `ur/how-it-works/index.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [heading_order] `ur/message-checker/index.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [heading_order] `ur/phishing-link-checker/index.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [heading_order] `ur/privacy.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [heading_order] `ur/research/index.html` Heading order: heading level skips h1->h3 at '1. Android ریلیز: W3–4 اور W15'
- [heading_order] `ur/screenshot-checker/index.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [description_length] `ur/security.html` Meta description length 164 outside 50-160
- [heading_order] `ur/security.html` Heading order: heading level skips h2->h4 at 'دریافت کریں'
- [unused_image] Image is referenced nowhere in site HTML/CSS: assets/screenshots/check.png (171,483 bytes)
- [unused_image] Image is referenced nowhere in site HTML/CSS: assets/screenshots/history.png (114,576 bytes)
- [unused_image] Image is referenced nowhere in site HTML/CSS: assets/screenshots/history.webp (45,770 bytes)
- [screenshots] Screenshot history.webp is not referenced in site HTML

### Info (23)

- [image_loading] `404.html` 1 image(s) omit loading attribute (/FraudWeave/assets/logo.svg)
- [image_loading] `about/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `android-app/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `faq/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `how-it-works/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `index.html` 3 image(s) omit loading attribute (./assets/logo.svg, ./assets/logo.svg, ./assets/logo.svg)
- [image_loading] `message-checker/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `phishing-link-checker/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `privacy.html` 2 image(s) omit loading attribute (./assets/logo.svg, ./assets/logo.svg)
- [image_loading] `research/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `screenshot-checker/index.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `security.html` 2 image(s) omit loading attribute (./assets/logo.svg, ./assets/logo.svg)
- [image_loading] `ur/about/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/android-app/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/faq/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/how-it-works/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/index.html` 3 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `ur/message-checker/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/phishing-link-checker/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/privacy.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)
- [image_loading] `ur/research/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/screenshot-checker/index.html` 2 image(s) omit loading attribute (../../assets/logo.svg, ../../assets/logo.svg)
- [image_loading] `ur/security.html` 2 image(s) omit loading attribute (../assets/logo.svg, ../assets/logo.svg)

## Notes

- Static audit only: no browser rendering, Lighthouse score, or real-device layout test was run.
- External link GET checks are optional (`--check-external`); 403/429 responses are reported as blocked but reachable.
- Page weights measure HTML bytes only; CSS and image totals are listed separately.
