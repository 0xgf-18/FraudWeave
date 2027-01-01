"""Prototype test suite: torch runner + adapter contract, without Gradio installed.

Verifies what can be verified locally. Anything that needs a live ZeroGPU Space is
reported as skipped with the exact reason, never as a pass.
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hf_space"))

from zerogpu import detector as torch_detector  # noqa: E402

ONNX_WEIGHTS = ROOT / "hf_space" / "models"
TORCH_WEIGHTS = ROOT / "hf_space" / "zerogpu" / "weights"
SPACE_URL = os.environ.get("FRAUDWEAVE_SPACE_URL", "").strip()


def receipt_png() -> bytes:
    img = Image.new("RGB", (320, 180), "white")
    draw = ImageDraw.Draw(img)
    draw.text((12, 12), "Payment Receipt Amount 2500 TXN 123456", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def weights() -> dict:
    return torch_detector.load(TORCH_WEIGHTS)


def test_health_constant():
    assert torch_detector.AI_THRESHOLD == 0.65
    assert torch_detector.HUMAN_THRESHOLD == 0.35


def test_load_reports_state_honestly(weights: dict):
    if not TORCH_WEIGHTS.joinpath("model.safetensors").is_file():
        assert weights["loaded"] is False
        assert weights["reason"] == "weights_not_installed"
    else:
        assert weights["loaded"] is True
        assert weights["device"] in {"cpu", "cuda"}


@pytest.mark.skipif(
    not TORCH_WEIGHTS.joinpath("model.safetensors").is_file(),
    reason="torch weights not downloaded on this host",
)
def test_torch_inference_on_receipt(tmp_path: Path, weights: dict):
    path = tmp_path / "receipt.png"
    path.write_bytes(receipt_png())
    out = torch_detector.predict(path, include_tiles=True)
    assert out["available"] is True
    assert out["status"] == "ok"
    assert 0.0 <= out["ai_generated_probability"] <= 1.0
    assert out["classification"] in {
        "ai_generated_likely",
        "human_or_non_ai_likely",
        "inconclusive",
    }
    assert out["tiles"]["grid_shape"] == [3, 3]
    assert len(out["tiles"]["predictions"]) == 9


def test_corrupt_image_is_refused_not_scored(tmp_path: Path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\nnot really a png")
    out = torch_detector.predict(path)
    assert out["available"] is False
    assert out["ai_generated_probability"] is None
    assert out["reason"] in {"invalid_or_unsafe_image", "weights_not_installed"}


@pytest.mark.skipif(
    not ONNX_WEIGHTS.joinpath(
        "ai_image/tamarillo-ai-image-forensics-guard-small/model.onnx"
    ).is_file(),
    reason="ONNX weights not present on this host",
)
def test_parity_script_runs(tmp_path: Path):
    import subprocess

    out = tmp_path / "parity.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "verify_torch_onnx_parity.py"),
            "--limit",
            "1",
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        timeout=900,
    )
    assert out.is_file(), proc.stdout + proc.stderr
    if not TORCH_WEIGHTS.joinpath("model.safetensors").is_file():
        assert proc.returncode == 1
        assert "torch_runner_unavailable" in out.read_text(encoding="utf-8")


@pytest.mark.skipif(
    not SPACE_URL,
    reason="FRAUDWEAVE_SPACE_URL not set: no hosted Space to verify against",
)
def test_remote_space_health():
    import requests

    resp = requests.get(f"{SPACE_URL}/gradio_api/info", timeout=60)
    assert resp.status_code == 200


@pytest.mark.skipif(
    not SPACE_URL,
    reason="FRAUDWEAVE_SPACE_URL not set: no hosted Space to verify against",
)
def test_remote_space_analyze():
    import requests

    resp = requests.post(
        f"{SPACE_URL}/gradio_api/call/analyze",
        data={"data": '["", true]'},
        files={"image": ("receipt.png", receipt_png(), "image/png")},
        timeout=240,
    )
    assert resp.status_code in {200, 422}
