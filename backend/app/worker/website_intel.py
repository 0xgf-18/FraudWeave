"""Bounded pure-stdlib website intelligence for isolated link worker (Phase 2).
HTML is untrusted data; no JavaScript executes; no extra network fetch.
"""
from __future__ import annotations
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

RULESET_VERSION = "website-intel-1.0.0"
MAX_HTML = 256 * 1024
MAX_TAGS = 6000
MAX_FORMS = 40
MAX_INPUTS = 120
MAX_TEXT = 12000
MAX_SCRIPT_SCAN = 120000
BRANDS: dict[str, dict[str, object]] = {
    "hbl": {"names": ["hbl", "habib bank"], "domains": {"hbl.com"}},
    "meezan": {"names": ["meezan", "meezan bank"], "domains": {"meezanbank.com"}},
    "ubl": {"names": ["ubl", "united bank"], "domains": {"ubl.com.pk", "ubldigital.com"}},
    "easypaisa": {"names": ["easypaisa", "easy paisa"], "domains": {"easypaisa.com.pk", "easypaisa.com"}},
    "jazzcash": {"names": ["jazzcash", "jazz cash"], "domains": {"jazzcash.com.pk"}},
    "sadapay": {"names": ["sadapay", "sada pay"], "domains": {"sadapay.pk"}},
    "nayapay": {"names": ["nayapay", "naya pay"], "domains": {"nayapay.com"}},
    "faysal": {"names": ["faysal", "faysal bank"], "domains": {"faysalbank.com"}},
    "bank_alfalah": {"names": ["bank alfalah", "alfalah"], "domains": {"bankalfalah.com"}},
    "mcb": {"names": ["mcb", "mcb bank"], "domains": {"mcb.com.pk"}},
    "paypal": {"names": ["paypal"], "domains": {"paypal.com"}},
    "binance": {"names": ["binance"], "domains": {"binance.com"}},
    "google": {"names": ["google", "gmail"], "domains": {"google.com", "google.pk", "gmail.com"}},
    "microsoft": {"names": ["microsoft", "outlook", "office 365"], "domains": {"microsoft.com", "live.com", "office.com", "outlook.com"}},
    "apple": {"names": ["apple", "icloud"], "domains": {"apple.com", "icloud.com"}},
    "amazon": {"names": ["amazon", "amazon pay"], "domains": {"amazon.com", "amazon.in", "amazon.ae"}},
    "meta": {"names": ["facebook", "instagram", "whatsapp"], "domains": {"facebook.com", "instagram.com", "whatsapp.com"}},
    "netflix": {"names": ["netflix"], "domains": {"netflix.com"}},
    "coinbase": {"names": ["coinbase"], "domains": {"coinbase.com"}},
    "metamask": {"names": ["metamask"], "domains": {"metamask.io"}},
    "trezor": {"names": ["trezor"], "domains": {"trezor.io"}},
    "phantom": {"names": ["phantom wallet", "phantom"], "domains": {"phantom.app"}},
    "robinhood": {"names": ["robinhood"], "domains": {"robinhood.com"}},
    "roblox": {"names": ["roblox", "robux"], "domains": {"roblox.com"}},
    "steam": {"names": ["steam"], "domains": {"steampowered.com"}},
    "linkedin": {"names": ["linkedin"], "domains": {"linkedin.com"}},
    "dropbox": {"names": ["dropbox"], "domains": {"dropbox.com"}},
    "adobe": {"names": ["adobe"], "domains": {"adobe.com"}},
    "dhl": {"names": ["dhl"], "domains": {"dhl.com"}},
    "fedex": {"names": ["fedex"], "domains": {"fedex.com"}},
    "ups": {"names": ["ups"], "domains": {"ups.com"}},
    "booking": {"names": ["booking.com", "booking"], "domains": {"booking.com"}},
    "daraz": {"names": ["daraz"], "domains": {"daraz.pk"}},
    "careem": {"names": ["careem"], "domains": {"careem.com"}},
    "foodpanda": {"names": ["foodpanda"], "domains": {"foodpanda.pk"}},
    "bykea": {"names": ["bykea"], "domains": {"bykea.com"}},
    "ptcl": {"names": ["ptcl"], "domains": {"ptcl.com.pk"}},
    "jazz": {"names": ["jazz", "jazz world"], "domains": {"jazz.com.pk"}},
    "telenor": {"names": ["telenor"], "domains": {"telenor.com.pk"}},
    "zong": {"names": ["zong"], "domains": {"zong.com.pk"}},
    "ufone": {"names": ["ufone"], "domains": {"ufone.com.pk"}},
    "blockfi": {"names": ["blockfi"], "domains": {"blockfi.com"}},
    "wetransfer": {"names": ["wetransfer", "we transfer"], "domains": {"wetransfer.com"}},
    "kleinanzeigen": {"names": ["kleinanzeigen"], "domains": {"kleinanzeigen.de"}},
    "ledger": {"names": ["ledger"], "domains": {"ledger.com"}},
    "nadra": {"names": ["nadra"], "domains": {"nadra.gov.pk"}},
    "fbr": {"names": ["fbr", "federal board of revenue"], "domains": {"fbr.gov.pk"}},
    "sbp": {"names": ["state bank of pakistan", "sbp"], "domains": {"sbp.org.pk"}},
}
MULTI_SUFFIXES = {"com.pk", "gov.pk", "org.pk", "net.pk", "edu.pk", "co.uk", "org.uk", "com.au", "co.jp", "com.br", "co.in"}
COMMON_RESOURCE_DOMAINS = {
    "googleapis.com", "gstatic.com", "cloudflare.com", "cloudflareinsights.com", "jsdelivr.net",
    "unpkg.com", "bootstrapcdn.com", "jquery.com", "fontawesome.com", "google.com", "googletagmanager.com",
    "facebook.net", "facebook.com", "twitter.com", "instagram.com", "youtube.com", "vimeo.com",
}
def _fold(value: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", value) if not unicodedata.combining(ch)).casefold()


LURE_TEXT_RE = re.compile(r"(?:free robux|robux generator|monopoly go generator|free spins|wallet validation|validate (?:your )?wallet|sync (?:your )?wallet|claim (?:your )?airdrop|claim (?:your )?(?:prize|bonus|reward)|seed phrase|recovery phrase)", re.I)


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").rstrip(".").lower()
    except ValueError:
        return ""


def registrable_domain(host: str) -> str:
    host = (host or "").lower().rstrip(".")
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def host_matches_domains(host: str, domains: set[str]) -> bool:
    host = host.rstrip(".").lower()
    return any(host == d or host.endswith("." + d) for d in domains)


def brand_for_host(host: str) -> str | None:
    reg = registrable_domain(host)
    for brand, info in BRANDS.items():
        if host_matches_domains(host, set(info["domains"])) or reg in info["domains"]:
            return brand
    return None
class SiteParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: list[str] = []; self.text: list[str] = []; self.alts: list[str] = []
        self.meta: dict[str, str] = {}; self.base_href = ""; self.forms: list[dict] = []
        self.scripts: list[dict] = []; self.iframes: list[str] = []; self.resources: list[str] = []
        self.anchors: list[tuple[str, str]] = []; self.tag_count = 0; self._skip = 0
        self._in_title = False; self._form: dict | None = None; self._script: list[str] | None = None
        self._anchor: list | None = None; self._anchor_attr: str | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self.tag_count += 1
        if self.tag_count > MAX_TAGS:
            return
        a = {str(k).lower(): (v or "") for k, v in attrs[:40]}
        if tag in ("script", "style", "noscript", "template"):
            self._skip += 1
            if tag == "script":
                self._script = [a.get("src", "")[:500], ""]
        elif tag == "title":
            self._in_title = True
        elif tag == "base" and a.get("href"):
            self.base_href = a["href"][:500]
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()[:60]
            if key:
                self.meta[key] = a.get("content", "")[:500]
        elif tag == "form":
            self._form = {"action": a.get("action", "")[:500], "method": a.get("method", "get").lower()[:10],
                          "id": a.get("id", "")[:80], "inputs": []}
        elif tag in ("input", "select", "textarea") and self._form is not None and len(self._form["inputs"]) < MAX_INPUTS:
            self._form["inputs"].append({"tag": tag, "type": a.get("type", tag).lower()[:20],
                                         "name": (a.get("name") or a.get("id") or "")[:80],
                                         "placeholder": a.get("placeholder", "")[:120], "hidden": "hidden" in a or a.get("type", "").lower() == "hidden",
                                         "style": a.get("style", "")[:120]})
        elif tag == "a" and a.get("href"):
            self._anchor = [a["href"][:500], []]; self._anchor_attr = None
        elif tag == "iframe" and a.get("src"):
            self.iframes.append(a["src"][:500])
        elif tag in ("img", "source") and a.get("src"):
            self.resources.append(a["src"][:500])
            if a.get("alt"):
                self.alts.append(a["alt"][:200])
        elif tag == "link" and a.get("href") and "stylesheet" in a.get("rel", "").lower():
            self.resources.append(a["href"][:500])
        if len(self.text) < MAX_TEXT:
            for attr in ("placeholder", "aria-label"):
                if a.get(attr):
                    self.text.append(a[attr][:200])

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "template"):
            self._skip = max(0, self._skip - 1)
            if tag == "script" and self._script is not None:
                self.scripts.append({"src": self._script[0], "code": self._script[1][:MAX_SCRIPT_SCAN]})
                self._script = None
        elif tag == "title":
            self._in_title = False
        elif tag == "form" and self._form is not None:
            if len(self.forms) < MAX_FORMS:
                self.forms.append(self._form)
            self._form = None
        elif tag == "a" and self._anchor is not None:
            self.anchors.append((" ".join(self._anchor[1]).strip()[:240], self._anchor[0]))
            self._anchor = None

    def handle_data(self, data: str) -> None:
        if self._script is not None and len(self._script[1]) < MAX_SCRIPT_SCAN:
            self._script[1] += data[:MAX_SCRIPT_SCAN - len(self._script[1])]
        if self._in_title and len(self.title) < 20:
            self.title.append(data.strip()[:300])
        if self._anchor is not None and len(self._anchor[1]) < 40:
            self._anchor[1].append(data.strip()[:200])
        if self._skip or len(self.text) >= MAX_TEXT:
            return
        piece = data.strip()
        if piece:
            self.text.append(piece[:2000])
