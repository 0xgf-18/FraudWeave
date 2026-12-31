"""Application-specific threat taxonomy, independent of dataset labels."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

CLASSIFIER_VERSION = "threat-taxonomy-1.0.0"


class ThreatCategory(StrEnum):
    FINANCIAL_PHISHING = "financial_phishing"
    CREDENTIAL_HARVESTING = "credential_harvesting"
    OTP_HARVESTING = "otp_harvesting"
    BRAND_IMPERSONATION = "brand_impersonation"
    PAYMENT_INVESTMENT_SCAM = "payment_investment_scam"
    MALWARE_DISTRIBUTION = "malware_distribution"
    MALICIOUS_REDIRECT = "malicious_redirect"
    COMPROMISED_WEBSITE = "compromised_website"
    SPAM_SEO = "spam_seo"
    UNWANTED_PROMOTIONAL = "unwanted_promotional"
    BENIGN = "benign"
    UNKNOWN = "unknown"


class ThreatClassification(BaseModel):
    model_config = ConfigDict(frozen=True)
    category: ThreatCategory
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_refs: list[str] = Field(default_factory=list)
    rationale: str
    provenance: str = "derived:taxonomy"
    classifier_version: str = CLASSIFIER_VERSION
    source_label_preserved: bool = True
