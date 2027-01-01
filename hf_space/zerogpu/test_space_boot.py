"""Compile-and-run smoke for the ZeroGPU Space entrypoint without gradio.

Gradio and `spaces` are not installed on the dev host (and there is no hosted
Space), so the Space module is imported against lightweight stubs. That still
exercises everything that can break at boot: module-level weight loading, the
parity gate, the request validation, and the analysis path through the real
Phase 4 modules. Anything that only exists on a ZeroGPU host stays unverified
and is reported as such.
"""

from __future__ import annotations

import io
import sys
import types
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hf_space"))
sys.path.insert(0, str(ROOT / "hf_space" / "zerogpu"))


def _install_stubs() -> None:
    if "spaces" not in sys.modules:
        spaces = types.ModuleType("spaces")

        def GPU(*_args, **_kwargs):  # noqa: N802 - mirrors the HF decorator name
            def wrap(fn):
                return fn

            return wrap

        spaces.GPU = GPU  # type: ignore[attr-defined]
        sys.modules["spaces"] = spaces
    if "gradio" not in sys.modules:
        gradio = types.ModuleType("gradio")

        class _Blocks:
            def __init__(self, *args, **kwargs):
                self.children = []

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def queue(self, *args, **kwargs):
                return self

            def launch(self, *args, **kwargs):
                return None

        class _Node:
            def __init__(self, *args, **kwargs):
                pass

            def click(self, *args, **kwargs):
                return self

        gradio.Blocks = _Blocks
        gradio.Markdown = _Node
        gradio.Row = _Blocks
        gradio.Column = _Blocks
        gradio.File = _Node
        gradio.Checkbox = _Node
        gradio.Button = _Node
        gradio.JSON = _Node
        sys.modules["gradio"] = gradio


_install_stubs()

import app as space_app  # noqa: E402

WEIGHTS = ROOT / "hf_space" / "zerogpu" / "weights"


def png(width: int = 320, height: int = 180) -> bytes:
    img = Image.new("RGB", (width, height), "white")
    ImageDraw.Draw(img).text((12, 12), "Amount 2500 TXN 123456", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_module_imports_and_boots():
    assert space_app.SERVICE_VERSION.endswith("zerogpu")
    info = space_app.health()
    assert info["status"] in {"ok", "degraded"}
    assert "ai_image_detector" in info["models"]


def test_parity_gate_is_reported_and_honest():
    gate = space_app.health()["models"]["ai_image_detector"]["parity_gate"]
    assert "passed" in gate
    if gate["passed"]:
        assert gate["samples"] >= 100
        assert gate["worst_delta"] <= 0.001
        assert space_app._active_runner() in {"torch", "onnx-cpu"}


def test_runner_never_claims_torch_without_gate(monkeypatch):
    monkeypatch.setattr(space_app, "_GATE", {"passed": False, "reason": "no_parity_evidence"})
    monkeypatch.setattr(space_app, "_TORCH_STATE", {"loaded": True})
    assert space_app._active_runner() == "onnx-cpu"


@pytest.mark.skipif(
    not WEIGHTS.joinpath("model.safetensors").is_file()
    and not (
        ROOT / "hf_space" / "models" / "ai_image" / "tamarillo-ai-image-forensics-guard-small"
    ).joinpath("model.onnx").is_file(),
    reason="no detector weights on this host",
)
def test_full_analysis_payload_contract():
    out = space_app.analyze_payload(png(), "receipt.png", "image/png")
    assert out["schema"] == "fraudweave-image-analysis-1"
    assert out["assessment"]["category"] in {
        "likely_authentic",
        "potentially_manipulated",
        "potentially_ai_generated",
        "inconclusive",
        "analysis_failed",
    }
    assert out["assessment"]["composite_fraud_score"] is None
    assert out["ai_generated_image"]["is_fraud_probability"] is False
    assert out["request_id"]
    assert out["input"]["media_type"] == "image/png"
    assert out["model_information"]["ai_runner"] in {"torch", "onnx-cpu"}
    assert out["payment_verification"]["status"] == "not_verified"


def test_unsupported_extension_is_refused():
    out = space_app.analyze_payload(b"GIF89a", "animation.gif", "image/gif")
    assert out["assessment"]["category"] == "analysis_failed"
    assert out["error"]["code"] == "unsupported_format"


def test_declared_type_mismatch_is_refused():
    out = space_app.analyze_payload(png(), "receipt.png", "image/jpeg")
    assert out["error"]["code"] == "declared_media_mismatch"


def test_corrupt_bytes_are_refused():
    out = space_app.analyze_payload(b"\x89PNG\r\n\x1a\nbroken", "x.png", "image/png")
    assert out["error"]["code"] == "corrupted_image"


def test_empty_upload_is_refused():
    out = space_app.analyze_payload(b"", "x.png", "image/png")
    assert out["error"]["code"] == "empty_file"


def test_oversize_upload_is_refused(monkeypatch):
    monkeypatch.setattr(space_app, "MAX_UPLOAD_BYTES", 1024)
    out = space_app.analyze_payload(png() + b"0" * 8192, "big.png", "image/png")
    assert out["error"]["code"] == "file_too_large"


def test_temp_file_is_deleted_after_request(tmp_path, monkeypatch):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    before = set(tmp_path.rglob("fw_*"))
    space_app.analyze_payload(png(), "receipt.png", "image/png")
    after = set(tmp_path.rglob("fw_*"))
    assert after == before


def test_demo_builds():
    demo = space_app.build_demo()
    assert demo is not None
