from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.domain.decisions import (
    DecisionRecord,
    DecisionStatus,
    Reason,
    ReasonCode,
    RiskBand,
    transition,
)


def make_record() -> DecisionRecord:
    return DecisionRecord(
        ruleset_version="rules-0.1.0", model_version="none", policy_version="pac-1.0"
    )


def test_new_decision_is_pending_and_unknown() -> None:
    record = make_record()
    assert record.status is DecisionStatus.PENDING
    assert record.risk_band is RiskBand.UNKNOWN
    assert record.confidence is None


def test_provisional_requires_risk_band() -> None:
    with pytest.raises(ValidationError):
        DecisionRecord(
            status=DecisionStatus.PROVISIONAL,
            risk_band=RiskBand.UNKNOWN,
            ruleset_version="r",
            model_version="m",
            policy_version="p",
        )
    okay = DecisionRecord(
        status=DecisionStatus.PROVISIONAL,
        risk_band=RiskBand.SUSPICIOUS,
        ruleset_version="r",
        model_version="m",
        policy_version="p",
    )
    assert okay.pending_jobs == []


def test_pending_cannot_claim_a_risk_band() -> None:
    with pytest.raises(ValidationError):
        DecisionRecord(
            status=DecisionStatus.PENDING,
            risk_band=RiskBand.LOW,
            ruleset_version="r",
            model_version="m",
            policy_version="p",
        )


def test_provisional_then_confirmed_lifecycle() -> None:
    provisional = transition(
        make_record(),
        DecisionStatus.PROVISIONAL,
        risk_band=RiskBand.HIGH,
        confidence=0.82,
        reasons=[Reason(code=ReasonCode.OTP_REQUESTED)],
        pending_jobs=["deep:link"],
    )
    assert provisional.status is DecisionStatus.PROVISIONAL
    confirmed = transition(
        provisional,
        DecisionStatus.CONFIRMED,
        confidence=0.9,
        reasons=[Reason(code=ReasonCode.OTP_REQUESTED), Reason(code=ReasonCode.SHORTENER_CHAIN)],
    )
    assert confirmed.status is DecisionStatus.CONFIRMED
    assert confirmed.pending_jobs == []
    with pytest.raises(ValueError):
        transition(confirmed, DecisionStatus.REJECTED)


def test_terminal_cannot_keep_pending_jobs() -> None:
    provisional = transition(
        make_record(),
        DecisionStatus.PROVISIONAL,
        risk_band=RiskBand.LOW,
        confidence=0.4,
        pending_jobs=["deep:link"],
    )
    with pytest.raises(ValidationError):
        transition(provisional, DecisionStatus.REJECTED, pending_jobs=["deep:link"])


def test_inconclusive_closes_pending_jobs() -> None:
    provisional = transition(
        make_record(),
        DecisionStatus.PROVISIONAL,
        risk_band=RiskBand.SUSPICIOUS,
        confidence=0.3,
        pending_jobs=["deep:screenshot"],
    )
    inconclusive = transition(provisional, DecisionStatus.INCONCLUSIVE)
    assert inconclusive.status is DecisionStatus.INCONCLUSIVE
    assert inconclusive.pending_jobs == []
    assert inconclusive.reasons[0].code is ReasonCode.INSUFFICIENT_EVIDENCE


def test_skip_from_pending_to_confirmed_is_illegal() -> None:
    with pytest.raises(ValueError):
        transition(make_record(), DecisionStatus.CONFIRMED)
