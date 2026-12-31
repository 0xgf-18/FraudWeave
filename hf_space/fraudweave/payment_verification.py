"""Modular payment-authenticity adapter (Phase 4).

OCR text and a convincing receipt are never payment proof. The default adapter
returns ``not_verified`` until an authorized banking/payment provider integration
is explicitly configured and returns a matching provider-side record.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol


class PaymentVerificationStatus(StrEnum):
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"
    NOT_VERIFIED = "not_verified"


@dataclass(frozen=True)
class PaymentClaim:
    transaction_id: str | None = None
    amount: str | None = None
    currency: str | None = None
    sender: str | None = None
    recipient: str | None = None
    reference: str | None = None
    provider: str | None = None


@dataclass(frozen=True)
class PaymentVerificationResult:
    status: PaymentVerificationStatus
    provider: str
    explanation: str
    checked_at: str
    transaction_id: str | None = None
    evidence_ref: str = "payment:not_verified"
    confidence: str = "low"
    screenshot_appearance_used: bool = False
    requires_authorized_provider: bool = True
    provider_reference: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "provider": self.provider,
            "explanation": self.explanation,
            "checked_at": self.checked_at,
            "transaction_id": self.transaction_id,
            "evidence_ref": self.evidence_ref,
            "confidence": self.confidence,
            "screenshot_appearance_used": self.screenshot_appearance_used,
            "requires_authorized_provider": self.requires_authorized_provider,
            "provider_reference": self.provider_reference,
            "details": self.details,
        }


class PaymentVerificationAdapter(Protocol):
    name: str

    async def verify(self, claim: PaymentClaim) -> PaymentVerificationResult: ...


class NotConfiguredPaymentAdapter:
    """Default adapter: no authorized provider, therefore never verified."""

    name = "not_configured"

    async def verify(self, claim: PaymentClaim) -> PaymentVerificationResult:
        return PaymentVerificationResult(
            status=PaymentVerificationStatus.NOT_VERIFIED,
            provider=self.name,
            explanation=(
                "No authorized banking/payment-provider integration is configured. "
                "Receipt appearance and OCR fields are not proof of payment."
            ),
            checked_at=datetime.now(UTC).isoformat(),
            transaction_id=claim.transaction_id,
            evidence_ref="payment:not_verified:no_provider",
        )


def default_payment_adapter() -> PaymentVerificationAdapter:
    return NotConfiguredPaymentAdapter()


def normalize_provider_response(
    provider: str,
    provider_status: str,
    claim: PaymentClaim,
    *,
    explanation: str | None = None,
    provider_reference: str | None = None,
    details: dict[str, Any] | None = None,
) -> PaymentVerificationResult:
    """Map an authorized provider response into the fixed result states.

    Providers must supply provider_status as one of verified/mismatch/not_found/
    unavailable; anything else fails closed to not_verified.
    """
    try:
        status = PaymentVerificationStatus(provider_status)
    except ValueError:
        status = PaymentVerificationStatus.NOT_VERIFIED
    if status is PaymentVerificationStatus.VERIFIED and not provider_reference:
        # A verified claim needs a provider-side reference; otherwise fail closed.
        status = PaymentVerificationStatus.NOT_VERIFIED
        explanation = explanation or "Provider returned verified without a provider reference."
    default_text = {
        PaymentVerificationStatus.VERIFIED: "Provider confirmed a matching transaction.",
        PaymentVerificationStatus.MISMATCH: "Provider transaction does not match the claim.",
        PaymentVerificationStatus.NOT_FOUND: "Provider has no record of this transaction.",
        PaymentVerificationStatus.UNAVAILABLE: "Authorized provider is unavailable.",
        PaymentVerificationStatus.NOT_VERIFIED: "Payment verification was not established.",
    }
    confidence = (
        "high"
        if status
        in {
            PaymentVerificationStatus.VERIFIED,
            PaymentVerificationStatus.MISMATCH,
            PaymentVerificationStatus.NOT_FOUND,
        }
        else "low"
    )
    return PaymentVerificationResult(
        status=status,
        provider=provider,
        explanation=explanation or default_text[status],
        checked_at=datetime.now(UTC).isoformat(),
        transaction_id=claim.transaction_id,
        evidence_ref=f"payment:{status.value}:{provider}",
        confidence=confidence,
        provider_reference=provider_reference,
        details=details or {},
    )


async def verify_payment_claim(
    claim: PaymentClaim, adapter: PaymentVerificationAdapter | None = None
) -> PaymentVerificationResult:
    active = adapter or default_payment_adapter()
    try:
        result = await active.verify(claim)
    except Exception:
        return normalize_provider_response(
            getattr(active, "name", "unknown"),
            PaymentVerificationStatus.UNAVAILABLE.value,
            claim,
            explanation="Payment provider adapter failed; payment remains unverified.",
        )
    return result


async def baseline_payment_result(claim: PaymentClaim | None = None) -> dict[str, Any]:
    """Image pipeline default: appearance/OCR never raises payment authenticity."""
    return (await verify_payment_claim(claim or PaymentClaim())).to_dict()


# END_PAY1
