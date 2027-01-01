"""Upload the FraudWeave ZeroGPU Space once hosting is permitted.

Hugging Face rejects Space creation on this account with HTTP 402 until it is
30 days old (ZeroGPU hosting) or 30 days old (Gradio cpu-basic). This script
checks that precondition first, reports the exact refusal if it is still in
force, and never claims a deployment that did not happen.

Usage:
    set HF_TOKEN=hf_...
    python scripts/deploy_hf_zerogpu.py [space-name]
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import requests

SPACE_NAME = sys.argv[1] if len(sys.argv) > 1 else "fraudweave-image-forensics"
ROOT = Path(__file__).resolve().parents[1]
SPACE_DIR = ROOT / "hf_space" / "zerogpu"
PARITY_REPORT = ROOT / "docs" / "hf-zerogpu-parity.json"
MIN_AGE_DAYS = 30

UPLOAD = [
    "app.py",
    "detector.py",
    "adapter.py",
    "requirements.txt",
    "README.md",
    "parity_report.json",
]


def _token() -> str:
    token = os.environ.get("HF_TOKEN", "").strip()
    if token:
        return token
    cached = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "opencode" / "hf_token.txt"
    if cached.is_file():
        return cached.read_text(encoding="utf-8").strip()
    raise SystemExit("HF_TOKEN is required")


def main() -> int:
    token = _token()
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "fraudweave-deploy"}

    who = requests.get("https://huggingface.co/api/whoami-v2", headers=headers, timeout=30)
    who.raise_for_status()
    me = who.json()
    owner = me["name"]
    print(json.dumps({"owner": owner, "isPro": me.get("isPro"), "canPay": me.get("canPay")}))

    overview = requests.get(
        f"https://huggingface.co/api/users/{owner}/overview", headers=headers, timeout=30
    )
    created = None
    if overview.status_code == 200:
        created = overview.json().get("createdAt")
    if created and not me.get("isPro"):
        age = (datetime.now(UTC) - datetime.fromisoformat(created.replace("Z", "+00:00"))).days
        if age < MIN_AGE_DAYS:
            print(
                json.dumps(
                    {
                        "deployed": False,
                        "reason": "account_too_young",
                        "account_age_days": age,
                        "required_days": MIN_AGE_DAYS,
                        "note": (
                            "Hugging Face returns HTTP 402 for Gradio/ZeroGPU Space "
                            "creation until this account is 30 days old, or a "
                            "PRO/community-grant entitlement exists."
                        ),
                    },
                    indent=1,
                )
            )
            return 3

    missing = [name for name in UPLOAD if not (SPACE_DIR / name).is_file()]
    if "parity_report.json" in missing and PARITY_REPORT.is_file():
        (SPACE_DIR / "parity_report.json").write_text(
            PARITY_REPORT.read_text(encoding="utf-8"), encoding="utf-8"
        )
        missing.remove("parity_report.json")
    if missing:
        print(json.dumps({"deployed": False, "reason": "missing_files", "files": missing}))
        return 2

    repo_id = f"{owner}/{SPACE_NAME}"
    check = requests.get(
        f"https://huggingface.co/api/spaces/{repo_id}", headers=headers, timeout=30
    )
    if check.status_code == 404:
        created_resp = requests.post(
            "https://huggingface.co/api/repos/create",
            headers=headers,
            json={
                "name": SPACE_NAME,
                "type": "space",
                "sdk": "gradio",
                "private": False,
                "hardware": "zero-a10g",
            },
            timeout=60,
        )
        if created_resp.status_code >= 300:
            print(
                json.dumps(
                    {
                        "deployed": False,
                        "reason": "create_rejected",
                        "status": created_resp.status_code,
                        "detail": created_resp.text[:400],
                    },
                    indent=1,
                )
            )
            return 1

    from huggingface_hub import HfApi

    api = HfApi(token=token)
    api.upload_folder(
        repo_id=repo_id,
        repo_type="space",
        folder_path=str(SPACE_DIR),
        allow_patterns=UPLOAD,
        commit_message="FraudWeave image forensics: ZeroGPU Gradio Space",
    )
    api.upload_folder(
        repo_id=repo_id,
        repo_type="space",
        folder_path=str(SPACE_DIR),
        allow_patterns=["fraudweave/**"],
        commit_message="FraudWeave image forensics: Phase 4 analysis modules",
    )
    print(
        json.dumps(
            {
                "deployed": True,
                "space": f"https://huggingface.co/spaces/{repo_id}",
                "api_base": f"https://{owner.lower()}-{SPACE_NAME.replace('_', '-')}.hf.space/",
                "next": "verify /gradio_api/info and one /analyze round trip before Android",
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
