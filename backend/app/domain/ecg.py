"""ECG domain contracts: typed nodes, relationships, ordinal confidence, explainable reports."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

ECG_RULESET_VERSION = "ecg-1.0.0"


class NodeType(StrEnum):
    MESSAGE = "message"
    URL = "url"
    DOMAIN = "domain"
    REDIRECT_DESTINATION = "redirect_destination"
    WEBSITE = "website"
    WEBSITE_FORM = "website_form"
    BRAND_IDENTITY = "brand_identity"
    PHONE_INDICATOR = "phone_indicator"
    PAYMENT_BENEFICIARY = "payment_beneficiary"
    SCREENSHOT_FINDING = "screenshot_finding"
    TRANSACTION_EVIDENCE = "transaction_evidence"
    SCAM_REPORT = "scam_report"
    POTENTIAL_CAMPAIGN = "potential_campaign"
    MESSAGE_TEMPLATE = "message_template"


class EdgeType(StrEnum):
    MESSAGE_CONTAINS_URL = "message_contains_url"
    URL_TARGETS_DOMAIN = "url_targets_domain"
    URL_REDIRECTS_TO = "url_redirects_to"
    WEBSITE_PRESENTS_FORM = "website_presents_form"
    FORM_SUBMITS_TO = "form_submits_to"
    WEBSITE_CLAIMS_BRAND = "website_claims_brand"
    MESSAGE_REQUESTS_PHONE = "message_requests_phone"
    MESSAGE_REQUESTS_PAYMENT = "message_requests_payment"
    MESSAGE_MATCHES_TEMPLATE = "message_matches_template"
    SCREENSHOT_SUPPORTS_REPORT = "screenshot_supports_report"
    TRANSACTION_REFERENCES_BENEFICIARY = "transaction_references_beneficiary"
    REPORT_DESCRIBES_INDICATOR = "report_describes_indicator"
    INDICATOR_VERIFIED_MALICIOUS = "indicator_verified_malicious"
    CAMPAIGN_HAS_INDICATOR = "campaign_has_indicator"


class ConfidenceOrdinal(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CampaignAssessment(StrEnum):
    CONFIRMED_MALICIOUS_INFRASTRUCTURE = "confirmed_malicious_infrastructure"
    STRONGLY_SUSPICIOUS_CAMPAIGN = "strongly_suspicious_campaign"
    POSSIBLE_RELATIONSHIP = "possible_relationship"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ActivityStatus(StrEnum):
    ACTIVE = "active"
    DORMANT = "dormant"
    ENDED = "ended"
    UNKNOWN = "unknown"


class SubmissionStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    REJECTED = "rejected"
    REVOKED = "revoked"


class EvidenceStatus(StrEnum):
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    CORRECTED = "corrected"
    REVOKED = "revoked"


class OrdinalEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_ref: str = Field(max_length=160)
    provenance: str = Field(max_length=128)
    observed_at: str
    independence_group: str = Field(max_length=80)
    confidence: ConfidenceOrdinal = ConfidenceOrdinal.LOW
    rule_version: str = "unknown"
    verified: bool = False


class GraphNodeRead(BaseModel):
    id: str
    node_type: NodeType
    label: str
    identity_hash: str
    first_seen_at: str
    last_seen_at: str
    status: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeRead(BaseModel):
    id: str
    src_id: str
    dst_id: str
    edge_type: EdgeType
    evidence_ref: str
    provenance: str
    observed_at: str
    first_seen_at: str
    last_seen_at: str
    valid_to: str | None
    independence_group: str
    confidence: ConfidenceOrdinal
    rule_version: str
    verified: bool
    attributes: dict[str, Any] = Field(default_factory=dict)


class IndicatorInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=2, max_length=32)
    value: str = Field(min_length=2, max_length=2048)
    context: str | None = Field(default=None, max_length=500)


class SubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report_kind: str = Field(default="scam_report", max_length=32)
    indicators: list[IndicatorInput] = Field(default_factory=list, max_length=50)
    message_fingerprint: str | None = Field(default=None, max_length=128)
    narrative: str | None = Field(default=None, max_length=1000)


class SubmissionRead(BaseModel):
    id: str
    status: str
    report_kind: str
    indicators: list[dict[str, Any]]
    created_at: str
    verified_at: str | None
    verification_notes: str | None
    message: str


class CampaignReport(BaseModel):
    campaign_id: str
    campaign_key: str
    assessment: CampaignAssessment
    activity_status: ActivityStatus
    confidence: ConfidenceOrdinal
    title: str
    first_observed: str | None
    last_observed: str | None
    independent_report_count: int
    evidence_count: int
    independent_group_count: int
    correlated_signal_count: int
    deduplicated_finding_count: int
    related_domains: list[str] = Field(default_factory=list)
    related_urls: list[str] = Field(default_factory=list)
    message_patterns: list[str] = Field(default_factory=list)
    website_findings: list[dict[str, Any]] = Field(default_factory=list)
    phone_indicators: list[str] = Field(default_factory=list)
    payment_indicators: list[str] = Field(default_factory=list)
    known_relationships: list[dict[str, Any]] = Field(default_factory=list)
    unknown_relationships: list[str] = Field(default_factory=list)
    independent_evidence: list[dict[str, Any]] = Field(default_factory=list)
    correlated_evidence: list[dict[str, Any]] = Field(default_factory=list)
    uncertainty: list[str] = Field(default_factory=list)
    attribution_status: str = "not_assigned"
    attribution_note: str = "Graph association is not proof of criminal identity or ownership."
    explanation: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    indicator_verification: dict[str, str] = Field(default_factory=dict)
    ruleset_version: str = ECG_RULESET_VERSION
    generated_at: str


class CampaignSummary(BaseModel):
    campaign_id: str
    campaign_key: str
    assessment: CampaignAssessment
    activity_status: ActivityStatus
    confidence: ConfidenceOrdinal
    title: str
    first_observed: str | None
    last_observed: str | None
    independent_report_count: int
    evidence_count: int
    related_domain_count: int


class ErrorMessage(BaseModel):
    detail: str


# END2