CRED_NAME_RE = re.compile(r"(pass(?:word|wd)?|pwd|pin|mpin|cvv|cvc|card(?:num|number)?|otp|one.?time|verification|2fa|code|seed|mnemonic|recovery.?phrase|private.?key)", re.I)
OTP_NAME_RE = re.compile(r"(otp|one.?time|verification.?code|2fa|auth.?code|sms.?code)", re.I)
CRED_TEXT_RE = re.compile(r"(?:enter|provide|confirm|submit|share|send|verify|update|enter your)[^.!?\n]{0,40}\b(?:password|passcode|pin|mpin|cvv|card number|otp|verification code|login code|seed phrase|recovery phrase|mnemonic|private key)\b", re.I)
OTP_TEXT_RE = re.compile(r"\b(?:otp|one[- ]time (?:code|password)|verification code|sms code|2fa code)\b", re.I)
SENSITIVE_TEXT_RE = re.compile(r"\b(?:pin|mpin|cvv|cvc|card number|otp|one[- ]time|verification code|sms code|2fa|seed phrase|recovery phrase|mnemonic|private key)\b", re.I)
JS_REDIRECT_RE = re.compile(r"(?:window\.)?location(?:\.href)?\s*=\s*['\"]https?://|location\.(?:replace|assign)\(\s*['\"]https?://", re.I)
JS_OBFUSCATE_RE = re.compile(r"(?:eval\s*\(|atob\s*\(|unescape\s*\(|fromCharCode\s*\(|document\.write\s*\()", re.I)
HIDDEN_CRED_STYLE_RE = re.compile(r"(display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0)", re.I)


