"""Bounded classical image-forensics worker (Phase 4).

Signals: JPEG error level analysis (supporting only), residual-noise inconsistency,
copy-move block matching, resampling periodicity, compression blockiness.
Outputs localized region hypotheses with evidence refs and grid masks.
Never classifies resizing/compression/recapture as fraud by itself.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = False
MAX_BYTES = 32 * 1024 * 1024
MAX_DIM = 12_000
MAX_PIXELS = 40_000_000
MAX_REGIONS = 10
ANALYSIS_MAX_SIDE = 1024
GRID = 64


def _load_rgb(path: Path) -> tuple[Image.Image, np.ndarray, dict[str, Any]]:
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("file_missing_or_too_large")
    data = path.read_bytes()
    with Image.open(io.BytesIO(data)) as probe:
        w, h = probe.size
        if w <= 0 or h <= 0 or w > MAX_DIM or h > MAX_DIM or w * h > MAX_PIXELS:
            raise ValueError("image_dimensions_exceed_limit")
        probe.verify()
    full = Image.open(io.BytesIO(data)).convert("RGB")
    orig_w, orig_h = full.size
    scale = min(1.0, ANALYSIS_MAX_SIDE / max(orig_w, orig_h))
    if scale < 1.0:
        work = full.resize(
            (max(1, int(orig_w * scale)), max(1, int(orig_h * scale))), Image.Resampling.BILINEAR
        )
    else:
        work = full
    arr = np.asarray(work, dtype=np.uint8).copy()
    meta = {
        "sha256": hashlib.sha256(data).hexdigest(),
        "original_width": orig_w,
        "original_height": orig_h,
        "analysis_width": arr.shape[1],
        "analysis_height": arr.shape[0],
        "analysis_scale": round(scale, 6),
    }
    return full, arr, meta


def _grid_shape(h: int, w: int, block: int = 16) -> tuple[int, int]:
    return max(1, h // block), max(1, w // block)


def _block_means(arr2d: np.ndarray, block: int = 16) -> np.ndarray:
    gh, gw = _grid_shape(arr2d.shape[0], arr2d.shape[1], block)
    cropped = arr2d[: gh * block, : gw * block]
    return cropped.reshape(gh, block, gw, block).mean(axis=(1, 3))


def _robust_threshold(cells: np.ndarray, mad_k: float = 3.5) -> tuple[float, float, float]:
    med = float(np.median(cells))
    mad = float(np.median(np.abs(cells - med)))
    return med, mad, med + mad_k * max(mad * 1.4826, 1e-6)


def _zscore_map(cells: np.ndarray) -> np.ndarray:
    med, mad, _ = _robust_threshold(cells)
    return (cells - med) / max(mad * 1.4826, 1e-6)


def _anomaly_mask(
    cells: np.ndarray, z: float = 3.5, min_abs: float = 0.0, max_fraction: float = 0.18
) -> np.ndarray:
    med, mad, thr = _robust_threshold(cells, z)
    mask = cells > max(thr, med + min_abs)
    if mask.mean() > max_fraction:
        cutoff = np.percentile(cells, 100 * (1 - max_fraction))
        mask = cells >= cutoff
    return mask


def _ela_signal(full: Image.Image, work: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    buf = io.BytesIO()
    full.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    recomp = Image.open(buf).convert("RGB")
    if recomp.size != full.size:
        recomp = recomp.resize(full.size, Image.Resampling.BILINEAR)
    diff = np.abs(np.asarray(full, dtype=np.int16) - np.asarray(recomp, dtype=np.int16)).max(axis=2)
    diff_img = Image.fromarray(diff.astype(np.uint8))
    if (work.shape[1], work.shape[0]) != diff_img.size:
        diff_img = diff_img.resize((work.shape[1], work.shape[0]), Image.Resampling.BILINEAR)
    ela = np.asarray(diff_img, dtype=np.float32)
    cells = _block_means(ela, 16)
    med, mad, thr = _robust_threshold(cells, 4.0)
    mask = _anomaly_mask(cells, 4.0, min_abs=1.2, max_fraction=0.15)
    info = {
        "role": "supporting_only_never_independent_proof",
        "quality": 90,
        "global_mean": round(float(ela.mean()), 4),
        "global_p99": round(float(np.percentile(ela, 99)), 4),
        "block_median": round(med, 4),
        "block_mad": round(mad, 4),
        "outlier_cells": int(mask.sum()),
    }
    return mask, info


def _noise_signal(work: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    gray = cv2.cvtColor(work, cv2.COLOR_RGB2GRAY).astype(np.float32)
    residual = np.abs(cv2.Laplacian(gray, cv2.CV_32F, ksize=3))
    cells = _block_means(residual, 16)
    mask = _anomaly_mask(cells, 4.5, min_abs=0.8, max_fraction=0.15)
    med, mad, _ = _robust_threshold(cells)
    info = {
        "detector": "laplacian_residual_block_inconsistency",
        "global_mean": round(float(residual.mean()), 4),
        "block_median": round(med, 4),
        "block_mad": round(mad, 4),
        "outlier_cells": int(mask.sum()),
    }
    return mask, info


def _copy_move_signal(
    work: np.ndarray, scale: float
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    gray = cv2.cvtColor(work, cv2.COLOR_RGB2GRAY)
    sw = min(320, gray.shape[1])
    sh = max(1, int(gray.shape[0] * sw / gray.shape[1]))
    small = cv2.resize(gray, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
    block, stride = 16, 8
    buckets: dict[tuple[int, ...], list[tuple[int, int, np.ndarray, float]]] = {}
    blocks_checked = 0
    for y in range(0, sh - block + 1, stride):
        for x in range(0, sw - block + 1, stride):
            patch = small[y : y + block, x : x + block]
            std = float(patch.std())
            if std < 6.0:
                continue
            blocks_checked += 1
            dct = cv2.dct(patch - patch.mean())[:4, :4].flatten()[1:7]
            key = tuple(int(round(float(v) / 6.0)) for v in dct)
            buckets.setdefault(key, []).append((x, y, patch, std))
    pairs: list[dict[str, Any]] = []
    comparisons = 0
    for items in buckets.values():
        if len(items) < 2:
            continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                comparisons += 1
                if comparisons > 12_000 or len(pairs) >= 24:
                    break
                x1, y1, p1, _ = items[i]
                x2, y2, p2, _ = items[j]
                if abs(x1 - x2) < 24 and abs(y1 - y2) < 24:
                    continue
                mad = float(np.mean(np.abs(p1 - p2)))
                if mad <= 3.0:
                    xa, ya, xb, yb = min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)
                    denom = max(1, sw / work.shape[1])
                    pairs.append(
                        {
                            "source_bbox": [
                                int(xa / denom / scale),
                                int(ya / denom / scale),
                                int((xa + block) / denom / scale),
                                int((ya + block) / denom / scale),
                            ],
                            "target_bbox": [
                                int((xb + block - min(24, block)) / denom / scale),
                                int((yb + block - min(24, block)) / denom / scale),
                                int((xb + block) / denom / scale),
                                int((yb + block) / denom / scale),
                            ],
                            "offset_dx_small": int(x2 - x1),
                            "offset_dy_small": int(y2 - y1),
                            "mean_abs_difference": round(mad, 3),
                            "evidence_ref": "copy_move:pair",
                        }
                    )
            if len(pairs) >= 24:
                break
    info = {
        "detector": "block_dct_copy_move",
        "blocks_checked": blocks_checked,
        "comparisons": min(comparisons, 12_000),
        "candidate_pairs": len(pairs),
        "note": "Repeated glyphs/tables can cause benign duplicate matches; needs corroboration.",
    }
    return pairs, info


def _resampling_compression_signals(work: np.ndarray) -> tuple[dict[str, Any], dict[str, Any]]:
    gray = cv2.cvtColor(work, cv2.COLOR_RGB2GRAY).astype(np.float32)
    smooth = cv2.GaussianBlur(gray, (0, 0), 1.0)
    residual = gray - smooth
    spectrum = np.abs(np.fft.fftshift(np.fft.fft2(residual)))
    cy, cx = spectrum.shape[0] // 2, spectrum.shape[1] // 2
    yy, xx = np.ogrid[: spectrum.shape[0], : spectrum.shape[1]]
    ring = ((yy - cy) ** 2 + (xx - cx) ** 2) >= 8**2
    peaks = spectrum[ring]
    med = float(np.median(peaks)) if peaks.size else 0.0
    ratio = float(peaks.max() / max(med, 1e-6)) if peaks.size else 0.0
    resampling = {
        "detector": "fft_residual_periodicity",
        "peak_to_median_ratio": round(ratio, 3),
        "score": round(min(1.0, ratio / 60.0), 4),
        "informational_only": True,
        "note": "Periodicity can come from ordinary resizing, sharpening, or screen capture.",
    }
    h_gray = gray
    diff_x = np.abs(np.diff(h_gray, axis=1))
    diff_y = np.abs(np.diff(h_gray, axis=0))

    def blockiness(diffs: np.ndarray, axis: int) -> float:
        if diffs.size == 0:
            return 1.0
        idx = np.arange(diffs.shape[axis])
        boundary = (idx % 8) == 7
        if not boundary.any() or boundary.all():
            return 1.0
        if axis == 1:
            b = float(diffs[:, boundary].mean())
            inner = float(diffs[:, ~boundary].mean())
        else:
            b = float(diffs[boundary, :].mean())
            inner = float(diffs[~boundary, :].mean())
        return b / max(inner, 1e-6)

    bx, by = blockiness(diff_x, 1), blockiness(diff_y, 0)
    compression = {
        "detector": "eight_pixel_blockiness",
        "blockiness_x": round(bx, 3),
        "blockiness_y": round(by, 3),
        "jpeg_blocking_indicator": bool(max(bx, by) > 1.25),
        "informational_only": True,
        "note": "Ordinary compression/resizing is not treated as fraud.",
    }
    return resampling, compression


def _cluster_cells(
    mask: np.ndarray, work_shape: tuple[int, int], scale: float, block: int = 16
) -> list[dict[str, Any]]:
    if not mask.any():
        return []
    grown = cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1)
    n, _labels, stats, _ = cv2.connectedComponentsWithStats(grown, connectivity=8)
    regions: list[dict[str, Any]] = []
    h, w = work_shape
    for idx in range(1, n):
        x, y, cw, ch, area = (int(v) for v in stats[idx][:5])
        if area < 1:
            continue
        x1, y1 = min(w, (x + cw) * block), min(h, (y + ch) * block)
        regions.append(
            {
                "bbox": [
                    int(x * block / scale),
                    int(y * block / scale),
                    int(np.ceil(x1 / scale)),
                    int(np.ceil(y1 / scale)),
                ],
                "grid_bbox": [x, y, x + cw, y + ch],
                "cells": area,
            }
        )
    return regions


def _merge_regions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for item in sorted(items, key=lambda r: -float(r.get("score", 0))):
        box = item["bbox"]
        kept: list[dict[str, Any]] = []
        for old in merged:
            ob = old["bbox"]
            near = not (
                box[2] + 24 < ob[0]
                or ob[2] + 24 < box[0]
                or box[3] + 24 < ob[1]
                or ob[3] + 24 < box[1]
            )
            if near:
                old["bbox"] = [
                    min(box[0], ob[0]),
                    min(box[1], ob[1]),
                    max(box[2], ob[2]),
                    max(box[3], ob[3]),
                ]
                new_signals = set(item["signals"]) - set(old["signals"])
                old["signals"] = sorted(set(old["signals"]) | set(item["signals"]))
                old["score"] = round(
                    min(
                        1.0,
                        max(float(old["score"]), float(item["score"])) + 0.15 * len(new_signals),
                    ),
                    4,
                )
                old["evidence_refs"] = sorted(
                    set(old.get("evidence_refs", [])) | set(item.get("evidence_refs", []))
                )
            else:
                kept.append(old)
        kept.append(item)
        merged = kept
    return sorted(merged, key=lambda r: -float(r["score"]))[:MAX_REGIONS]


def analyze_forensics(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema": "image-forensics-1",
        "valid": False,
        "reason": None,
        "image": {},
        "signals": {},
        "regions": [],
        "assessment": "no_manipulation_evidence",
        "manipulation_suspected": False,
        "likelihood": "low",
        "confidence": "low",
        "ordinary_processing_indicators": [],
        "notes": [
            "ELA is only a supporting signal; absence of metadata/artifacts is not proof of editing."
        ],
    }
    try:
        full, work, meta = _load_rgb(path)
    except Exception as exc:
        result["reason"] = str(exc)[:80] or "decode_failed"
        return result
    result["valid"] = True
    result["image"] = meta
    scale = float(meta["analysis_scale"])
    work_shape = (work.shape[0], work.shape[1])
    ela_mask, ela_info = _ela_signal(full, work)
    noise_mask, noise_info = _noise_signal(work)
    copy_pairs, copy_info = _copy_move_signal(work, scale)
    resampling, compression = _resampling_compression_signals(work)
    result["signals"] = {
        "ela": ela_info,
        "noise_residual": noise_info,
        "copy_move": copy_info,
        "resampling": resampling,
        "compression": compression,
    }
    regions: list[dict[str, Any]] = []
    for mask, signal_name, weight in (
        (ela_mask, "ela", 0.32),
        (noise_mask, "noise_residual", 0.46),
    ):
        clusters = sorted(_cluster_cells(mask, work_shape, scale), key=lambda r: -r["cells"])
        for rank, cluster in enumerate(clusters[:MAX_REGIONS]):
            regions.append(
                {
                    "bbox": cluster["bbox"],
                    "signals": [signal_name],
                    "score": round(weight + min(0.18, cluster["cells"] * 0.004), 4),
                    "evidence_refs": [f"forensics:{signal_name}:region:{rank}"],
                    "mask_grid_bbox": cluster["grid_bbox"],
                }
            )
    if copy_pairs:
        offsets: dict[tuple[int, int], list[dict[str, Any]]] = {}
        for pair in copy_pairs:
            key = (pair["offset_dx_small"], pair["offset_dy_small"])
            offsets.setdefault(key, []).append(pair)
        top_offset = max(offsets.values(), key=len)
        if len(top_offset) >= 3:
            boxes = [p[k] for p in top_offset for k in ("source_bbox", "target_bbox")]
            bb = [
                min(b[0] for b in boxes),
                min(b[1] for b in boxes),
                max(b[2] for b in boxes),
                max(b[3] for b in boxes),
            ]
            regions.append(
                {
                    "bbox": bb,
                    "signals": ["copy_move"],
                    "score": round(min(0.85, 0.45 + 0.08 * len(top_offset)), 4),
                    "evidence_refs": [
                        f"forensics:copy_move:offset:{top_offset[0]['offset_dx_small']},{top_offset[0]['offset_dy_small']}"
                    ],
                    "copy_move_pairs": len(top_offset),
                }
            )
    merged = _merge_regions(regions)
    gh, gw = _grid_shape(work_shape[0], work_shape[1], 16)
    mask_cells: list[list[int]] = []
    for region in merged:
        sigs = set(region["signals"])
        region["corroborated"] = len(sigs) >= 2
        region["explanation"] = (
            "Localized anomaly supported by multiple independent forensic signals."
            if len(sigs) >= 2
            else "Single-signal localized anomaly; not sufficient for a manipulation conclusion."
        )
        region["evidence_ref"] = region.get("evidence_refs", ["forensics:region"])[0]
        if len(sigs) >= 2:
            bb = region["bbox"]
            c0, r0 = max(0, int(bb[0] * scale // 16)), max(0, int(bb[1] * scale // 16))
            c1, r1 = (
                min(gw, int(np.ceil(bb[2] * scale / 16))),
                min(gh, int(np.ceil(bb[3] * scale / 16))),
            )
            for rr in range(r0, r1):
                for cc in range(c0, c1):
                    if [cc, rr] not in mask_cells:
                        mask_cells.append([cc, rr])
    supported = [r for r in merged if r["corroborated"]]
    strong = [r for r in supported if r["score"] >= 0.65 or len(r["signals"]) >= 3]
    for region in merged:
        region.pop("mask_grid_bbox", None)
    result["regions"] = merged
    result["mask_grid"] = {
        "shape": [gw, gh],
        "cells": mask_cells[:2048],
        "note": "64x48-ish coarse cell mask at analysis-grid resolution.",
    }
    if strong:
        result.update(
            {
                "assessment": "localized_edit_signals",
                "manipulation_suspected": True,
                "likelihood": "high" if len(strong[0]["signals"]) >= 3 else "moderate",
                "confidence": "medium",
            }
        )
    elif supported:
        result.update(
            {
                "assessment": "localized_edit_signals",
                "manipulation_suspected": True,
                "likelihood": "moderate",
                "confidence": "low",
            }
        )
    elif merged:
        result.update(
            {
                "assessment": "inconclusive_localized_anomaly",
                "manipulation_suspected": False,
                "likelihood": "low",
                "confidence": "low",
            }
        )
    if float(resampling.get("score", 0)) >= 0.45:
        result["ordinary_processing_indicators"].append("resampling_or_sharpening_periodicity")
    if compression.get("jpeg_blocking_indicator"):
        result["ordinary_processing_indicators"].append("jpeg_compression_blockiness")
    return result


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(json.dumps({"valid": False, "reason": "usage_path"}))
        return 2
    print(json.dumps(analyze_forensics(Path(args[0])), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
# END_FOR6
