"""DecisionRecord contract and lifecycle.

A decision is never a binary "safe" verdict. Analysis flows:
pending -> provisional -> confirmed | rejected | inconclusive.
Terminal states are immutable; a re-check creates a new decision.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.taxonomy import ThreatClassification


class DecisionStatus(StrEnum):
    PENDING = "pending"
    PROVISIONAL = "provisional"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"


class RiskBand(StrEnum):
    UNKNOWN = "unknown"
    LOW = "low"
    SUSPICIOUS = "suspicious"
    HIGH = "high"


class ReasonCode(StrEnum):
    OTP_REQUESTED = "otp_requested"
    SENDER_NOT_OFFICIAL = "sender_not_official"
    DOMAIN_AGE_LT_30D = "domain_age_lt_30d"
    WALLET_ID_REPORTED = "wallet_id_reported"
    SCREENSHOT_HASH_REUSED = "screenshot_hash_reused"
    FONT_LAYOUT_MISMATCH = "font_layout_mismatch"
    AMOUNT_OCR_INCONSISTENT = "amount_ocr_inconsistent"
    URGENCY_LANGUAGE = "urgency_language"
    SHORTENER_CHAIN = "shortener_chain"
    IMPERSONATION_LANGUAGE = "impersonation_language"
    PRIZE_OR_INVESTMENT_LURE = "prize_or_investment_lure"
    JOB_OR_LOAN_LURE = "job_or_loan_lure"
    PARCEL_OR_BILL_LURE = "parcel_or_bill_lure"
    CREDENTIAL_REQUEST = "credential_request"
    URL_USES_HTTP = "url_uses_http"
    IP_LITERAL_URL = "ip_literal_url"
    PUNYCODE_DOMAIN = "punycode_domain"
    URL_USERINFO = "url_userinfo"
    REPORTED_INDICATOR = "reported_indicator"
    SHORT_MESSAGE_ABSTAIN = "short_message_abstain"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    ANALYZER_UNAVAILABLE = "analyzer_unavailable"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    MODEL_UNCERTAIN = "model_uncertain"
    INTENT_CHAIN_SOCIAL_ENGINEERING = "intent_chain_social_engineering"
    HOMOGLYPH_MULTISCRIPT = "homoglyph_multiscript"
    DECEPTIVE_URL_STRUCTURE = "deceptive_url_structure"
    REDIRECT_CROSS_DOMAIN = "redirect_cross_domain"
    REDIRECT_CHAIN_EXCESSIVE = "redirect_chain_excessive"
    DOMAIN_REPUTATION_MATCH = "domain_reputation_match"
    BRAND_IMPERSONATION_DOMAIN = "brand_impersonation_domain"
    WEBSITE_CREDENTIAL_HARVESTING = "website_credential_harvesting"
    WEBSITE_OTP_HARVESTING = "website_otp_harvesting"
    WEBSITE_FORM_ACTION_MISMATCH = "website_form_action_mismatch"
    WEBSITE_BRAND_IDENTITY_MISMATCH = "website_brand_identity_mismatch"
    WEBSITE_SUSPICIOUS_EXTERNAL_RESOURCE = "website_suspicious_external_resource"
    WEBSITE_STRUCTURE_BEHAVIOR_ANOMALY = "website_structure_behavior_anomaly"
    WEBSITE_REDIRECT_RISK = "website_redirect_risk"
    WEBSITE_PAYMENT_DESTINATION_RISK = "website_payment_destination_risk"
    WEBSITE_CONTENT_INCONSISTENCY = "website_content_inconsistency"
    IMAGE_C2PA_PROVENANCE = "image_c2pa_provenance"
    IMAGE_METADATA_SIGNAL = "image_metadata_signal"
    IMAGE_OCR_FIELDS_EXTRACTED = "image_ocr_fields_extracted"
    IMAGE_FORENSIC_SIGNAL = "image_forensic_signal"
    IMAGE_AI_GENERATION_SIGNAL = "image_ai_generation_signal"
    IMAGE_PAYMENT_NOT_VERIFIED = "image_payment_not_verified"


TERMINAL_STATUSES = frozenset(
    {DecisionStatus.CONFIRMED, DecisionStatus.REJECTED, DecisionStatus.INCONCLUSIVE}
)
ALLOWED_TRANSITIONS: dict[DecisionStatus, frozenset[DecisionStatus]] = {
    DecisionStatus.PENDING: frozenset({DecisionStatus.PROVISIONAL, DecisionStatus.INCONCLUSIVE}),
    DecisionStatus.PROVISIONAL: frozenset(
        {DecisionStatus.CONFIRMED, DecisionStatus.REJECTED, DecisionStatus.INCONCLUSIVE}
    ),
    DecisionStatus.CONFIRMED: frozenset(),
    DecisionStatus.REJECTED: frozenset(),
    DecisionStatus.INCONCLUSIVE: frozenset(),
}


class Reason(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: ReasonCode
    evidence_ref: str | None = None


class Finding(BaseModel):
    """Independent, explainable evidence item (layer + provenance + confidence)."""

    model_config = ConfigDict(frozen=True)

    code: ReasonCode
    layer: str
    severity: str = "suspicious"
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ref: str | None = None
    explanation: str
    provenance: str = "derived"
    rule_version: str | None = None


class DecisionRecord(BaseModel):
    """Stable contract returned by /api/v1/checks and stored for replay."""

    model_config = ConfigDict(extra="forbid")

    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    artifact_hash: str | None = Field(default=None, pattern=r"^sha256:[a-f0-9]{64}$")
    status: DecisionStatus = DecisionStatus.PENDING
    risk_band: RiskBand = RiskBand.UNKNOWN
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    reasons: list[Reason] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    threat_classifications: list[ThreatClassification] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    recommended_next_step: str | None = None
    limits: list[str] = Field(default_factory=list)
    pending_jobs: list[str] = Field(default_factory=list)
    ruleset_version: str
    model_version: str
    policy_version: str
    feature_snapshot_hash: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def _check_invariants(self) -> DecisionRecord:
        if self.status is DecisionStatus.PENDING:
            if self.risk_band is not RiskBand.UNKNOWN:
                raise ValueError("pending decisions must have risk_band=unknown")
            if self.confidence is not None:
                raise ValueError("pending decisions must not carry confidence")
        if self.status is DecisionStatus.PROVISIONAL and self.risk_band is RiskBand.UNKNOWN:
            raise ValueError("provisional decisions require a risk_band")
        if self.status in TERMINAL_STATUSES and self.pending_jobs:
            raise ValueError("terminal decisions cannot have pending_jobs")
        return self


def transition(
    record: DecisionRecord,
    new_status: DecisionStatus,
    *,
    risk_band: RiskBand | None = None,
    confidence: float | None = None,
    reasons: list[Reason] | None = None,
    findings: list[Finding] | None = None,
    recommended_next_step: str | None = None,
    limits: list[str] | None = None,
    pending_jobs: list[str] | None = None,
) -> DecisionRecord:
    """Return an updated copy, rejecting illegal lifecycle moves."""
    if new_status not in ALLOWED_TRANSITIONS[record.status]:
        raise ValueError(f"illegal transition {record.status.value} -> {new_status.value}")
    data: dict[str, Any] = record.model_dump()
    data["status"] = new_status
    data["updated_at"] = datetime.now(UTC)
    if risk_band is not None:
        data["risk_band"] = risk_band
    if confidence is not None:
        data["confidence"] = confidence
    if reasons is not None:
        data["reasons"] = reasons
    if findings is not None:
        data["findings"] = findings
    if recommended_next_step is not None:
        data["recommended_next_step"] = recommended_next_step
    if limits is not None:
        data["limits"] = limits
    if pending_jobs is not None:
        data["pending_jobs"] = pending_jobs
    if new_status in TERMINAL_STATUSES and pending_jobs is None:
        data["pending_jobs"] = []
    if new_status is DecisionStatus.INCONCLUSIVE:
        if risk_band is None:
            data["risk_band"] = record.risk_band
        if reasons is None and not data["reasons"]:
            data["reasons"] = [Reason(code=ReasonCode.INSUFFICIENT_EVIDENCE)]
    return DecisionRecord.model_validate(data)


__all__ = [
    "ALLOWED_TRANSITIONS",
    "DecisionRecord",
    "DecisionStatus",
    "Reason",
    "ReasonCode",
    "RiskBand",
    "TERMINAL_STATUSES",
    "transition",
]
