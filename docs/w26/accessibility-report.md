# Accessibility and responsive-layout report

Automated static checks: `scripts/audit_website.py` (`docs/w26/audit.json`, `docs/reports/site-audit.md`), run after the W28 navigation simplification.

## Passed checks

- Every page declares `lang="en"` or `lang="ur"` with `dir="rtl"` on Urdu pages; 11 EN/UR pairs have reciprocal `hreflang` (en, ur, x-default).
- Skip link present; one `<h1>` per page; all content images have alt text; screenshots carry `width`/`height`; below-fold images use `loading="lazy"`.
- CSS provides `:focus-visible` outlines, responsive grids (breakpoints at 960/720 px), `prefers-reduced-motion` handling, logical properties for RTL, 1.9 line-height for Urdu.
- Mobile menu: `.nav-toggle` button with `aria-controls="site-nav"` and `aria-expanded`; closes on link click; keyboard/AT operable button.
- Contrast: deep navy/teal surfaces with cream text and emerald accents; light sections use dark ink. No colour-only status; verdict badges/labels carry text.
- Layout verified by headless browser at 1440 px and 390 px widths: `docs/w28/screenshots/desktop-home.png`, `mobile-home.png`, `desktop-urdu-home.png` (RTL).

## Findings (0 errors)

- Warnings: heading-order skips in footer column labels on 19 pages (`h4` after `h2`/`h3`), one meta description slightly outside length range, 3 unused image assets, 1 screenshot loading hint.
- Info: header/footer logo `<img>` has no `loading` attribute (above the fold).
- Automated audit found 0 broken links or anchors and 0 missing labels/alt text on content images.

## Not covered automatically

- Real screen-reader pass (TalkBack/VoiceOver) and physical-device contrast measurement were not run in this environment; treat this report as static + headless verification, not a WCAG conformance certification.
