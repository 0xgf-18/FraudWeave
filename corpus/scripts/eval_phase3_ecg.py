"""Phase 3 ECG evaluation harness (isolated SQLite; no W18-W22 locked data)."""

from __future__ import annotations
import argparse, asyncio, hashlib, json, os, sys, tracemalloc
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool
from app.db.base import Base
from app.db.models import ECGCampaign, ECGEvidence
from app.domain.ecg import EdgeType, NodeType
from app.services.ecg_campaigns import correlate_scope
from app.services.ecg_graph import (
    add_edge,
    add_evidence,
    normalize_payment,
    normalize_phone,
    normalize_url,
    upsert_node,
    h,
)

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "corpus" / "phase3_ecg"
REPORTS = Path(os.environ.get("ECG_REPORT_DIR", str(CORPUS / "reports")))
NOW = datetime(2026, 12, 31, tzinfo=UTC)


def parse_dt(v: str) -> datetime:
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def canon(v) -> str:
    return json.dumps(v, sort_keys=True, separators=(",", ":"))


def digest_rows(rows: list[dict]) -> str:
    return hashlib.sha256("\n".join(canon(r) for r in rows).encode()).hexdigest()


async def ingest_obs(db, obs: dict, scope: str = "eval") -> None:
    source_id = obs["source_id"]
    observed = parse_dt(obs["observed_at"])
    verified = bool(obs.get("verified"))
    ev = await add_evidence(
        db,
        scope,
        source_kind="eval_observation",
        source_id=source_id,
        detector="ecg_eval_fixture",
        rule_version="ecg-corpus-1.0.0",
        evidence_ref=f"eval:{source_id}:{obs['obs_id']}",
        payload={
            "classifications": obs.get("classifications") or [],
            "findings": obs.get("findings") or [],
            "verified_report": verified,
        },
        observed_at=observed,
        confidence=obs.get("confidence", "high"),
        verification=obs.get("verification")
        or ("verified" if verified else "system_derived"),
    )
    if verified:
        primary = await upsert_node(
            db,
            scope,
            NodeType.SCAM_REPORT,
            obs["obs_id"],
            label=f"report:{obs['obs_id']}",
            trust="verified",
            observed_at=observed,
        )
    else:
        primary = await upsert_node(
            db,
            scope,
            NodeType.MESSAGE,
            obs["obs_id"],
            label=f"message:{obs['obs_id']}",
            observed_at=observed,
        )
    if obs.get("url"):
        key, host, _ = normalize_url(obs["url"])
        url = await upsert_node(
            db, scope, NodeType.URL, key, label=key, observed_at=observed
        )
        await add_edge(
            db,
            scope,
            primary,
            url,
            EdgeType.REPORT_DESCRIBES_INDICATOR
            if verified
            else EdgeType.MESSAGE_CONTAINS_URL,
            ev,
            confidence="high",
            observed_at=observed,
        )
        if not verified:
            dom = await upsert_node(
                db, scope, NodeType.DOMAIN, host, label=host, observed_at=observed
            )
            await add_edge(
                db,
                scope,
                url,
                dom,
                EdgeType.URL_TARGETS_DOMAIN,
                ev,
                confidence="medium",
                observed_at=observed,
            )
    if obs.get("domain"):
        dom = await upsert_node(
            db,
            scope,
            NodeType.DOMAIN,
            obs["domain"],
            label=obs["domain"],
            observed_at=observed,
        )
        if verified:
            await add_edge(
                db,
                scope,
                primary,
                dom,
                EdgeType.REPORT_DESCRIBES_INDICATOR,
                ev,
                confidence="high",
                observed_at=observed,
            )
    if obs.get("template"):
        tpl = await upsert_node(
            db,
            scope,
            NodeType.MESSAGE_TEMPLATE,
            obs["template"],
            label="template:" + h(obs["template"])[:12],
            observed_at=observed,
        )
        await add_edge(
            db,
            scope,
            primary,
            tpl,
            EdgeType.MESSAGE_MATCHES_TEMPLATE,
            ev,
            confidence="low",
            observed_at=observed,
        )
    if obs.get("phone"):
        ident, label = normalize_phone(obs["phone"])
        ph = await upsert_node(
            db,
            scope,
            NodeType.PHONE_INDICATOR,
            ident,
            label=label,
            observed_at=observed,
        )
        await add_edge(
            db,
            scope,
            primary,
            ph,
            EdgeType.REPORT_DESCRIBES_INDICATOR
            if verified
            else EdgeType.MESSAGE_REQUESTS_PHONE,
            ev,
            confidence="medium",
            observed_at=observed,
        )
    if obs.get("payment"):
        ident, label = normalize_payment(obs["payment"])
        pay = await upsert_node(
            db,
            scope,
            NodeType.PAYMENT_BENEFICIARY,
            ident,
            label=label,
            observed_at=observed,
        )
        await add_edge(
            db,
            scope,
            primary,
            pay,
            EdgeType.TRANSACTION_REFERENCES_BENEFICIARY
            if verified
            else EdgeType.MESSAGE_REQUESTS_PAYMENT,
            ev,
            confidence="high",
            observed_at=observed,
        )