def _field_kind(inp: dict) -> str:
    blob = f"{inp.get('type', '')} {inp.get('name', '')} {inp.get('placeholder', '')}"
    if inp.get("type") == "password":
        return "credential"
    if OTP_NAME_RE.search(blob):
        return "otp"
    if CRED_NAME_RE.search(blob):
        return "credential"
    return "other"


def _finding(code: str, conf: float, ref: str, why: str, severity: str = "suspicious") -> dict:
    return {"code": code, "layer": "website_intel", "severity": severity, "confidence": round(conf, 2),
            "evidence_ref": ref, "explanation": why, "provenance": "derived:worker:website", "rule_version": RULESET_VERSION}
def _edit_distance_le_one(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = j = diff = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            diff += 1
            if diff > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
        else:
            i += 1; j += 1
    return diff + (len(b) - j) <= 1


def analyze_website(url: str, final_url: str, html_text: str, redirect_chain: list[dict] | None = None,
                    *, status_code: int = 200, content_type: str = "text/html") -> dict:
    html_text = (html_text or "")[:MAX_HTML]
    p = SiteParser()
    try:
        p.feed(html_text)
        p.close()
    except Exception:
        pass
    base_url = urljoin(final_url or url, p.base_href) if p.base_href else (final_url or url)
    page_host = host_of(final_url or url)
    page_reg = registrable_domain(page_host)
    title = " ".join(" ".join(p.title).split())[:300]
    visible = " ".join(" ".join(p.text).split())[:MAX_TEXT]
    meta_desc = p.meta.get("description", "") or p.meta.get("og:description", "")
    findings: list[dict] = []
    signals: list[str] = []
    forms_out: list[dict] = []
    all_cred_fields = 0; all_otp_fields = 0; hidden_cred_fields = 0; external_actions = 0
    insecure_actions = 0; credential_action_risk = False
    for idx, form in enumerate(p.forms):
        raw_action = form.get("action", "")
        action = urljoin(base_url, raw_action) if raw_action else (final_url or url)
        action_host = host_of(action)
        action_reg = registrable_domain(action_host)
        input_rows = []
        cred_n = otp_n = 0
        for inp in form["inputs"]:
            kind = _field_kind(inp)
            if kind == "credential":
                cred_n += 1
                if inp.get("hidden") or HIDDEN_CRED_STYLE_RE.search(inp.get("style", "")):
                    hidden_cred_fields += 1
            elif kind == "otp":
                otp_n += 1
            input_rows.append({"tag": inp["tag"], "type": inp["type"], "kind": kind,
                               "name": inp["name"], "hidden": bool(inp.get("hidden"))})
        external = bool(action_host and action_host != page_host)
        cross_reg = bool(action_reg and page_reg and action_reg != page_reg)
        insecure = action.lower().startswith("http://")
        if external:
            external_actions += 1
        if insecure:
            insecure_actions += 1
        if (cred_n or otp_n) and (external or insecure or cross_reg):
            credential_action_risk = True
        all_cred_fields += cred_n; all_otp_fields += otp_n
        forms_out.append({"index": idx, "action": action[:500], "action_host": action_host,
                          "action_registrable_domain": action_reg, "method": form.get("method", "get"),
                          "external_host": external, "cross_registrable_domain": cross_reg,
                          "insecure_http": insecure, "input_count": len(form["inputs"]),
                          "credential_fields": cred_n, "otp_fields": otp_n, "inputs": input_rows[:40]})
    site_name = p.meta.get("og:site_name", "") or p.meta.get("application-name", "")
    title_hay = _fold(" ".join([title, site_name]))
    context_hay = _fold(visible[:5000])
    host_path = _fold(page_host + "/" + (urlsplit(base_url).path or ""))
    action_re = r"(?:login|log in|sign in|signin|verify|verification|secure|account|wallet|official|start|bridge|support|update|unlock|recover|password|otp|payment|banking)"
    claimed: list[dict] = []
    for brand, info in BRANDS.items():
        official = host_matches_domains(page_host, set(info["domains"]))
        alias_hit = ""; claim_source = ""
        for alias in info["names"]:
            pat = r"(?<![a-z0-9])" + re.escape(alias.casefold()) + r"(?![a-z0-9])"
            if re.search(pat, title_hay) and re.search(action_re, title_hay):
                alias_hit = alias; claim_source = "title_meta"; break
            if not official and (all_cred_fields or all_otp_fields or external_actions) and re.search(action_re + r"[^.\n]{0,45}" + pat + r"|" + pat + r"[^.\n]{0,45}" + action_re, context_hay):
                alias_hit = alias; claim_source = "body_credential_context"; break
            compact_alias = alias.casefold().replace(" ", "")
            tokens = re.findall(r"[a-z0-9]+", host_path)
            host_flat = host_path.replace("-", "").replace("_", "")
            if not official and ((len(compact_alias) >= 4 and compact_alias in host_flat) or any(t == compact_alias for t in tokens) or any(len(t) >= 5 and _edit_distance_le_one(t, compact_alias) for t in tokens)):
                alias_hit = alias; claim_source = "host_or_path"; break
        if alias_hit:
            claimed.append({"brand": brand, "alias_seen": alias_hit, "claim_source": claim_source, "official_host": official,
                            "official_domains": sorted(info["domains"])})
    brand_mismatch = [c for c in claimed if not c["official_host"]]
    ext_scripts: set[str] = set(); ext_iframes: set[str] = set(); ext_resources: set[str] = set()
    for sc in p.scripts:
        if sc.get("src"):
            h = host_of(urljoin(base_url, sc["src"]))
            if h and h != page_host:
                ext_scripts.add(h)
    for src in p.iframes:
        h = host_of(urljoin(base_url, src))
        if h and h != page_host:
            ext_iframes.add(h)
    for src in p.resources:
        h = host_of(urljoin(base_url, src))
        if h and h != page_host:
            ext_resources.add(h)
    def _trusted_resource(host: str) -> bool:
        if any(host == d or host.endswith("." + d) for d in COMMON_RESOURCE_DOMAINS):
            return True
        return any(host_matches_domains(host, set(BRANDS[b]["domains"])) for b in [x["brand"] for x in claimed])
    suspicious_scripts = sorted(h for h in ext_scripts if not _trusted_resource(h))
    suspicious_iframes = sorted(h for h in ext_iframes if not _trusted_resource(h))
    suspicious_resources = sorted(h for h in ext_resources if not _trusted_resource(h))
    meta_refresh = p.meta.get("refresh", "")
    refresh_url = ""
    m = re.search(r"url\s*=\s*['\"]?([^'\"\s;]+)", meta_refresh, re.I)
    if m:
        refresh_url = urljoin(base_url, m.group(1))
    refresh_external = bool(refresh_url and host_of(refresh_url) and host_of(refresh_url) != page_host)
    inline_code = "\n".join(s.get("code", "") for s in p.scripts if not s.get("src"))
    js_targets = re.findall(r"location(?:\.href)?\s*=\s*['\"](https?://[^'\"]+)|location\.(?:replace|assign)\(\s*['\"](https?://[^'\"]+)", inline_code, re.I)
    js_redirect = any(host_of(a or b) not in ("", page_host) for a, b in js_targets[:20])
    js_obfuscated = bool(re.search(r"eval\s*\([^)]*(?:fromCharCode|unescape|atob)|fromCharCode\s*\((?:\s*\d+\s*,){20,}|atob\s*\(\s*['\"][A-Za-z0-9+/=]{80,}", inline_code, re.I))
    base_external = bool(p.base_href and host_of(urljoin(final_url or url, p.base_href)) not in ("", page_host))
    official_any = any(host_matches_domains(page_host, set(i["domains"])) for i in BRANDS.values())
    cred_text = bool(CRED_TEXT_RE.search(visible[:6000]))
    otp_text = bool(OTP_TEXT_RE.search(visible[:6000]))
    sensitive_text = bool(SENSITIVE_TEXT_RE.search(visible[:6000]))
    total_form_inputs = sum(len(f["inputs"]) for f in p.forms)
    cred_harvest = bool((all_cred_fields or all_otp_fields or total_form_inputs) and (
        credential_action_risk or hidden_cred_fields or brand_mismatch or
        (not official_any and ((cred_text and sensitive_text) or (all_otp_fields and otp_text)))))
    otp_harvest = bool(all_otp_fields and (
        credential_action_risk or hidden_cred_fields or brand_mismatch or (not official_any and otp_text)))
    if cred_harvest:
        signals.append("credential_harvesting")
        why = (f"Credential-collection form on {page_host or 'unknown host'}: credential fields={all_cred_fields}, "
               f"OTP fields={all_otp_fields}, risky action={credential_action_risk}, hidden fields={hidden_cred_fields}.")
        findings.append(_finding("website_credential_harvesting", 0.86 if credential_action_risk or brand_mismatch else 0.72,
                                 "website:credential_form", why, "high" if credential_action_risk or brand_mismatch else "suspicious"))
    if otp_harvest:
        signals.append("otp_harvesting")
        findings.append(_finding("website_otp_harvesting", 0.84 if credential_action_risk or brand_mismatch else 0.70,
                                 "website:otp_form", f"Page on {page_host or 'unknown host'} collects OTP/verification-code fields ({all_otp_fields}); action risk={credential_action_risk}, brand mismatch={bool(brand_mismatch)}."))
    risky_forms = [f for f in forms_out if f["cross_registrable_domain"] or (f["external_host"] and (f["credential_fields"] or f["otp_fields"]))]
    if risky_forms:
        f = risky_forms[0]
        signals.append("form_action_submission_host")
        sensitive_form = bool(f["credential_fields"] or f["otp_fields"])
        findings.append(_finding("website_form_action_mismatch", 0.86 if (f["cross_registrable_domain"] and sensitive_form) else (0.68 if f["cross_registrable_domain"] else 0.72),
                                 f"website:form:{f['index']}:action", f"Form on {page_host or 'unknown host'} submits to external host {f['action_host'] or 'unknown'} (registered domain {f['action_registrable_domain'] or 'unknown'}); cross-registrable-domain={f['cross_registrable_domain']}, insecure_http={f['insecure_http']}, credential_fields={f['credential_fields']}, otp_fields={f['otp_fields']}."))
    for c in brand_mismatch[:3]:
        signals.append("brand_identity_mismatch")
        findings.append(_finding("website_brand_identity_mismatch", 0.82, f"website:brand:{c['brand']}",
                                 f"Page content claims brand '{c['brand']}' (alias '{c['alias_seen']}'), but host {page_host or 'unknown'} registered domain {page_reg or 'unknown'} is not an official domain ({', '.join(c['official_domains'])})."))
    if suspicious_scripts or suspicious_iframes or (suspicious_resources and (all_cred_fields or all_otp_fields)):
        signals.append("suspicious_external_resource")
        refs = sorted(set(suspicious_scripts + suspicious_iframes + suspicious_resources))[:8]
        findings.append(_finding("website_suspicious_external_resource", 0.62 if suspicious_scripts or suspicious_iframes else 0.52,
                                 "website:external:" + ",".join(refs[:3]),
                                 f"Page loads resources from external untrusted domains: scripts={suspicious_scripts[:6]}, iframes={suspicious_iframes[:6]}, resources={suspicious_resources[:6]}."))
    behaviors: list[str] = []
    lure_hits = sorted({m.group(0) for m in LURE_TEXT_RE.finditer(_fold(visible[:8000]))})
    if lure_hits:
        behaviors.append("lure_language:" + lure_hits[0][:40])
    if meta_refresh:
        behaviors.append("meta_refresh_external" if refresh_external else "meta_refresh")
    if js_redirect:
        behaviors.append("inline_js_redirect")
    if js_obfuscated:
        behaviors.append("inline_js_obfuscated")
    if base_external:
        behaviors.append("external_base_href")
    if hidden_cred_fields:
        behaviors.append("hidden_credential_fields")
    if behaviors:
        signals.append("structure_behavior_anomaly")
        findings.append(_finding("website_structure_behavior_anomaly", 0.72 if js_redirect or js_obfuscated or hidden_cred_fields else 0.58,
                                 "website:behavior:" + behaviors[0], "Suspicious page behavior indicators: " + ", ".join(behaviors) + "."))
    chain = list(redirect_chain or [])[:16]
    chain_hosts = [host_of(str(h.get("url") or "")) or str(h.get("host") or "").lower() for h in chain]
    chain_regs = [registrable_domain(h) for h in chain_hosts if h]
    redirect_reg_change = len(set(chain_regs)) > 1
    redirect_http = any(str(h.get("scheme", "")).lower() == "http" or str(h.get("url", "")).lower().startswith("http://") for h in chain)
    redirect_puny = any(bool(h.get("is_punycode")) or "xn--" in str(h.get("host") or h.get("url") or "").lower() for h in chain)
    redirect_suspicious = bool(len(chain) >= 2 and redirect_reg_change and (redirect_http or redirect_puny or len(chain) > 3))
    if redirect_suspicious:
        signals.append("redirect_chain_risk")
        findings.append(_finding("website_redirect_risk", 0.74, "website:redirect_chain",
                                 f"Redirect chain spans registrable domains {chain_regs}; hops={len(chain)}, used_http={redirect_http}, punycode={redirect_puny}."))
    return {
        "version": RULESET_VERSION,
        "url": final_url or url, "page_host": page_host, "page_registrable_domain": page_reg,
        "title": title, "meta_description": meta_desc[:300], "visible_text_excerpt": visible[:1200],
        "dom": {"tag_count": p.tag_count, "form_count": len(p.forms), "link_count": len(p.anchors),
                "iframe_count": len(p.iframes), "script_count": len(p.scripts), "meta_refresh": bool(meta_refresh)},
        "forms": forms_out, "credential_fields": all_cred_fields, "otp_fields": all_otp_fields,
        "hidden_credential_fields": hidden_cred_fields, "external_form_actions": external_actions,
        "insecure_form_actions": insecure_actions,
        "brands": {"claimed": claimed, "mismatch": [c["brand"] for c in brand_mismatch]},
        "external_resources": {"script_domains": sorted(ext_scripts), "iframe_domains": sorted(ext_iframes),
                               "resource_domains": sorted(ext_resources), "suspicious_scripts": suspicious_scripts,
                               "suspicious_iframes": suspicious_iframes, "suspicious_resources": suspicious_resources},
        "behaviors": {"meta_refresh": meta_refresh, "refresh_external": refresh_external,
                      "js_redirect": js_redirect, "js_obfuscated": js_obfuscated, "base_external": base_external,
                      "indicators": behaviors},
        "redirects": {"hops": len(chain), "hosts": chain_hosts, "registrable_change": redirect_reg_change,
                      "used_http": redirect_http, "punycode": redirect_puny, "suspicious": redirect_suspicious},
        "signals": list(dict.fromkeys(signals)), "findings": findings,
    }
