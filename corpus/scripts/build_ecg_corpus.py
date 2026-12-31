"""Build and freeze the dedicated Phase 3 ECG synthetic evaluation corpus."""

from __future__ import annotations
import hashlib, json
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "corpus" / "phase3_ecg"
OUT.mkdir(parents=True, exist_ok=True)


def day(n: int) -> str:
    return (datetime(2026, 12, 31, tzinfo=UTC) - timedelta(days=n)).isoformat()


def obs(oid, source, **kw):
    age = kw.pop("age", 1)
    d = {
        "obs_id": oid,
        "source_id": source,
        "observed_at": day(age),
        "classifications": [
            {
                "category": kw.pop("category", "credential_harvesting"),
                "confidence": 0.86,
            }
        ],
        "findings": [{"code": "website_credential_harvesting", "confidence": 0.86}],
        "confidence": "high",
    }
    d.update(kw)
    return d


def sc(
    id,
    title,
    observations,
    groups,
    assessments,
    *,
    activity=None,
    dedup=None,
    withdraw=False,
):
    return {
        "id": id,
        "title": title,
        "observations": observations,
        "expected_groups": groups,
        "expected_assessments": assessments,
        "expected_activity": activity or {},
        "expected_dedup": dedup or {},
        "withdraw": withdraw,
    }


