# W28 — Website simplification report (SEO, accessibility, links)

Deployment: commit `d75cee1` (website simplification), GitHub Pages workflow run `52975093930` — success. Live site checked 2026-12-31: `https://0xgf-18.github.io/FraudWeave/` serves the new hero ("Stop. Think. Verify.", 200), `/ur/` serves the Urdu homepage (200), `/privacy.html`, screenshots and `assets/og.png` return 200.

## 1. Navigation (before → after)

| Before (W26) | After (W28) |
|---|---|
| How it works, Features, Research, About, FAQ, Download | **Home**, **About** (`/#about`), **Download** CTA (`/#download`) + language pill (English / اردو) |

- Subpages are no longer in the main navigation. They remain published and are linked from the homepage sections and the compact footer (Research, FAQ, How it works, Android app, Privacy, Security, Release history, GitHub source, Issues).
- Mobile: `.nav-toggle` button with `aria-controls="site-nav"` / `aria-expanded`; `.site-nav[data-open="true"]` opens the panel; links close it. Inline script only, no framework.
- About the Developer moved to a dedicated homepage section (`#about`) in English and Urdu.

## 2. Homepage structure

Sections in order: Hero (logo, brand, tagline, H1 "Stop. Think. Verify.", supporting text, Download APK + Explore Features, real message-check screenshot, Fahad (0xGF18) credit) → Features (6 cards with inline SVG icons: Message Scam Detection, Phishing Link Analysis, Screenshot Caption Checking, Explainable Risk Results, Local Check History, Complaint Evidence Export) → How it works (3 steps) → Download (v0.2.2, signed APK, size 1.51 MiB / 1,582,532 bytes, SHA-256, Android 8.0+ API 26, source, release history, 3 install steps) → About the Developer (Fahad / 0xGF18, exact intro copy, profile/repo links) → Privacy & Trust (3 points) → minimal footer.

Backend-only capabilities (OCR, image forensics, website intelligence, Evidence Vault, correlation, dashboard) are explicitly marked as not part of the public APK.

## 3. SEO preservation

- **Indexed URLs unchanged**: 23 HTML files (11 English + 11 Urdu pages + 404), sitemap.xml still lists 22 URLs with reciprocal `hreflang` en / ur / x-default; robots.txt still references the sitemap.
- **Canonicals, structured data, Open Graph/Twitter**: present on every page; JSON-LD parsed successfully; `assets/og.png` (1200×630, 40 KB) present.
- **No pages deleted**; feature, research, FAQ, how-it-works, android-app, privacy and security pages remain indexable and linked from footer/content.
- **Content consistency**: home evaluation section no longer promotes W3–4/W15 numbers; it states limits and links to Research. The six research reports remain on `/research/` with backend research separated from the Android release evaluation.
- **Duplicate content**: 0 flagged pairs; titles and meta descriptions unique (1 meta description length warning).
- **Live verification**: new homepage served from GitHub Pages; release download link resolves to the published v0.2.2 APK with matching SHA-256.

## 4. Accessibility & responsive checks

- Source-level: `lang="en"` / `lang="ur" dir="rtl"`, skip link, single H1 per page, alt text on all content images, width/height on screenshots, lazy loading below the fold, visible `:focus-visible` outlines, `prefers-reduced-motion` handling, responsive grids and mobile nav toggle.
- Automated audit (see `docs/reports/site-audit.md`, `docs/w26/audit.json`): **0 errors, 0 broken internal links, 0 broken anchors, 0 placeholders, 0 nav issues**. Non-blocking warnings: heading-order skips (footer column headings) on 19 pages, 3 unused screenshot assets, 1 meta description length, 1 screenshot loading hint. These are documented, not hidden.
- Responsive screenshots: `docs/w28/screenshots/desktop-home.png` (1440px), `docs/w28/screenshots/mobile-home.png` (390px), `docs/w28/screenshots/desktop-urdu-home.png` (1440px, RTL).

## 5. Broken-link audit

See `scripts/audit_website.py` output: 412 internal links checked, 0 broken targets, 0 broken fragments, 0 unresolved `@/` or `{{PLACEHOLDER}}` tokens. External links (12 unique, GitHub/release URLs) are listed in the audit JSON; optional `--check-external` verifies live status.