from app.services.ecg_graph import set_evidence_status
from sqlalchemy import select


def pairs(groups):
    out = set()
    for g in groups:
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                out.add(tuple(sorted((g[i], g[j]))))
    return out


def prf(pred, truth):
    tp, fp, fn = len(pred & truth), len(pred - truth), len(truth - pred)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def ari(expected, predicted):
    from collections import Counter

    ids = sorted(set(expected) | set(predicted))
    n = len(ids)
    if n < 2:
        return 1.0
    cont = Counter((expected.get(i, "x"), predicted.get(i, "x")) for i in ids)
    a = Counter(expected.get(i, "x") for i in ids)
    b = Counter(predicted.get(i, "x") for i in ids)
    c2 = lambda v: v * (v - 1) / 2
    sij, sa, sb = (
        sum(c2(v) for v in cont.values()),
        sum(c2(v) for v in a.values()),
        sum(c2(v) for v in b.values()),
    )
    exp = sa * sb / c2(n) if c2(n) else 0.0
    den = (sa + sb) / 2 - exp
    return round((sij - exp) / den, 4) if den else 1.0


ALLOWED_CONF = {
    "confirmed_malicious_infrastructure": {"high"},
    "strongly_suspicious_campaign": {"high", "medium"},
    "possible_relationship": {"low"},
    "insufficient_evidence": {"low"},
}


def _groups(reports, ev_rows, source_to_obs, observed):
    out, seen = [], set()
    by_id = {str(e.id): e for e in ev_rows}
    for rep in reports:
        g = []
        for eid in rep["evidence_ids"]:
            ev = by_id.get(eid)
            obs = source_to_obs.get(ev.source_id) if ev else None
            if obs and obs not in seen:
                g.append(obs)
                seen.add(obs)
        if g:
            out.append(g)
    for oid in observed:
        if oid not in seen:
            out.append([oid])
    return out


async def run_scenario(factory, sc: dict) -> dict:
    import time

    scope = "eval:" + sc["id"]
    started = time.perf_counter()
    async with factory() as db:
        for obs in sc["observations"]:
            await ingest_obs(db, obs, scope)
        await db.commit()
        ev_rows = list(
            await db.scalars(select(ECGEvidence).where(ECGEvidence.scope_key == scope))
        )
        source_to_obs = {o["source_id"]: o["obs_id"] for o in sc["observations"]}
        before = await correlate_scope(db, scope, now=NOW)
        if sc.get("withdraw"):
            for ev in ev_rows:
                if ev.status == "active":
                    await set_evidence_status(db, scope, str(ev.id), "withdrawn")
            await correlate_scope(db, scope, now=NOW)
            await db.commit()
        after = await correlate_scope(db, scope, now=NOW)
        observed_obs = list(dict.fromkeys(o["obs_id"] for o in sc["observations"]))
        cluster_reports = before if sc.get("withdraw") else after
        pred_map = {}
        for i, rep in enumerate(cluster_reports):
            for eid in rep["evidence_ids"]:
                ev = next((e for e in ev_rows if str(e.id) == eid), None)
                if ev and ev.source_id in source_to_obs:
                    pred_map[source_to_obs[ev.source_id]] = f"c{i}"
        for oid in observed_obs:
            pred_map.setdefault(oid, f"single-{oid}")
        exp_map = {
            oid: f"e{i}" for i, g in enumerate(sc["expected_groups"]) for oid in g
        }
        assessments = sorted({r["assessment"] for r in after})
        activity_ok = True
        exp_activity = sc.get("expected_activity") or {}
        if exp_activity:
            want = exp_activity.get("default")
            activity_ok = (
                all(r["activity_status"] == want for r in after) if after else False
            )
        dedup_ok = None
        if sc.get("expected_dedup"):
            got = {
                "evidence": len(ev_rows),
                "groups": len({e.independence_group for e in ev_rows}),
            }
            dedup_ok = got == sc["expected_dedup"]
        confidence_ok = all(
            r["confidence"] in ALLOWED_CONF.get(r["assessment"], set()) for r in after
        )
        return {
            "id": sc["id"],
            "title": sc["title"],
            "expected_assessments": sorted(sc["expected_assessments"]),
            "observed_assessments": assessments,
            "assessment_ok": assessments == sorted(sc["expected_assessments"]),
            "expected_pairs": pairs(sc["expected_groups"]),
            "predicted_pairs": pairs(
                [
                    list(g)
                    for g in _groups(
                        cluster_reports, ev_rows, source_to_obs, observed_obs
                    )
                ]
            ),
            "expected_map": exp_map,
            "predicted_map": pred_map,
            "activity_ok": activity_ok,
            "dedup_ok": dedup_ok,
            "confidence_ok": confidence_ok,
            "confidence": [r["confidence"] for r in after],
            "reports": [
                {
                    "campaign_id": r.get("campaign_id"),
                    "assessment": r["assessment"],
                    "confidence": r["confidence"],
                    "groups": r["independent_group_count"],
                }
                for r in after
            ],
            "latency_ms": round((time.perf_counter() - started) * 1000, 3),
        }