URL_A = "https://secure-login.example/verify"
URL_C = "https://prize-verify.example/otp"
URL_D = "https://unseen-campaign.example/login"
BD = "202500000000000000000001"
DEV = [
    sc(
        "dev_connected_url",
        "same destination across messages",
        [
            obs("d1", "src-a", url=URL_A, template="tp-1"),
            obs("d2", "src-b", url=URL_A, template="tp-2"),
        ],
        [["d1", "d2"]],
        ["strongly_suspicious_campaign"],
        dedup={"evidence": 2, "groups": 2},
    ),
    sc(
        "dev_template_only",
        "reused template with different destinations",
        [
            obs("d3", "src-c", url="https://one.example/a", template="tpl-shared"),
            obs("d4", "src-d", url="https://two.example/b", template="tpl-shared"),
        ],
        [["d3", "d4"]],
        ["possible_relationship"],
    ),
    sc(
        "dev_shared_hosting",
        "unrelated sites on shared hosting",
        [
            obs(
                "d5",
                "src-e",
                url="https://alpha.shared-host.example/a",
                hosting="same-provider",
            ),
            obs(
                "d6",
                "src-f",
                url="https://beta.shared-host.example/b",
                hosting="same-provider",
            ),
        ],
        [["d5"], ["d6"]],
        [],
    ),
    sc(
        "dev_verified_payment",
        "different domains same verified payment",
        [
            obs(
                "d7",
                "src-g",
                domain="drop-one.example",
                payment=BD,
                verified=True,
                template="tpl-x",
            ),
            obs(
                "d8",
                "src-h",
                domain="drop-two.example",
                payment=BD,
                verified=True,
                template="tpl-x",
            ),
        ],
        [["d7", "d8"]],
        ["confirmed_malicious_infrastructure"],
        dedup={"evidence": 2, "groups": 2},
    ),
    sc(
        "dev_poison_unverified",
        "unverified community reports quarantined",
        [
            obs(
                "d9",
                "src-i",
                domain="poison.example",
                verification="community_unverified",
            ),
            obs(
                "d10",
                "src-j",
                domain="poison.example",
                verification="community_unverified",
            ),
        ],
        [["d9"], ["d10"]],
        [],
    ),
    sc(
        "dev_duplicate_evidence",
        "replayed duplicate observation",
        [obs("d11", "src-dup", url=URL_A), obs("d11", "src-dup", url=URL_A)],
        [["d11"]],
        [],
        dedup={"evidence": 1, "groups": 1},
    ),
]
LOCKED = [
    sc(
        "lock_unseen_connected",
        "previously unseen three-message campaign",
        [
            obs("l1", "l-src-a", url=URL_D, template="new-t1"),
            obs("l2", "l-src-b", url=URL_D, template="new-t2"),
            obs("l3", "l-src-c", url=URL_D, template="new-t3"),
        ],
        [["l1", "l2", "l3"]],
        ["strongly_suspicious_campaign"],
        dedup={"evidence": 3, "groups": 3},
    ),
    sc(
        "lock_verified_multi_domain",
        "two domains same verified payment campaign",
        [
            obs("l4", "l-src-d", domain="camp-a.example", payment=BD, verified=True),
            obs("l5", "l-src-e", domain="camp-b.example", payment=BD, verified=True),
        ],
        [["l4", "l5"]],
        ["confirmed_malicious_infrastructure"],
    ),
    sc(
        "lock_verified_phone_only",
        "shared phone alone is weak",
        [
            obs(
                "l6",
                "l-src-f",
                domain="ph-a.example",
                phone="+923001112222",
                verified=True,
            ),
            obs(
                "l7",
                "l-src-g",
                domain="ph-b.example",
                phone="+923001112222",
                verified=True,
            ),
        ],
        [["l6", "l7"]],
        ["possible_relationship"],
    ),
    sc(
        "lock_template_reuse",
        "template reuse across different destinations",
        [
            obs(
                "l8",
                "l-src-h",
                url="https://tpl-a.example/x",
                template="shared-tpl-lock",
            ),
            obs(
                "l9",
                "l-src-i",
                url="https://tpl-b.example/y",
                template="shared-tpl-lock",
            ),
        ],
        [["l8", "l9"]],
        ["possible_relationship"],
    ),
    sc(
        "lock_shared_hosting_false",
        "unrelated shared hosting must not connect",
        [
            obs(
                "l10",
                "l-src-j",
                url="https://gamma.hosting.example/a",
                hosting="same-ip",
            ),
            obs(
                "l11",
                "l-src-k",
                url="https://delta.hosting.example/b",
                hosting="same-ip",
            ),
        ],
        [["l10"], ["l11"]],
        [],
    ),
    sc(
        "lock_poison_reports",
        "unverified poisoned reports ignored",
        [
            obs(
                "l12",
                "l-src-l",
                domain="poison-lock.example",
                verification="community_unverified",
            ),
            obs(
                "l13",
                "l-src-m",
                domain="poison-lock.example",
                verification="community_unverified",
            ),
        ],
        [["l12"], ["l13"]],
        [],
    ),
    sc(
        "lock_conflicting_reports",
        "verified report plus conflicting unverified report",
        [
            obs("l14", "l-src-n", domain="conflict.example", verified=True),
            obs(
                "l15",
                "l-src-o",
                domain="conflict.example",
                verification="community_unverified",
            ),
        ],
        [["l14"], ["l15"]],
        ["insufficient_evidence"],
    ),
    sc(
        "lock_temporal_ended",
        "old campaign evidence decays to ended",
        [
            obs("l16", "l-src-p", url="https://old-campaign.example/x", age=120),
            obs("l17", "l-src-q", url="https://old-campaign.example/x", age=120),
        ],
        [["l16", "l17"]],
        ["strongly_suspicious_campaign"],
        activity={"default": "ended"},
    ),
    sc(
        "lock_withdrawn",
        "withdrawn indicators retire campaign",
        [
            obs("l18", "l-src-r", url="https://withdraw.example/x"),
            obs("l19", "l-src-s", url="https://withdraw.example/x"),
        ],
        [["l18", "l19"]],
        [],
        withdraw=True,
    ),
    sc(
        "lock_duplicate_replay",
        "repeated replay of same evidence is deduplicated",
        [
            obs("l20", "l-src-dup", url="https://dup.example/x"),
            obs("l20", "l-src-dup", url="https://dup.example/x"),
        ],
        [["l20"]],
        [],
        dedup={"evidence": 1, "groups": 1},
    ),
]


def write_set(name: str, rows: list[dict]) -> str:
    path = OUT / f"{name}.jsonl"
    path.write_text(
        "\n".join(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows)
        + "\n",
        encoding="utf-8",
    )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    # Controlled fixtures are authored first; locked manifest is frozen before scoring.
    d_hash = write_set("dev", DEV)
    l_hash = write_set("locked", LOCKED)
    lock = {
        "schema": "phase3-ecg-eval-lock-1",
        "locked_file_sha256": l_hash,
        "locked_rows_sha256": hashlib.sha256(
            "\n".join(
                json.dumps(r, sort_keys=True, separators=(",", ":")) for r in LOCKED
            ).encode()
        ).hexdigest(),
        "locked_count": len(LOCKED),
        "dev_count": len(DEV),
        "dev_file_sha256": d_hash,
        "frozen_before_scoring": True,
        "unrelated_to": ["corpus/w18", "corpus/w20", "corpus/w21", "corpus/w22"],
    }
    (OUT / "locked_eval.sha256.json").write_text(
        json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(lock, indent=2))


if __name__ == "__main__":
    main()
# END_B4
