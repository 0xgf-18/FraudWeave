# Screenshot optimization report

Nine real emulator captures (720×1604 PNG) from the signed v0.2.2 build were resized to 540×1203 and encoded as WebP quality 84, method 6 (Pillow), then stored in `website/assets/screenshots/`.

| File | Bytes | Dimensions |
|---|---:|---|
| message-check.webp | 44,130 | 540×1203 |
| link-check.webp | 42,544 | 540×1203 |
| screenshot-check.webp | 44,618 | 540×1203 |
| history.webp | 45,770 | 540×1203 |
| urdu-interface.webp | 40,466 | 540×1203 |
| about-developer.webp | 60,532 | 540×1203 |
| about-fraudweave.webp | 67,952 | 540×1203 |
| about-updates.webp | 52,284 | 540×1203 |
| install-walkthrough.webp | 31,538 | 540×1203 |

Total screenshot payload: 429,834 bytes (largest 67,952 bytes; average ~47.8 KB). Source PNGs were ~390–440 KB each, so the web set is roughly an order of magnitude lighter. Social card `assets/og.png` is 1200×630, 40,357 bytes.

All content screenshots use descriptive alt text, explicit `width="540" height="1203"` (no layout shift), and `loading="lazy"` below the fold; the homepage hero image loads eagerly. Audit info: header/footer logo `<img>` omit `loading` (inline SVG-sized, above the fold). One unused asset warning remains (a screenshot not referenced by current pages).