async def evaluate(rows: list[dict]) -> dict:
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix="ecg-eval-")) / "eval.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp.as_posix()}", poolclass=NullPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    results = []
    for sc in rows:
        results.append(await run_scenario(factory, sc))
    await engine.dispose()
    pred, truth = set(), set()
    for r in results:
        pred |= r["predicted_pairs"]
        truth |= r["expected_pairs"]
    rel = prf(pred, truth)
    aris = [ari(r["expected_map"], r["predicted_map"]) for r in results]
    dedups = [r["dedup_ok"] for r in results if r["dedup_ok"] is not None]
    confs = [r for r in results if r["reports"]]
    lat = sorted(r["latency_ms"] for r in results)
    p95 = lat[max(0, int(len(lat) * 0.95) - 1)] if lat else 0.0
    summary = {
        "scenarios": len(results),
        "assessment_accuracy": round(
            sum(r["assessment_ok"] for r in results) / max(1, len(results)), 4
        ),
        "relationship_precision": rel["precision"],
        "relationship_recall": rel["recall"],
        "relationship_f1": rel["f1"],
        "false_relationship_rate": round(rel["fp"] / max(1, rel["tp"] + rel["fp"]), 4),
        "mean_ari": round(sum(aris) / max(1, len(aris)), 4),
        "dedup_accuracy": round(sum(1 for d in dedups if d) / max(1, len(dedups)), 4),
        "confidence_assessment_alignment": round(
            sum(r["confidence_ok"] for r in confs) / max(1, len(confs)), 4
        ),
        "activity_accuracy": round(
            sum(r["activity_ok"] for r in results) / max(1, len(results)), 4
        ),
        "latency_p50_ms": lat[len(lat) // 2] if lat else 0.0,
        "latency_p95_ms": p95,
        "confidence_levels_are_ordinal": True,
        "calibration_note": "Ordinal bands only; no numeric probability calibration claim.",
        "tracemalloc_peak_bytes": PEAK[0],
    }
    return {
        "schema": "phase3-ecg-eval-report-1",
        "ruleset_version": "ecg-1.0.0",
        "summary": summary,
        "results": [
            {k: (sorted(v) if isinstance(v, set) else v) for k, v in r.items()}
            for r in results
        ],
    }


PEAK = [0]


def load_rows(name: str) -> list[dict]:
    return [
        json.loads(line)
        for line in (CORPUS / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def verify_lock(manifest: dict) -> None:
    raw = (CORPUS / "locked.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["locked_file_sha256"]:
        raise SystemExit("LOCKED ECG CORPUS DIGEST MISMATCH")
    rows = load_rows("locked")
    if (
        hashlib.sha256("\n".join(canon(r) for r in rows).encode()).hexdigest()
        != manifest["locked_rows_sha256"]
    ):
        raise SystemExit("LOCKED ECG ROWS DIGEST MISMATCH")


def write_report(name: str, report: dict) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{name}_static.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (REPORTS / f"{name}_static_summary.json").write_text(
        json.dumps(report["summary"], indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["dev", "locked", "all"], default="all")
    args = ap.parse_args()
    manifest = json.loads(
        (CORPUS / "locked_eval.sha256.json").read_text(encoding="utf-8")
    )
    tracemalloc.start()
    if args.set in {"locked", "all"}:
        verify_lock(manifest)
        rep = asyncio.run(evaluate(load_rows("locked")))
        peak = tracemalloc.get_traced_memory()[1]
        rep["summary"]["tracemalloc_peak_bytes"] = peak
        rep["lock_manifest"] = manifest
        write_report("locked", rep)
        print("LOCKED", json.dumps(rep["summary"], sort_keys=True))
    if args.set in {"dev", "all"}:
        rep = asyncio.run(evaluate(load_rows("dev")))
        peak = tracemalloc.get_traced_memory()[1]
        rep["summary"]["tracemalloc_peak_bytes"] = peak
        write_report("dev", rep)
        print("DEV", json.dumps(rep["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
# END_EVAL5
