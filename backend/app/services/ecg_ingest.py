"""Convert existing detection outputs and verified reports into ECG evidence."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ECGEvidence, ECGNode, ECGSubmission, EvidenceItem
from app.domain.checks import CheckKind, CheckRequest
from app.domain.decisions import DecisionRecord
from app.domain.ecg import ECG_RULESET_VERSION, EdgeType, NodeType
from app.services.ecg_graph import (
    add_edge,
    add_evidence,
    h,
    normalize_payment,
    normalize_phone,
    normalize_url,
    normalize_value,
    now_utc,
    upsert_node,
)

URL_RE = re.compile(r"https?://[^\s<>\"']{4,2048}", re.I)
PHONE_RE = re.compile(r"(?<!\d)\+?\d[\d\s\-]{8,16}\d(?!\d)")
PAY_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:0x[a-fA-F0-9]{40}|(?:bc1|tb1)[a-z0-9]{25,62}|[A-Z]{2}\d{2}[A-Z0-9]{10,30})(?![A-Za-z0-9])"
)


def _template_hash(text: str) -> str:
    norm = URL_RE.sub("{url}", text or "")
    norm = PHONE_RE.sub("{phone}", norm)
    norm = PAY_RE.sub("{payment}", norm)
    norm = re.sub(r"\d+", "{n}", norm.lower())
    norm = re.sub(r"\s+", " ", norm).strip()[:500]
    return h("template", norm)


def _domain_node(domain: str):
    return (NodeType.DOMAIN, domain, {"host": domain})


async def _indicator_nodes(
    db: AsyncSession,
    scope_key: str,
    source: ECGNode | None,
    ev: ECGEvidence,
    edge_type: str,
    node_type: NodeType,
    identity: str,
    label: str,
    *,
    metadata: dict | None = None,
    trust: str = "system_derived",
) -> ECGNode:
    target = await upsert_node(
        db,
        scope_key,
        node_type,
        identity,
        label=label,
        metadata=metadata,
        trust=trust,
        observed_at=ev.observed_at,
    )
    if source is not None:
        await add_edge(db, scope_key, source, target, edge_type, ev, attributes=metadata or {})
    return target


async def ingest_check_decision(
    db: AsyncSession,
    scope_key: str,
    decision: DecisionRecord,
    request: CheckRequest,
    site: dict | None = None,
) -> ECGEvidence:
    observed = decision.created_at or now_utc()
    payload = {
        "risk_band": decision.risk_band.value,
        "status": decision.status.value,
        "findings": [f.model_dump(mode="json") for f in decision.findings[:40]],
        "classifications": [c.model_dump(mode="json") for c in decision.threat_classifications],
        "ruleset_version": decision.ruleset_version,
        "policy_version": decision.policy_version,
    }
    ev = await add_evidence(
        db,
        scope_key,
        source_kind="check",
        source_id=decision.decision_id,
        detector="risk_core",
        rule_version=decision.ruleset_version,
        evidence_ref=f"decision:{decision.decision_id}",
        payload=payload,
        observed_at=observed,
        confidence=max((f.confidence for f in decision.findings), default=0.4),
    )
    primary = None
    template_node = None
    if request.kind is CheckKind.MESSAGE and request.text:
        tpl = _template_hash(request.text)
        primary = await upsert_node(
            db,
            scope_key,
            NodeType.MESSAGE,
            h("message", tpl, decision.artifact_hash or ""),
            label="message:" + tpl[:12],
            metadata={"template_hash": tpl, "channel": "message"},
        )
        template_node = await upsert_node(
            db,
            scope_key,
            NodeType.MESSAGE_TEMPLATE,
            tpl,
            label="template:" + tpl[:12],
            metadata={"template_hash": tpl},
        )
        await add_edge(
            db,
            scope_key,
            primary,
            template_node,
            EdgeType.MESSAGE_MATCHES_TEMPLATE,
            ev,
            confidence="low",
            attributes={"template_hash": tpl},
        )
    elif request.kind is CheckKind.LINK and request.url:
        primary = await upsert_node(
            db,
            scope_key,
            NodeType.URL,
            h("url", request.url),
            label=request.url[:200],
            metadata={"source": "link_check"},
        )
    elif request.kind is CheckKind.SCREENSHOT and request.evidence_id:
        primary = await upsert_node(
            db,
            scope_key,
            NodeType.SCREENSHOT_FINDING,
            f"evidence:{request.evidence_id}",
            label="screenshot:" + str(request.evidence_id)[:8],
            metadata={"evidence_linked": True},
        )
    text = request.text or ""
    raw_urls = ([request.url] if request.url else []) + URL_RE.findall(text)
    for raw in raw_urls[:10]:
        norm = normalize_url(raw)
        if not norm:
            continue
        key, host, display = norm
        url_node = await _indicator_nodes(
            db,
            scope_key,
            primary,
            ev,
            EdgeType.MESSAGE_CONTAINS_URL
            if request.kind is CheckKind.MESSAGE
            else EdgeType.URL_REDIRECTS_TO,
            NodeType.URL,
            key,
            display,
            metadata={"host": host},
        )
        if (
            primary is not None
            and request.kind is CheckKind.LINK
            and primary.node_type != NodeType.URL.value
        ):
            await add_edge(
                db, scope_key, primary, url_node, EdgeType.REPORT_DESCRIBES_INDICATOR, ev
            )
        dom_node = await upsert_node(
            db, scope_key, NodeType.DOMAIN, host, label=host, metadata={"host": host}
        )
        await add_edge(
            db, scope_key, url_node, dom_node, EdgeType.URL_TARGETS_DOMAIN, ev, confidence="medium"
        )
        web_node = await upsert_node(
            db,
            scope_key,
            NodeType.WEBSITE,
            key,
            label=display,
            metadata={"url": display, "host": host},
        )
        await add_edge(
            db, scope_key, web_node, dom_node, EdgeType.URL_TARGETS_DOMAIN, ev, confidence="medium"
        )
    scan = URL_RE.sub(" ", text)
    for match in PHONE_RE.findall(scan)[:8]:
        norm = normalize_phone(match)
        if not norm:
            continue
        ident, label = norm
        node = await upsert_node(
            db, scope_key, NodeType.PHONE_INDICATOR, ident, label=label, metadata={"masked": True}
        )
        if primary is not None:
            await add_edge(
                db,
                scope_key,
                primary,
                node,
                EdgeType.MESSAGE_REQUESTS_PHONE,
                ev,
                confidence="medium",
                attributes={"masked": True},
            )
    for match in PAY_RE.findall(scan)[:8]:
        norm = normalize_payment(match)
        if not norm:
            continue
        ident, label = norm
        node = await upsert_node(
            db,
            scope_key,
            NodeType.PAYMENT_BENEFICIARY,
            ident,
            label=label,
            metadata={"masked": True},
        )
        if primary is not None:
            await add_edge(
                db,
                scope_key,
                primary,
                node,
                EdgeType.MESSAGE_REQUESTS_PAYMENT,
                ev,
                confidence="medium",
                attributes={"masked": True},
            )
    brands: list[str] = []
    for f in decision.findings:
        ref = f.evidence_ref or ""
        if "brand:" in ref:
            token = ref.split("brand:", 1)[1].strip().lower()[:60]
            if token and token not in brands:
                brands.append(token)
    for brand in brands[:5]:
        bnode = await upsert_node(
            db,
            scope_key,
            NodeType.BRAND_IDENTITY,
            brand,
            label="claimed:" + brand,
            metadata={"identity_state": "reported", "verified": False, "trust": "claimed"},
        )
        if primary is not None:
            await add_edge(
                db,
                scope_key,
                primary,
                bnode,
                EdgeType.WEBSITE_CLAIMS_BRAND,
                ev,
                attributes={"identity_state": "reported", "verified": False},
            )
    site = site if isinstance(site, dict) else {}
    form_hosts: list[str] = []
    for form in (site.get("forms") or [])[:10]:
        if not isinstance(form, dict):
            continue
        action = str(form.get("action") or "")[:240]
        fields = int(form.get("credential_fields") or form.get("password_fields") or 0) + int(
            form.get("otp_fields") or 0
        )
        if not action and fields <= 0:
            continue
        fnode = await upsert_node(
            db,
            scope_key,
            NodeType.WEBSITE_FORM,
            f"{primary.label if primary else ''}|{action}|{fields}",
            label=("credential_form" if fields else "form") + (":" + action[:80] if action else ""),
            metadata={"action": action[:200], "credential_fields": fields},
        )
        if primary is not None:
            await add_edge(
                db,
                scope_key,
                primary,
                fnode,
                EdgeType.WEBSITE_PRESENTS_FORM,
                ev,
                confidence="medium" if fields else "low",
            )
        parts = urlsplit(action)
        if parts.scheme in {"http", "https"} and parts.hostname:
            form_hosts.append(parts.hostname.lower())
        for hop in (form.get("external_actions") or [])[:5]:
            hp = urlsplit(str(hop))
            if hp.hostname:
                form_hosts.append(hp.hostname.lower())
    if not form_hosts and any(
        c.category.value in {"credential_harvesting", "otp_harvesting", "financial_phishing"}
        for c in decision.threat_classifications
    ):
        fnode = await upsert_node(
            db,
            scope_key,
            NodeType.WEBSITE_FORM,
            f"{primary.label if primary else decision.decision_id}|credential",
            label="credential_form",
            metadata={"credential_fields": 1},
        )
        if primary is not None:
            await add_edge(
                db,
                scope_key,
                primary,
                fnode,
                EdgeType.WEBSITE_PRESENTS_FORM,
                ev,
                confidence="medium",
            )
    for host in dict.fromkeys(form_hosts):
        dom = await upsert_node(
            db, scope_key, NodeType.DOMAIN, host, label=host, metadata={"host": host}
        )
        if primary is not None:
            await add_edge(
                db,
                scope_key,
                primary,
                dom,
                EdgeType.FORM_SUBMITS_TO,
                ev,
                confidence="medium",
                attributes={"submission_host": True},
            )
    return ev


async def ingest_evidence_analysis(
    db: AsyncSession, scope_key: str, item: EvidenceItem
) -> ECGEvidence:
    observed = item.analyzed_at or item.created_at or now_utc()
    ev = await add_evidence(
        db,
        scope_key,
        source_kind="evidence",
        source_id=str(item.id),
        detector="isolated_evidence_worker",
        rule_version=ECG_RULESET_VERSION,
        evidence_ref=f"evidence:{item.id}:analysis",
        observed_at=observed,
        confidence="medium" if item.status == "verified" else "low",
        payload={
            "status": item.status,
            "media_type": item.media_type,
            "artifact_role": item.artifact_role,
            "sha256_prefix": item.sha256[:12],
            "analysis_keys": sorted((item.analysis or {}).keys())[:20],
        },
    )
    shot = await upsert_node(
        db,
        scope_key,
        NodeType.SCREENSHOT_FINDING,
        f"evidence:{item.id}",
        label="screenshot:" + str(item.id)[:8],
        metadata={"media_type": item.media_type, "status": item.status},
    )
    report = await upsert_node(
        db,
        scope_key,
        NodeType.SCAM_REPORT,
        f"evidence-report:{item.id}",
        label="evidence-report:" + str(item.id)[:8],
        metadata={"source": "evidence_vault"},
    )
    await add_edge(
        db,
        scope_key,
        shot,
        report,
        EdgeType.SCREENSHOT_SUPPORTS_REPORT,
        ev,
        confidence="medium" if item.status == "verified" else "low",
    )
    return ev


async def create_submission(db: AsyncSession, scope_key: str, payload) -> ECGSubmission:
    cleaned = []
    for ind in payload.indicators:
        kind = ind.kind.strip().lower()
        norm = normalize_value(kind, ind.value)
        if not norm:
            continue
        ident, label = norm
        cleaned.append(
            {
                "kind": kind,
                "identity_sha256": h("submitted", kind, ident)[:24],
                "label": label[:160],
                "context_sha256": h(ind.context or "")[:16] if ind.context else None,
            }
        )
    if not cleaned and not payload.message_fingerprint:
        raise ValueError("Submission requires at least one valid indicator or message fingerprint")
    summary = {
        "narrative_present": bool(payload.narrative),
        "narrative_sha256": h(payload.narrative)[:24] if payload.narrative else None,
        "narrative_chars": len(payload.narrative or ""),
        "indicator_count": len(cleaned),
    }
    row = ECGSubmission(
        scope_key=scope_key,
        report_kind=payload.report_kind[:32],
        status="unverified",
        indicators=cleaned,
        message_fingerprint=payload.message_fingerprint,
        payload_summary=summary,
    )
    db.add(row)
    await db.flush()
    return row


KIND_NODE = {
    "url": NodeType.URL,
    "link": NodeType.URL,
    "domain": NodeType.DOMAIN,
    "host": NodeType.DOMAIN,
    "phone": NodeType.PHONE_INDICATOR,
    "phone_number": NodeType.PHONE_INDICATOR,
    "payment": NodeType.PAYMENT_BENEFICIARY,
    "wallet": NodeType.PAYMENT_BENEFICIARY,
    "account": NodeType.PAYMENT_BENEFICIARY,
    "iban": NodeType.PAYMENT_BENEFICIARY,
    "brand": NodeType.BRAND_IDENTITY,
}


async def verify_submission(
    db: AsyncSession,
    row: ECGSubmission,
    reviewer_id: str,
    notes: str | None = None,
    confirm: bool = True,
) -> ECGEvidence | None:
    row.verified_by = reviewer_id[:120]
    row.verified_at = now_utc()
    row.verification_notes = (notes or "")[:300]
    if not confirm:
        row.status = "rejected"
        await db.flush()
        return None
    row.status = "verified"
    ev = await add_evidence(
        db,
        "global",
        source_kind="verified_report",
        source_id=str(row.id),
        detector="reviewer_verification",
        rule_version=ECG_RULESET_VERSION,
        evidence_ref=f"submission:{row.id}:verified",
        payload={
            "verified_report": True,
            "indicator_count": len(row.indicators),
            "summary": row.payload_summary,
        },
        observed_at=row.verified_at,
        confidence="high",
        verification="verified",
    )
    report = await upsert_node(
        db,
        "global",
        NodeType.SCAM_REPORT,
        f"verified-submission:{row.id}",
        label="verified-report:" + str(row.id)[:8],
        trust="verified",
        metadata={"verified": True},
        observed_at=row.verified_at,
    )
    for ind in row.indicators:
        ntype = KIND_NODE.get(str(ind.get("kind") or "").lower())
        if ntype is None:
            continue
        node = await upsert_node(
            db,
            "global",
            ntype,
            str(ind.get("identity_sha256")),
            label=str(ind.get("label") or "indicator")[:160],
            trust="verified",
            metadata={"identity_state": "reviewer_verified"},
            observed_at=row.verified_at,
        )
        await add_edge(
            db,
            "global",
            report,
            node,
            EdgeType.REPORT_DESCRIBES_INDICATOR,
            ev,
            confidence="high",
            attributes={"verification": "verified", "indicator_kind": str(ind.get("kind") or "")},
        )
    await db.flush()
    return ev


# END_I6
