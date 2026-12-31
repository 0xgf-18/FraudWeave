"""Bounded correlation, evidence fusion and explainable campaign snapshots."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ECGCampaign, ECGCampaignEvidence, ECGEdge, ECGEvidence, ECGNode
from app.domain.ecg import (
    ECG_RULESET_VERSION,
    ActivityStatus,
    CampaignAssessment,
    ConfidenceOrdinal,
    EdgeType,
    NodeType,
)
from app.services.ecg_graph import aware, h, iso, now_utc, scoped_edges

MALICIOUS_CATEGORIES = {
    "financial_phishing",
    "credential_harvesting",
    "otp_harvesting",
    "brand_impersonation",
    "payment_investment_scam",
    "malware_distribution",
}
WEAK_EDGE_TYPES = {EdgeType.MESSAGE_REQUESTS_PHONE.value, EdgeType.MESSAGE_MATCHES_TEMPLATE.value}
STRONG_EDGE_TYPES = {
    EdgeType.MESSAGE_CONTAINS_URL.value,
    EdgeType.URL_TARGETS_DOMAIN.value,
    EdgeType.URL_REDIRECTS_TO.value,
    EdgeType.WEBSITE_PRESENTS_FORM.value,
    EdgeType.FORM_SUBMITS_TO.value,
    EdgeType.WEBSITE_CLAIMS_BRAND.value,
    EdgeType.SCREENSHOT_SUPPORTS_REPORT.value,
    EdgeType.REPORT_DESCRIBES_INDICATOR.value,
    EdgeType.TRANSACTION_REFERENCES_BENEFICIARY.value,
    EdgeType.INDICATOR_VERIFIED_MALICIOUS.value,
    EdgeType.MESSAGE_REQUESTS_PAYMENT.value,
}
ALLOWED_VERIFICATION = {"system_derived", "verified"}
CONF_RANK = {"low": 0, "medium": 1, "high": 2}
RANK_CONF = {0: "low", 1: "medium", 2: "high"}


def _activity(last_seen, now) -> ActivityStatus:
    if last_seen is None:
        return ActivityStatus.UNKNOWN
    if last_seen >= now - timedelta(days=14):
        return ActivityStatus.ACTIVE
    if last_seen >= now - timedelta(days=60):
        return ActivityStatus.DORMANT
    return ActivityStatus.ENDED


def _evidence_signal(ev: ECGEvidence) -> bool:
    payload = ev.payload or {}
    cats = {
        str(c.get("category") or "")
        for c in (payload.get("classifications") or [])
        if isinstance(c, dict)
    }
    if cats & MALICIOUS_CATEGORIES:
        return True
    findings = payload.get("findings") or []
    if any(isinstance(f, dict) and float(f.get("confidence") or 0) >= 0.65 for f in findings):
        return True
    if ev.verification == "verified":
        return True
    return bool(payload.get("verified_report"))


def _findings_count(ev: ECGEvidence) -> int:
    p = ev.payload or {}
    return max(1, min(40, len(p.get("findings") or []))) if p.get("findings") else 1


def _component_report(
    scope_key: str, nodes: dict, edges: list[ECGEdge], evidence: dict, now
) -> dict | None:
    if not evidence:
        return None
    evs = list(evidence.values())
    if any(ev.verification not in ALLOWED_VERIFICATION for ev in evs):
        return None
    groups: dict[str, list[ECGEvidence]] = {}
    for ev in evs:
        groups.setdefault(ev.independence_group, []).append(ev)
    independent = [
        max(items, key=lambda e: CONF_RANK.get(e.confidence, 0)) for items in groups.values()
    ]
    high_groups = sum(1 for ev in independent if _evidence_signal(ev))
    if high_groups == 0:
        return None
    reports = len({ev.source_id for ev in evs})
    weak_node_types = {
        NodeType.PHONE_INDICATOR.value,
        NodeType.MESSAGE_TEMPLATE.value,
        NodeType.BRAND_IDENTITY.value,
    }
    incident: dict = {}
    for e in edges:
        ev = evidence.get(e.evidence_id)
        if ev is None:
            continue
        for nid in (e.src_node_id, e.dst_node_id):
            incident.setdefault(nid, set()).add(ev.independence_group)
    strong = any(
        nodes.get(nid) is not None
        and nodes[nid].node_type not in weak_node_types
        and len(groups) >= 2
        for nid, gs in incident.items()
        if len(gs) >= 2
    )
    weak_only = not strong
    verified = any(ev.verification == "verified" for ev in evs)
    if reports < 2:
        assessment, confidence = CampaignAssessment.INSUFFICIENT_EVIDENCE, ConfidenceOrdinal.LOW
    elif verified and high_groups >= 2 and not weak_only:
        assessment, confidence = (
            CampaignAssessment.CONFIRMED_MALICIOUS_INFRASTRUCTURE,
            ConfidenceOrdinal.HIGH,
        )
    elif high_groups >= 2 and not weak_only:
        assessment = CampaignAssessment.STRONGLY_SUSPICIOUS_CAMPAIGN
        confidence = ConfidenceOrdinal.HIGH if strong else ConfidenceOrdinal.MEDIUM
    elif weak_only:
        assessment, confidence = CampaignAssessment.POSSIBLE_RELATIONSHIP, ConfidenceOrdinal.LOW
    else:
        assessment, confidence = CampaignAssessment.INSUFFICIENT_EVIDENCE, ConfidenceOrdinal.LOW
    observed = [aware(e.observed_at) for e in evs] + [aware(e.last_seen_at) for e in edges]
    first, last = min(observed), max(observed)
    activity = _activity(last, now)
    if activity is ActivityStatus.ENDED:
        confidence = ConfidenceOrdinal(
            ConfidenceOrdinal.LOW
            if confidence != ConfidenceOrdinal.HIGH
            else ConfidenceOrdinal.MEDIUM
        )
    key = h(scope_key, *sorted(str(n.id) for n in nodes.values()))[:32]
    return {
        "campaign_key": key,
        "scope_key": scope_key,
        "assessment": assessment.value,
        "activity_status": activity.value,
        "confidence": confidence.value,
        "first_observed": first,
        "last_observed": last,
        "reports": reports,
        "independent": independent,
        "evidence": evs,
        "groups": len(groups),
        "high_groups": high_groups,
        "strong": strong,
        "weak_only": weak_only,
        "verified": verified,
    }


def _report_payload(info: dict, nodes: dict, edges: list[ECGEdge], now) -> dict:
    assessment = info["assessment"]
    assessment_enum = CampaignAssessment(assessment)
    if info["reports"] < 2:
        assessment_enum, info["confidence"] = CampaignAssessment.INSUFFICIENT_EVIDENCE, "low"
    elif (
        info["weak_only"]
        and assessment_enum is not CampaignAssessment.CONFIRMED_MALICIOUS_INFRASTRUCTURE
    ):
        assessment_enum, info["confidence"] = CampaignAssessment.POSSIBLE_RELATIONSHIP, "low"
    elif assessment_enum is CampaignAssessment.CONFIRMED_MALICIOUS_INFRASTRUCTURE and (
        not info["verified"] or info["high_groups"] < 2
    ):
        assessment_enum, info["confidence"] = (
            CampaignAssessment.STRONGLY_SUSPICIOUS_CAMPAIGN,
            "medium",
        )

    def labels(ntype: str) -> list[str]:
        return sorted({n.label for n in nodes.values() if n.node_type == ntype})

    known = []
    for e in edges:
        s, d = nodes.get(e.src_node_id), nodes.get(e.dst_node_id)
        known.append(
            {
                "src_type": s.node_type if s else "unknown",
                "src_label": s.label if s else "unknown",
                "edge_type": e.edge_type,
                "dst_type": d.node_type if d else "unknown",
                "dst_label": d.label if d else "unknown",
                "evidence_ref": e.evidence_ref,
                "provenance": e.provenance,
                "observed_at": iso(e.observed_at),
                "independence_group": e.independence_group,
                "confidence": e.confidence,
                "rule_version": e.rule_version,
            }
        )
    independent = []
    correlated = []
    for ev in info["independent"]:
        cats = [
            str(c.get("category"))
            for c in ((ev.payload or {}).get("classifications") or [])
            if isinstance(c, dict)
        ]
        independent.append(
            {
                "group": ev.independence_group,
                "evidence_id": str(ev.id),
                "evidence_ref": ev.evidence_ref,
                "source_kind": ev.source_kind,
                "detector": ev.detector,
                "verification": ev.verification,
                "confidence": ev.confidence,
                "observed_at": iso(ev.observed_at),
                "categories": cats[:10],
                "rule_version": ev.rule_version,
            }
        )
    grouped: dict[str, list[ECGEvidence]] = {}
    for ev in info["evidence"]:
        grouped.setdefault(ev.independence_group, []).append(ev)
    for group, items in grouped.items():
        if len(items) > 1:
            correlated.append(
                {
                    "group": group,
                    "evidence_ids": [str(x.id) for x in items],
                    "counted_once": True,
                    "evidence_refs": [x.evidence_ref for x in items[:10]],
                }
            )
    findings_total = sum(_findings_count(ev) for ev in info["evidence"])
    dedup = max(0, findings_total - len(info["independent"]))
    verification_map = {}
    for n in nodes.values():
        if n.node_type in {
            NodeType.URL.value,
            NodeType.DOMAIN.value,
            NodeType.PHONE_INDICATOR.value,
            NodeType.PAYMENT_BENEFICIARY.value,
            NodeType.WEBSITE_FORM.value,
        }:
            verification_map[n.label] = (
                "verified" if n.trust_level == "verified" else "system_derived"
            )
    uncertainty = ["Traversal bounded to active evidence and configured depth/node limits."]
    if info["weak_only"]:
        uncertainty.append(
            "Only shared weak indicators (phone/template) connect these observations; "
            "common criminal ownership is not established."
        )
    if not info["verified"]:
        uncertainty.append(
            "Indicators are detector-derived and have not been independently verified."
        )
    if any(n.node_type == NodeType.BRAND_IDENTITY.value for n in nodes.values()):
        uncertainty.append(
            "Brand identity is a reported/claimed identity, not a verified owner identity."
        )
    if info["activity_status"] == ActivityStatus.ENDED.value:
        uncertainty.append(
            "Campaign evidence is older than 60 days; temporal decay reduced confidence."
        )
    domain_labels = labels(NodeType.DOMAIN.value)
    title_focus = (
        domain_labels[0] if domain_labels else (labels(NodeType.SCAM_REPORT.value) or ["graph"])[0]
    )
    title = (assessment_enum.value.replace("_", " ").title() + " — " + title_focus)[:200]
    explanation = [
        (
            f"Connected {len(info['evidence'])} evidence record(s) across "
            f"{len(info['independent'])} independent group(s) and "
            f"{info['reports']} report source(s)."
        ),
        (
            "Relationship evidence uses edge types: "
            f"{', '.join(sorted({e.edge_type for e in edges})[:12])}."
        ),
        (
            "Detector-derived findings counted once per independence group; "
            f"{dedup} correlated finding occurrence(s) were not double-counted."
        ),
        (
            "Verification state: "
            f"{'verified evidence present' if info['verified'] else 'no verified indicator'}."
        ),
    ]
    return {
        "campaign_key": info["campaign_key"],
        "assessment": assessment_enum.value,
        "activity_status": info["activity_status"],
        "confidence": info["confidence"],
        "title": title,
        "first_observed": iso(info["first_observed"]),
        "last_observed": iso(info["last_observed"]),
        "independent_report_count": info["reports"],
        "evidence_count": len(info["evidence"]),
        "independent_group_count": len(info["independent"]),
        "correlated_signal_count": findings_total,
        "deduplicated_finding_count": dedup,
        "related_domains": labels(NodeType.DOMAIN.value),
        "related_urls": labels(NodeType.URL.value),
        "message_patterns": labels(NodeType.MESSAGE_TEMPLATE.value),
        "website_findings": [
            {
                "edge_type": e.edge_type,
                "src": str(nodes.get(e.src_node_id).label if nodes.get(e.src_node_id) else ""),
                "dst": str(nodes.get(e.dst_node_id).label if nodes.get(e.dst_node_id) else ""),
                "evidence_ref": e.evidence_ref,
                "confidence": e.confidence,
                "attributes": e.attributes,
            }
            for e in edges
            if e.edge_type
            in {
                EdgeType.WEBSITE_PRESENTS_FORM.value,
                EdgeType.FORM_SUBMITS_TO.value,
                EdgeType.WEBSITE_CLAIMS_BRAND.value,
                EdgeType.URL_REDIRECTS_TO.value,
            }
        ][:30],
        "phone_indicators": labels(NodeType.PHONE_INDICATOR.value),
        "payment_indicators": labels(NodeType.PAYMENT_BENEFICIARY.value),
        "known_relationships": known[:100],
        "unknown_relationships": [
            "Unobserved ownership or operator identities.",
            "Destinations not present in this tenant/global graph scope.",
            "Relationships beyond the bounded traversal depth or outside the "
            "active temporal window.",
        ],
        "independent_evidence": independent,
        "correlated_evidence": correlated,
        "uncertainty": uncertainty,
        "attribution_status": "not_assigned",
        "attribution_note": "Graph association is not proof of criminal identity or ownership.",
        "explanation": explanation,
        "evidence_ids": [str(ev.id) for ev in info["evidence"]],
        "indicator_verification": verification_map,
        "ruleset_version": ECG_RULESET_VERSION,
        "generated_at": iso(now),
    }


async def correlate_scope(
    db: AsyncSession,
    scope_key: str,
    *,
    now=None,
    window_days: int | None = None,
    max_nodes: int = 500,
    persist: bool = True,
) -> list[dict]:
    now = aware(now) or now_utc()
    max_nodes = max(2, min(int(max_nodes), 1000))
    since = now - timedelta(days=int(window_days)) if window_days else None
    edges = await scoped_edges(db, scope_key, since=since, limit=5000)
    if not edges:
        if persist:
            await _retire_missing(db, scope_key, set())
        return []
    ref_evs = list(
        await db.scalars(
            select(ECGEvidence).where(
                ECGEvidence.scope_key == scope_key,
                ECGEvidence.id.in_({e.evidence_id for e in edges[:900]}),
            )
        )
    )
    allowed = {
        ev.id: ev
        for ev in ref_evs
        if ev.status == "active" and ev.verification in ALLOWED_VERIFICATION
    }
    edges = [e for e in edges if e.evidence_id in allowed][:5000]
    if not edges:
        if persist:
            await _retire_missing(db, scope_key, set())
        return []
    node_ids = {e.src_node_id for e in edges} | {e.dst_node_id for e in edges}
    if len(node_ids) > max_nodes:
        keep = sorted(node_ids, key=lambda x: str(x))[:max_nodes]
        keep_set = set(keep)
        edges = [e for e in edges if e.src_node_id in keep_set and e.dst_node_id in keep_set]
        node_ids = keep_set
    nodes = {
        n.id: n
        for n in await db.scalars(
            select(ECGNode).where(ECGNode.scope_key == scope_key, ECGNode.id.in_(node_ids))
        )
    }
    parent = {nid: nid for nid in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for e in edges:
        if e.src_node_id in parent and e.dst_node_id in parent:
            union(e.src_node_id, e.dst_node_id)
    comps: dict = {}
    for nid in nodes:
        comps.setdefault(find(nid), set()).add(nid)
    reports = []
    for members in comps.values():
        if len(members) < 2:
            continue
        cedges = [e for e in edges if e.src_node_id in members and e.dst_node_id in members]
        cev = {e.evidence_id: allowed[e.evidence_id] for e in cedges}
        cnodes = {nid: nodes[nid] for nid in members}
        info = _component_report(scope_key, cnodes, cedges, cev, now)
        if info is None or (info["reports"] < 2 and not info["verified"]):
            continue
        payload = _report_payload(info, cnodes, cedges, now)
        if persist:
            await _save_campaign(db, scope_key, info, cnodes, cedges, payload)
        reports.append(payload)
    if persist:
        await _retire_missing(db, scope_key, {r["campaign_key"] for r in reports})
    reports.sort(key=lambda r: (r["assessment"], r["campaign_key"]))
    return reports


async def _save_campaign(
    db: AsyncSession, scope_key: str, info: dict, nodes: dict, edges: list[ECGEdge], payload: dict
) -> ECGCampaign:
    row = await db.scalar(
        select(ECGCampaign).where(
            ECGCampaign.scope_key == scope_key, ECGCampaign.campaign_key == payload["campaign_key"]
        )
    )
    comparable = {k: v for k, v in payload.items() if k != "generated_at"}
    if row is not None and all(row.report_json.get(k) == v for k, v in comparable.items()):
        row.status = "active"
        return row
    independent_ids = {str(ev.id) for ev in info["independent"]}
    if row is None:
        row = ECGCampaign(
            scope_key=scope_key,
            campaign_key=payload["campaign_key"],
            assessment=payload["assessment"],
            activity_status=payload["activity_status"],
            confidence=payload["confidence"],
            title=payload["title"],
            first_observed=info["first_observed"],
            last_observed=info["last_observed"],
            independent_report_count=payload["independent_report_count"],
            evidence_count=payload["evidence_count"],
            status="active",
            version=1,
            report_json=payload,
        )
        db.add(row)
        await db.flush()
    else:
        row.assessment = payload["assessment"]
        row.activity_status = payload["activity_status"]
        row.confidence = payload["confidence"]
        row.title = payload["title"]
        row.first_observed = info["first_observed"]
        row.last_observed = info["last_observed"]
        row.independent_report_count = payload["independent_report_count"]
        row.evidence_count = payload["evidence_count"]
        row.status = "active"
        row.version = (row.version or 0) + 1
        row.report_json = payload
        await db.execute(
            delete(ECGCampaignEvidence).where(ECGCampaignEvidence.campaign_id == row.id)
        )
    for ev in info["evidence"]:
        db.add(
            ECGCampaignEvidence(
                campaign_id=row.id,
                evidence_id=ev.id,
                role="supporting",
                is_independent=str(ev.id) in independent_ids,
            )
        )
    await db.flush()
    return row


async def _retire_missing(db: AsyncSession, scope_key: str, keep_keys: set[str]) -> None:
    rows = list(
        await db.scalars(
            select(ECGCampaign).where(
                ECGCampaign.scope_key == scope_key, ECGCampaign.status == "active"
            )
        )
    )
    for row in rows:
        if row.campaign_key not in keep_keys:
            row.status = "retired"
    await db.flush()


# END_C6
