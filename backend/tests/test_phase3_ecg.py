from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import make_client

REVIEWER_KEY = "reviewer-secret-key-0123456789abcdef"
REVIEWER = {"X-Reviewer-Key": REVIEWER_KEY}


def _client(tmp_path: Path) -> TestClient:
    return make_client(tmp_path, reviewer_keys=json.dumps({"rev-1": REVIEWER_KEY}))


def _device(client: TestClient) -> dict[str, str]:
    r = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _check_url(
    client: TestClient,
    headers: dict[str, str],
    url: str = "https://secure-login-verify.example/account",
) -> dict:
    r = client.post(
        "/api/v1/checks",
        headers=headers,
        json={
            "kind": "message",
            "text": f"URGENT! Your bank account block ho jayega. Share OTP now at {url}",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_correlated_checks_produce_explainable_campaign_without_double_counting(
    tmp_path: Path,
) -> None:
    with _client(tmp_path) as client:
        a = _device(client)
        first = _check_url(client, a)
        second = _check_url(client, a)
        assert first["decision_id"] != second["decision_id"]
        rec = client.post("/api/v1/ecg/campaigns/recompute", headers=a)
        assert rec.status_code == 200, rec.text
        body = rec.json()
        assert body["campaign_count"] >= 1
        cid = body["campaigns"][0]["campaign_id"]
        report = client.get(f"/api/v1/ecg/campaigns/{cid}", headers=a)
        assert report.status_code == 200, report.text
        rep = report.json()
        assert rep["independent_report_count"] == 2
        assert rep["independent_group_count"] == 2
        assert rep["correlated_signal_count"] > rep["independent_group_count"]
        assert rep["deduplicated_finding_count"] >= 1
        assert rep["attribution_status"] == "not_assigned"
        assert "is not proof of criminal identity" in rep["attribution_note"]
        assert rep["explanation"] and rep["known_relationships"] and rep["uncertainty"]
        assert rep["ruleset_version"] == "ecg-1.0.0"
        graph = client.get("/api/v1/ecg/graph", headers=a).json()
        assert graph["node_count"] > 0 and graph["edge_count"] > 0
        edge = graph["edges"][0]
        assert {
            "evidence_ref",
            "provenance",
            "observed_at",
            "edge_type",
            "confidence",
            "rule_version",
            "independence_group",
        } <= set(edge)
        other = _device(client)
        assert client.get(f"/api/v1/ecg/campaigns/{cid}", headers=other).status_code == 404
        assert client.get("/api/v1/ecg/graph", headers=other).json()["edge_count"] == 0
        assert client.get("/api/v1/ecg/graph", headers={}).status_code == 401
        assert client.get("/api/v1/security/ecg/submissions", headers=a).status_code == 403


def test_community_reports_quarantined_until_reviewer_verification_and_revocation_recomputes(
    tmp_path: Path,
) -> None:
    with _client(tmp_path) as client:
        a, b = _device(client), _device(client)
        payload = {
            "report_kind": "scam_report",
            "indicators": [
                {"kind": "domain", "value": "scam-pay.example"},
                {"kind": "phone", "value": "+92 300 1234567"},
                {"kind": "payment", "value": "0x1234567890abcdef1234567890abcdef12345678"},
            ],
        }
        s1 = client.post("/api/v1/ecg/submissions", headers=a, json=payload)
        assert s1.status_code == 201, s1.text
        s1 = s1.json()
        assert s1["status"] == "unverified"
        assert "+923001234567" not in json.dumps(s1)
        s2 = client.post("/api/v1/ecg/submissions", headers=b, json=payload).json()
        assert (
            client.post("/api/v1/security/ecg/campaigns/recompute", headers=REVIEWER).json()[
                "campaign_count"
            ]
            == 0
        )
        # Poison/unverified report never enters global graph.
        assert client.get("/api/v1/ecg/graph?scope=global", headers=a).json()["edge_count"] == 0
        listed = client.get("/api/v1/security/ecg/submissions", headers=REVIEWER)
        assert listed.status_code == 200 and len(listed.json()) == 2
        v1 = client.post(
            f"/api/v1/security/ecg/submissions/{s1['id']}/verify",
            headers=REVIEWER,
            json={"confirm": True, "notes": "verified 1"},
        )
        assert v1.status_code == 200 and v1.json()["status"] == "verified"
        v2 = client.post(
            f"/api/v1/security/ecg/submissions/{s2['id']}/verify",
            headers=REVIEWER,
            json={"confirm": True, "notes": "verified 2"},
        )
        assert v2.status_code == 200
        rec = client.post("/api/v1/security/ecg/campaigns/recompute", headers=REVIEWER).json()
        assert rec["campaign_count"] == 1, rec
        cid = rec["campaigns"][0]["campaign_id"]
        report = client.get(f"/api/v1/ecg/campaigns/{cid}", headers=a).json()
        assert report["assessment"] == "confirmed_malicious_infrastructure"
        assert report["confidence"] == "high" and report["independent_report_count"] == 2
        assert all(v == "verified" for v in report["indicator_verification"].values())
        assert report["attribution_status"] == "not_assigned"
        # Device cannot call reviewer routes; reviewer cannot call device routes.
        assert (
            client.post(
                f"/api/v1/security/ecg/submissions/{s2['id']}/verify",
                headers=b,
                json={"confirm": True},
            ).status_code
            == 403
        )
        assert client.get("/api/v1/ecg/campaigns", headers=REVIEWER).status_code == 403
        # Reviewer withdrawal recomputes and retires campaign.
        ev_id = report["evidence_ids"][0]
        w = client.post(
            f"/api/v1/security/ecg/evidence/{ev_id}/status",
            headers=REVIEWER,
            json={"status": "withdrawn", "reason": "superseded"},
        )
        assert w.status_code == 200 and w.json()["recalculated"] is True
        assert (
            client.get(
                "/api/v1/security/ecg/campaigns/recompute"
                if False
                else "/api/v1/security/ecg/submissions?status=verified",
                headers=REVIEWER,
            ).status_code
            == 200
        )
        assert client.get("/api/v1/ecg/campaigns", headers=a).json() == [] or all(
            c["campaign_id"] != cid for c in client.get("/api/v1/ecg/campaigns", headers=a).json()
        )


def test_tenant_evidence_withdrawal_recomputes_and_preserves_source_records(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        a, other = _device(client), _device(client)
        first = _check_url(client, a)
        second = _check_url(client, a, "https://secure-login-verify.example/other")
        rec = client.post("/api/v1/ecg/campaigns/recompute", headers=a).json()
        cid = rec["campaigns"][0]["campaign_id"]
        report = client.get(f"/api/v1/ecg/campaigns/{cid}", headers=a).json()
        assert len(report["evidence_ids"]) == 2
        ev = report["evidence_ids"][0]
        assert client.post(f"/api/v1/ecg/evidence/{ev}/withdraw", headers=other).status_code == 404
        w = client.post(f"/api/v1/ecg/evidence/{ev}/withdraw", headers=a)
        assert w.status_code == 200 and w.json()["status"] == "withdrawn"
        assert client.get("/api/v1/ecg/campaigns", headers=a).json() == []
        assert client.get(f"/api/v1/checks/{first['decision_id']}", headers=a).status_code == 200
        assert client.get(f"/api/v1/checks/{second['decision_id']}", headers=a).status_code == 200
        assert client.get("/api/v1/audit/verify", headers=a).json()["ok"] is True
        rejected = client.post(
            "/api/v1/ecg/submissions",
            headers=other,
            json={"indicators": [{"kind": "domain", "value": "reject-me.example"}]},
        ).json()
        r = client.post(
            f"/api/v1/security/ecg/submissions/{rejected['id']}/verify",
            headers=REVIEWER,
            json={"confirm": False, "notes": "unsubstantiated"},
        )
        assert r.json()["status"] == "rejected"
        assert client.get("/api/v1/ecg/graph?scope=global", headers=a).json()["edge_count"] == 0
        assert client.get("/api/v1/ecg/submissions/not-a-uuid", headers=a).status_code == 422
        bad = client.post(
            "/api/v1/ecg/submissions",
            headers=a,
            json={"indicators": [{"kind": "url", "value": "ftp://not-allowed"}]},
        )
        assert bad.status_code == 422
        sub = client.post(
            "/api/v1/ecg/submissions",
            headers=a,
            json={"indicators": [{"kind": "domain", "value": "private.example"}]},
        ).json()
        assert client.get(f"/api/v1/ecg/submissions/{sub['id']}", headers=a).status_code == 200
        assert client.get(f"/api/v1/ecg/submissions/{sub['id']}", headers=other).status_code == 404
        assert (
            client.post(
                f"/api/v1/ecg/submissions/{sub['id']}/verify", headers=a, json={"confirm": True}
            ).status_code
            == 404
        )
        assert client.get("/api/v1/ecg/graph?depth=9", headers=a).status_code == 422
        assert client.post("/api/v1/security/ecg/expire?days=90", headers=a).status_code == 403
        exp = client.post("/api/v1/security/ecg/expire?days=90", headers=REVIEWER)
        assert exp.status_code == 200 and "expired_evidence" in exp.json()


# E4
