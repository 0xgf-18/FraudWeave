import json
from pathlib import Path

from app.domain.checks import CheckKind, CheckRequest
from app.domain.decisions import RiskBand
from app.services.risk_core import evaluate_risk_core

ROOT = Path(__file__).resolve().parents[2]


def _band(text: str):
    return evaluate_risk_core(CheckRequest(kind=CheckKind.MESSAGE, text=text))


def test_word_boundaries_and_negated_safety_context():
    for text in (
        "Your SadaPay OTP is 60322528. Do not share this OTP with anyone, not even bank staff.",
        "I had been hoping i would not have to send you this message about the rent.",
        "Er, hello, things didn't quite go to plan, limping slowly home.",
        "Your parcel is ready at the courier office. Bring your CNIC. No delivery fee is required.",
    ):
        assert _band(text).risk_band not in {RiskBand.SUSPICIOUS, RiskBand.HIGH}, text


def test_actual_otp_theft_control_stays_detected():
    r = _band(
        "Aap ka account band ho jayega, foran OTP 918273 is number par bhejein warna block kar diya jayega."
    )
    assert r.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}


def test_original_lock_digest_preserved():
    lock = json.loads((ROOT / "corpus" / "locked_eval.sha256.json").read_text(encoding="utf-8"))
    assert (
        lock["locked_digest"] == "68b9918390202a870b5650494863e8563071f28d371df05612573c6142d0f07e"
    )
