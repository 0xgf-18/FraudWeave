"""Phase 1 URL canonicalization, obfuscation, homograph/brand and redirect rules."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from app.domain.decisions import Finding, ReasonCode
from app.services.url_normalizer import normalize_url_for_matching

RULESET_VERSION = "url-intel-0.2.0"
_SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "cutt.ly",
    "rb.gy",
    "is.gd",
    "ow.ly",
    "buff.ly",
    "shorturl.at",
    "s.id",
    "tiny.cc",
}
_BRANDS = {
    "hbl": {"hbl.com"},
    "easypaisa": {"easypaisa.com.pk", "easypaisa.com"},
    "jazzcash": {"jazzcash.com.pk"},
    "meezan": {"meezanbank.com"},
    "ubl": {"ubldigital.com", "ubl.com.pk"},
    "faysal": {"faysalbank.com"},
    "sadapay": {"sadapay.pk"},
    "nayapay": {"nayapay.com"},
    "nadra": {"nadra.gov.pk"},
    "fbr": {"fbr.gov.pk"},
    "sbp": {"sbp.org.pk"},
}
_KEYWORDS = (
    "login",
    "verify",
    "secure",
    "account",
    "update",
    "wallet",
    "payment",
    "kyc",
    "blocked",
    "prize",
    "bonus",
)
_PCT_RE = re.compile(r"%[0-9a-fA-F]{2}")


@dataclass(frozen=True)
class UrlIntel:
    original: str
    canonical: str
    decoded_once: str
    host: str
    hits: tuple[tuple[ReasonCode, int, float, str, str], ...]
    findings: tuple[Finding, ...]
    signals: tuple[str, ...]


def _decode_bounded(value: str, rounds: int = 2) -> str:
    out = value
    for _ in range(rounds):
        if not _PCT_RE.search(out):
            break
        nxt = unquote(out)
        if nxt == out:
            break
        out = nxt
    return out


def _registrable(host: str) -> str:
    labels = host.split(".")
    if len(labels) >= 3 and labels[-2] in {"com", "gov", "org", "net"} and len(labels[-1]) == 2:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def _script(ch: str) -> str | None:
    if not ch.isalpha():
        return None
    name = unicodedata.name(ch, "")
    for script in ("CYRILLIC", "GREEK", "ARABIC", "DEVANAGARI", "HEBREW"):
        if script in name:
            return script
    if "LATIN" in name:
        return "LATIN"
    return None


def analyze_url(raw: str, *, visible_text: str = "") -> UrlIntel:
    original = raw.strip()
    canonical = normalize_url_for_matching(original)
    decoded = _decode_bounded(canonical)
    hits: list[tuple[ReasonCode, int, float, str, str]] = []
    signals: list[str] = []
    findings: list[Finding] = []

    def add(code: ReasonCode, weight: int, conf: float, why: str, ref: str) -> None:
        hits.append((code, weight, conf, why, ref))
        findings.append(
            Finding(
                code=code,
                layer="url_intel",
                severity="suspicious",
                confidence=conf,
                evidence_ref=ref,
                explanation=why,
                provenance="derived:url",
                rule_version=RULESET_VERSION,
            )
        )
        signals.append(code.value)

    try:
        parts = urlsplit(decoded)
        host = (parts.hostname or "").strip(".").lower()
        port = parts.port
    except ValueError:
        host, _netloc, port = "", "", None
    if (
        _PCT_RE.search(canonical)
        and decoded != canonical
        and any(token in canonical.lower() for token in ("%2e", "%2f", "%40", "%5c"))
    ):
        add(
            ReasonCode.DECEPTIVE_URL_STRUCTURE,
            20,
            0.72,
            "Percent-encoded delimiters/host separators decoded for inspection.",
            "url:encoded_delimiters",
        )
    dq = unquote(parts.query or "") if host else ""
    if re.search(r"%25(?:2f|3a|3f|3d)", canonical, re.I):
        add(
            ReasonCode.DECEPTIVE_URL_STRUCTURE,
            20,
            0.72,
            "Double-encoded URL delimiters detected.",
            "url:double_encoded",
        )
    if len(canonical) > 200 or re.search(r"https?://", dq, re.I):
        add(
            ReasonCode.DECEPTIVE_URL_STRUCTURE,
            15,
            0.64,
            "Nested URL or unusually long URL structure.",
            "url:nested_or_long",
        )
    if host and port not in (None, 80, 443):
        add(ReasonCode.DECEPTIVE_URL_STRUCTURE, 15, 0.65, f"Non-standard port {port}.", "url:port")
    scripts = {s for ch in host for s in [_script(ch)] if s}
    if len(scripts) > 1 or (host.startswith("xn--") or ".xn--" in host):
        add(
            ReasonCode.HOMOGLYPH_MULTISCRIPT,
            25,
            0.75,
            "Mixed-script or punycode host may imitate another brand.",
            "url:host:homoglyph",
        )
    _registrable(host)
    path_lower = (parts.path or "").lower() if host else ""
    for brand, official in _BRANDS.items():
        if brand in host and not any(host == d or host.endswith("." + d) for d in official):
            add(
                ReasonCode.BRAND_IMPERSONATION_DOMAIN,
                25,
                0.74,
                f"Host uses '{brand}' but is not an official domain.",
                f"url:host:brand:{brand}",
            )
        elif (
            brand in path_lower
            and any(word in path_lower for word in _KEYWORDS)
            and host not in official
        ):
            add(
                ReasonCode.BRAND_IMPERSONATION_DOMAIN,
                15,
                0.60,
                f"Path mentions '{brand}' and credential/payment terms on an unofficial host.",
                f"url:path:brand:{brand}",
            )
    if visible_text:
        for label, href in re.findall(r"\[([^\]]{2,80})\]\((https?://[^\s)]+)\)", visible_text):
            shown = re.sub(r"^https?://", "", label).split("/")[0].lower()
            try:
                actual = (urlsplit(href).hostname or "").lower()
            except ValueError:
                continue
            if "." in shown and shown != actual:
                add(
                    ReasonCode.DECEPTIVE_URL_STRUCTURE,
                    20,
                    0.78,
                    f"Visible host '{shown}' differs from link target '{actual}'.",
                    "url:visible_vs_href",
                )
                break
    return UrlIntel(
        original,
        canonical,
        decoded,
        host,
        tuple(hits),
        tuple(findings),
        tuple(dict.fromkeys(signals)),
    )


def assess_redirect_chain(
    chain: list[dict],
) -> tuple[int, list[tuple[ReasonCode, int, float, str, str]], list[Finding]]:
    hosts = [str(hop.get("host") or "").lower() for hop in chain if hop.get("host")]
    hits: list[tuple[ReasonCode, int, float, str, str]] = []
    findings: list[Finding] = []

    def add(code: ReasonCode, weight: int, conf: float, why: str, ref: str) -> None:
        hits.append((code, weight, conf, why, ref))
        findings.append(
            Finding(
                code=code,
                layer="url_redirect",
                severity="suspicious",
                confidence=conf,
                evidence_ref=ref,
                explanation=why,
                provenance="derived:worker",
                rule_version=RULESET_VERSION,
            )
        )

    regs = [_registrable(h) for h in hosts]
    cross = sum(1 for a, b in zip(regs, regs[1:], strict=False) if a != b)
    if cross:
        add(
            ReasonCode.REDIRECT_CROSS_DOMAIN,
            15,
            0.65,
            f"{cross} redirect hop(s) cross registrable domain boundaries: {' > '.join(hosts)}.",
            "redirect:cross_domain",
        )
    if len(hosts) > 3:
        add(
            ReasonCode.REDIRECT_CHAIN_EXCESSIVE,
            15,
            0.65,
            f"Redirect chain has {len(hosts)} hops.",
            "redirect:hop_count",
        )
    if len(set(hosts)) != len(hosts):
        add(
            ReasonCode.DECEPTIVE_URL_STRUCTURE,
            15,
            0.70,
            "Redirect chain revisits a host (loop-like structure).",
            "redirect:loop",
        )
    urls = [str(h.get("url") or "") for h in chain if h.get("url")]
    if any(
        re.search(
            r"%25(?:2f|3a)|[?&](?:url|redirect|next|to|r|dest|target)=[^&]*(?:%3a|%2f|https?)",
            u,
            re.I,
        )
        for u in urls
    ):
        add(
            ReasonCode.DECEPTIVE_URL_STRUCTURE,
            15,
            0.68,
            "Redirect hop carries encoded or nested destination parameters.",
            "redirect:obfuscated_hop",
        )
    schemes = [
        str(h.get("scheme") or urlsplit(str(h.get("url") or "")).scheme).lower() for h in chain
    ]
    if "https" in schemes and "http" in schemes[schemes.index("https") + 1 :]:
        add(
            ReasonCode.DECEPTIVE_URL_STRUCTURE,
            15,
            0.66,
            "Redirect chain downgrades from HTTPS to HTTP.",
            "redirect:scheme_downgrade",
        )
    return sum(h[1] for h in hits), hits, findings
