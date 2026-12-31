"""Deploy FraudWeave image-forensics Docker Space to Hugging Face.

Requires HF_TOKEN with write access and a Hugging Face account/org that can host
Docker Spaces (free cpu-basic Docker Spaces require a PRO subscription).

Usage:
    set HF_TOKEN=hf_...
    python scripts/deploy_hf_space.py [space-name]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import requests
from huggingface_hub import HfApi

SPACE_NAME = sys.argv[1] if len(sys.argv) > 1 else "fraudweave-image-forensics"
ROOT = Path(__file__).resolve().parents[1] / "hf_space"
MODEL = (
    ROOT
    / "models"
    / "ai_image"
    / "tamarillo-ai-image-forensics-guard-small"
    / "model.onnx"
)


def main() -> int:
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("HF_TOKEN is required")
        return 2
    if not MODEL.is_file():
        print(f"Missing model weights: {MODEL}")
        return 2
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "fraudweave-deploy"}
    who = requests.get("https://huggingface.co/api/whoami-v2", headers=headers, timeout=30)
    who.raise_for_status()
    owner = who.json()["name"]
    repo_id = f"{owner}/{SPACE_NAME}"
    check = requests.get(f"https://huggingface.co/api/spaces/{repo_id}", headers=headers, timeout=30)
    if check.status_code == 404:
        created = requests.post(
            "https://huggingface.co/api/repos/create",
            headers=headers,
            json={"name": SPACE_NAME, "type": "space", "sdk": "docker", "private": False},
            timeout=60,
        )
        if created.status_code >= 300:
            print(f"Create failed: {created.status_code} {created.text[:300]}")
            return 1
    api = HfApi(token=token)
    api.upload_folder(
        repo_id=repo_id,
        repo_type="space",
        folder_path=str(ROOT),
        allow_patterns=[
            "app.py",
            "service.py",
            "requirements.txt",
            "Dockerfile",
            "README.md",
            "fraudweave/**",
        ],
        ignore_patterns=["**/__pycache__/**", "**/*.pyc", "models/**", "test_app.py"],
        commit_message="Add FraudWeave image-forensics service (Docker Space)",
    )
    api.upload_file(
        path_or_fileobj=str(MODEL),
        path_in_repo="models/ai_image/tamarillo-ai-image-forensics-guard-small/model.onnx",
        repo_id=repo_id,
        repo_type="space",
        commit_message="Add verified Tamarillo AI-image detector ONNX weights (Apache-2.0)",
    )
    print(f"Deployed https://huggingface.co/spaces/{repo_id}")
    print(f"API base: https://{owner.lower()}-{SPACE_NAME}.hf.space/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
