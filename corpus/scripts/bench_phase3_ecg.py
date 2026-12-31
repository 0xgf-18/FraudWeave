"""Phase 3 ECG performance/memory benchmark (SQLite; PostgreSQL uses same indexed queries)."""

from __future__ import annotations
import asyncio, json, statistics, sys, tempfile, time, tracemalloc
from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.db.base import Base
from app.db.models import ECGEdge, ECGNode
from app.domain.ecg import EdgeType, NodeType
from app.services.ecg_campaigns import correlate_scope
from app.services.ecg_graph import add_edge, add_evidence, upsert_node, h

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "corpus" / "phase3_ecg" / "reports"
NOW = datetime(2026, 12, 31, tzinfo=UTC)
CAMPAIGNS = 55
OBS_PER = 3


async def build(factory) -> tuple[int, int]:
    async with factory() as db:
        for c in range(CAMPAIGNS):
            url = f"https://bench-{c}.example/login"
            dom = f"bench-{c}.example"
            tpl = f"tpl-{c}"
            for j in range(OBS_PER):
                obs = NOW - timedelta(days=1 + j)
                ev = await add_evidence(
                    db,
                    "bench",
                    source_kind="bench",
                    source_id=f"c{c}-o{j}",
                    detector="bench",
                    rule_version="bench-1",
                    evidence_ref=f"bench:{c}:{j}",
                    payload={
                        "classifications": [
                            {"category": "credential_harvesting", "confidence": 0.86}
                        ],
                        "findings": [
                            {
                                "code": "website_credential_harvesting",
                                "confidence": 0.86,
                            }
                        ],
                    },
                    observed_at=obs,
                    confidence="high",
                )
                msg = await upsert_node(
                    db,
                    "bench",
                    NodeType.MESSAGE,
                    f"m{c}-{j}",
                    label=f"msg:c{c}-{j}",
                    observed_at=obs,
                )
                u = await upsert_node(
                    db, "bench", NodeType.URL, url, label=url, observed_at=obs
                )
                d = await upsert_node(
                    db, "bench", NodeType.DOMAIN, dom, label=dom, observed_at=obs
                )
                t = await upsert_node(
                    db,
                    "bench",
                    NodeType.MESSAGE_TEMPLATE,
                    tpl,
                    label="template:" + h(tpl)[:12],
                    observed_at=obs,
                )
                await add_edge(
                    db,
                    "bench",
                    msg,
                    u,
                    EdgeType.MESSAGE_CONTAINS_URL,
                    ev,
                    observed_at=obs,
                )
                await add_edge(
                    db, "bench", u, d, EdgeType.URL_TARGETS_DOMAIN, ev, observed_at=obs
                )
                await add_edge(
                    db,
                    "bench",
                    msg,
                    t,
                    EdgeType.MESSAGE_MATCHES_TEMPLATE,
                    ev,
                    observed_at=obs,
                )
        await db.commit()
        nodes = len(
            list(
                await db.scalars(select(ECGNode.id).where(ECGNode.scope_key == "bench"))
            )
        )
        edges = len(
            list(
                await db.scalars(select(ECGEdge.id).where(ECGEdge.scope_key == "bench"))
            )
        )
        return nodes, edges


async def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="ecg-bench-")) / "bench.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp.as_posix()}", poolclass=NullPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    tracemalloc.start()
    nodes, edges = await build(factory)
    async with factory() as db:
        await db.commit()
    read_times, persist_times = [], []
    reports = 0
    for _ in range(4):
        async with factory() as db:
            t0 = time.perf_counter()
            reports = len(
                await correlate_scope(
                    db, "bench", now=NOW, max_nodes=500, persist=False
                )
            )
            read_times.append((time.perf_counter() - t0) * 1000)
    for _ in range(1):
        async with factory() as db:
            t0 = time.perf_counter()
            reports = len(
                await correlate_scope(db, "bench", now=NOW, max_nodes=500, persist=True)
            )
            await db.commit()
            persist_times.append((time.perf_counter() - t0) * 1000)
    query_times = []
    for _ in range(10):
        async with factory() as db:
            t0 = time.perf_counter()
            rows = list(
                await db.scalars(
                    select(ECGEdge)
                    .where(ECGEdge.scope_key == "bench", ECGEdge.status == "active")
                    .order_by(ECGEdge.observed_at.asc())
                    .limit(5000)
                )
            )
            ids = {e.src_node_id for e in rows} | {e.dst_node_id for e in rows}
            _ = (
                list(
                    await db.scalars(
                        select(ECGNode).where(
                            ECGNode.scope_key == "bench", ECGNode.id.in_(ids)
                        )
                    )
                )
                if ids
                else []
            )
            query_times.append((time.perf_counter() - t0) * 1000)
    peak = tracemalloc.get_traced_memory()[1]
    await engine.dispose()

    def p(v, q):
        s = sorted(v)
        return (
            round(s[min(len(s) - 1, max(0, int(len(s) * q + 0.9999) - 1))], 3)
            if s
            else 0.0
        )

    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "schema": "phase3-ecg-benchmark-1",
        "database": "sqlite+aiosqlite (file)",
        "fixture": {
            "campaigns": CAMPAIGNS,
            "observations_per_campaign": OBS_PER,
            "nodes": nodes,
            "edges": edges,
        },
        "bounded_limits": {
            "max_edges_scanned": 5000,
            "max_nodes_default": 500,
            "graph_query_depth_max": 4,
            "graph_query_limit_max": 500,
        },
        "fusion_read_only_ms": {"p50": p(read_times, 0.5), "p95": p(read_times, 0.95)},
        "fusion_persist_update_ms": {"p50": p(persist_times, 0.5)},
        "indexed_graph_query_ms": {
            "p50": p(query_times, 0.5),
            "p95": p(query_times, 0.95),
        },
        "campaigns_returned_within_node_cap": reports,
        "peak_traced_bytes": peak,
        "notes": [
            "SQLite file benchmark is a lower-bound sanity check; PostgreSQL timings must be measured on target deployment hardware.",
            "Node cap 500 applies to correlation; higher node counts are intentionally truncated rather than unbounded.",
        ],
    }
    (OUT / "benchmark.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
# END_BENCH2
