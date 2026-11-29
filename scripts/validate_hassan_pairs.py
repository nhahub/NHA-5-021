#!/usr/bin/env python3
"""Offline HG-01 registration diagnostics. No warping, change detection or publication."""

import argparse
from datetime import date, datetime, timezone
import hashlib
import html
from io import BytesIO
import itertools
import json
import os
from pathlib import Path
import platform
import sys
from urllib.parse import quote

import numpy as np
from PIL import Image, __version__ as pillow_version

ROOT = Path(__file__).resolve().parents[1]

# Enable importing reusable UI source modules
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

try:
    from nvip_imagery.builder import build_review_html
    from nvip_imagery.diff_baseline import (
        compute_difference_map,
        evaluate_pair_difference,
        save_difference_artifacts,
    )
except ImportError:
    build_review_html = None
    compute_difference_map = None
    evaluate_pair_difference = None
    save_difference_artifacts = None

METHOD = "hg01-gradient-phase-correlation-integer-v1"
# Fixed coverage samples chosen before comparing the scores; not a cloud/land mask.
PATCHES = [(x, y, 256, 256) for y in (192, 496) for x in (128, 472, 816)]
PARAMETERS = {"minimum_edge_ncc": 0.6, "minimum_psr": 8.0,
              "maximum_absolute_shift_pixels": 16, "minimum_edge_stddev": 0.5,
              "psr_exclusion_radius_pixels": 5}
LIMITATIONS = [
    "Integer translation only; no subpixel, rotation, scale or local-warp accuracy measured.",
    "Matching edges are not independently surveyed ground control or proof of geolocation accuracy.",
    "Scores and screening thresholds are prototype heuristics, not scientific acceptance criteria.",
    "No cloud mask, reference change labels, exact acquisition times or resolved product version.",
    "RGB brightness differences can include illumination, atmosphere, resampling and clouds.",
    "No source image was transformed; suggested translations are diagnostic only.",
]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def compatibility(a, b):
    """Only supports identical requested grids. Reject instead of silently resampling."""
    reasons = []
    for key in ("target_id", "mission", "instrument", "content_format"):
        if not a.get(key) or not b.get(key) or a[key] != b[key]:
            reasons.append(f"Missing or different {key}")
    for key in ("crs", "axis_order", "bbox"):
        left, right = (r.get("spatial_footprint", {}).get(key) for r in (a, b))
        if not left or not right or left != right:
            reasons.append(f"Missing or different spatial_footprint.{key}")
    if a.get("spatial_footprint", {}).get("crs") != "EPSG:4326":
        reasons.append("This diagnostic supports EPSG:4326 only")
    if a.get("spatial_footprint", {}).get("axis_order") != "west,south,east,north":
        reasons.append("Unsupported bounding-box axis order")
    bbox = a.get("spatial_footprint", {}).get("bbox")
    try:
        west, south, east, north = bbox
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError()
    except (TypeError, ValueError):
        reasons.append("Invalid bounding box")
    for key in ("width", "height"):
        values = [r.get("inspection", {}).get(key) for r in (a, b)]
        if any(not isinstance(v, int) or v <= 0 for v in values) or values[0] != values[1]:
            reasons.append(f"Missing or different image {key}")
    for record in (a, b):
        try:
            bounds = record["spatial_footprint"]["bbox"]
            for axis, upper, lower, dimension in (("x", 2, 0, "width"), ("y", 3, 1, "height")):
                step = record["pixel_grid_degrees"][axis]
                expected = (bounds[upper] - bounds[lower]) / record["inspection"][dimension]
                if not np.isfinite(step) or not np.isclose(step, expected, rtol=1e-9, atol=0):
                    raise ValueError()
        except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError):
            reasons.append("Missing or inconsistent pixel-grid spacing")
    layers = [r.get("source_metadata_json", {}).get("layer_identifier") for r in (a, b)]
    if not all(layers) or layers[0] != layers[1]:
        reasons.append("Missing or different source layer")
    for record in (a, b):
        try:
            date.fromisoformat(record["visualization_date"])
        except (KeyError, TypeError, ValueError):
            reasons.append("Missing or invalid visualization date")
    if a.get("visualization_date") == b.get("visualization_date"):
        reasons.append("The pair needs different visualization dates")
    if not a.get("asset_id") or not b.get("asset_id") or a["asset_id"] == b["asset_id"]:
        reasons.append("Missing or duplicate asset identity")
    if not a.get("raw_sha256") or not b.get("raw_sha256") or a["raw_sha256"] == b["raw_sha256"]:
        reasons.append("Missing checksum or duplicate original bytes")
    known_levels = [r.get("processing_level") for r in (a, b)]
    if all(known_levels) and known_levels[0] != known_levels[1]:
        reasons.append("Different known processing levels")
    return {"requested_grid_compatible": not reasons,
            "requested_rectangle_overlap_fraction": 1.0 if not reasons else None,
            "rejection_reasons": list(dict.fromkeys(reasons)),
            "processing_compatibility": "unverified", "science_accepted": False}


def load_asset(record, raw):
    path = (raw / record["local_filename"]).resolve()
    if not path.is_relative_to(raw.resolve()):
        raise ValueError("Image path leaves the raw-data directory")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != record["raw_sha256"] or len(data) != record["byte_size"]:
        raise ValueError(f"Original integrity check failed: {path.name}")
    with Image.open(BytesIO(data)) as image:
        dimensions = (record["inspection"]["width"], record["inspection"]["height"])
        if image.format != "PNG" or image.size != dimensions:
            raise ValueError("Image format or dimensions differ from manifest")
        rgba = np.array(image.convert("RGBA"))
    rgb = rgba[:, :, :3]
    return {"path": path, "gray": rgb.astype(np.float64).mean(axis=2),
            "valid": (rgba[:, :, 3] == 255) & np.any(rgb != 0, axis=2),
            "quality": {"not_fully_opaque_fraction": float(np.mean(rgba[:, :, 3] < 255)),
                        "opaque_black_fraction": float(np.mean((rgba[:, :, 3] == 255) & np.all(rgb == 0, axis=2))),
                        "mask_note": "Opacity/exact-black heuristic only; not a scientific quality or cloud mask"}}


def edge_magnitude(gray):
    gy, gx = np.gradient(gray)
    return np.hypot(gx, gy)


def ncc(a, b):
    a, b = a.ravel() - a.mean(), b.ravel() - b.mean()
    denominator = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.clip(np.dot(a, b) / denominator, -1, 1)) if denominator > 1e-12 else None


def overlapping(a, b, shift):
    dy, dx = shift
    h, w = a.shape
    return (a[max(0, dy):min(h, h+dy), max(0, dx):min(w, w+dx)],
            b[max(0, -dy):min(h, h-dy), max(0, -dx):min(w, w-dx)])


def translation_diagnostic(a, b):
    """Estimate shift to apply to b to match a: +y down, +x right, in output pixels."""
    if a.shape != b.shape or a.ndim != 2 or min(a.shape) < 32:
        raise ValueError("Expected same-size grayscale arrays at least 32 pixels wide/high")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Image contains non-finite values")
    a, b = edge_magnitude(a), edge_magnitude(b)
    texture = [float(a.std()), float(b.std())]
    if min(texture) < PARAMETERS["minimum_edge_stddev"]:
        return {"supported": False, "reason": "Insufficient edge texture", "shift_yx_pixels": None,
                "edge_stddev": texture}
    window = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    cross = np.fft.fft2((a-a.mean())*window) * np.conj(np.fft.fft2((b-b.mean())*window))
    magnitude = np.abs(cross)
    phase = np.divide(cross, magnitude, out=np.zeros_like(cross), where=magnitude > 1e-12)
    correlation = np.fft.ifft2(phase).real
    peak = np.unravel_index(correlation.argmax(), correlation.shape)
    shift = [int(p if p <= n//2 else p-n) for p, n in zip(peak, a.shape)]
    # Exclude the peak neighbourhood using circular distance, matching FFT geometry.
    distances = [np.minimum(abs(np.arange(n)-p), n-abs(np.arange(n)-p)) for p, n in zip(peak, a.shape)]
    radius = PARAMETERS["psr_exclusion_radius_pixels"]
    sidelobes = correlation[(distances[0][:, None] > radius) | (distances[1][None, :] > radius)]
    psr = float((correlation[peak]-sidelobes.mean()) / max(float(sidelobes.std()), 1e-12))
    matched = ncc(*overlapping(a, b, shift))
    supported = (matched is not None and matched >= PARAMETERS["minimum_edge_ncc"]
                 and psr >= PARAMETERS["minimum_psr"]
                 and max(abs(value) for value in shift) <= PARAMETERS["maximum_absolute_shift_pixels"])
    return {"supported": supported, "shift_yx_pixels": shift,
            "edge_ncc_before": ncc(a, b), "edge_ncc_after": matched,
            "peak_to_sidelobe_ratio": psr, "edge_stddev": texture,
            "reason": "Meets prototype screening thresholds" if supported else "Weak or out-of-range match; inspect manually"}


def compare(a, b, assets, analysis_dir=None):
    result = {"image_a_id": a["asset_id"], "image_b_id": b["asset_id"],
              "dates": [a.get("visualization_date"), b.get("visualization_date")],
              "parent_sha256": [a["raw_sha256"], b["raw_sha256"]], **compatibility(a, b)}
    if not result["requested_grid_compatible"]:
        result["status"] = "rejected"
        return result
    first, second = assets[a["asset_id"]], assets[b["asset_id"]]
    global_result = translation_diagnostic(first["gray"], second["gray"])
    # Black/transparent boundaries can create an artificial global correlation peak.
    if not first["valid"].all() or not second["valid"].all():
        global_result.update(supported=False, reason="Global estimate contains black/nonopaque pixels; use interior patches")
    result["global_diagnostic"] = global_result
    patches = []
    for x, y, width, height in PATCHES:
        selection = np.s_[y:y+height, x:x+width]
        if first["gray"][selection].shape != (height, width):
            diagnostic = {"supported": False, "reason": "Patch outside image bounds", "shift_yx_pixels": None}
        elif not first["valid"][selection].all() or not second["valid"][selection].all():
            diagnostic = {"supported": False, "reason": "Patch includes black/nonopaque pixels", "shift_yx_pixels": None}
        else:
            diagnostic = translation_diagnostic(first["gray"][selection], second["gray"][selection])
        patches.append({"rectangle_xywh": [x, y, width, height], **diagnostic})
    supported = [p["shift_yx_pixels"] for p in patches if p["supported"]]
    result.update(status="diagnostics_only", patches=patches, supported_patch_count=len(supported),
                  supported_patch_shift_range_yx=(np.ptp(supported, axis=0).tolist() if supported else None),
                  transform_applied=None, ground_control_error_pixels=None)
    if evaluate_pair_difference is not None:
        valid_overlap = first["valid"] & second["valid"]
        if not np.any(valid_overlap):
            result["exploratory_difference_baseline"] = None
        else:
            diff_res = evaluate_pair_difference(
                first["gray"], second["gray"], valid_mask=valid_overlap
            )
            result["exploratory_difference_baseline"] = diff_res
            if analysis_dir is not None and diff_res is not None and save_difference_artifacts is not None:
                pair_key = f"{a.get('visualization_date', 'a')}_{b.get('visualization_date', 'b')}"
                diff_map = compute_difference_map(first["gray"], second["gray"])
                artifacts = save_difference_artifacts(
                    diff_res, diff_map, valid_overlap, analysis_dir, pair_key
                )
                result["saved_analysis_artifacts"] = artifacts
    return result


def review_html(report, records, assets, destination):
    """Local evidence page; references the immutable originals without raster editing."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if build_review_html is not None:
        build_review_html(report, records, destination)
        return

    cards = []
    for record in records:
        image_path = assets[record["asset_id"]]["path"]
        uri = quote(Path(os.path.relpath(image_path, destination.parent)).as_posix(), safe="/:")
        cards.append(f'<figure><img src="{uri}" alt="NASA Terra/MODIS Nile Delta, {html.escape(record["visualization_date"])}">'
                     f'<figcaption>{html.escape(record["visualization_date"])} · '
                     f'<a href="{html.escape(record["source_url"], quote=True)}">NASA source request</a></figcaption></figure>')
    rows = []
    for pair in report["pairs"]:
        diag = pair.get("global_diagnostic", {})
        score = diag.get("edge_ncc_after")
        rows.append('<tr>' + ''.join(f'<td>{html.escape(str(value))}</td>' for value in
                    [" / ".join(pair["dates"]), diag.get("shift_yx_pixels", "unavailable"),
                     f"{score:.3f}" if score is not None else "unavailable",
                     f'{pair.get("supported_patch_count", 0)} / {len(PATCHES)}', pair["status"]]) + '</tr>')
    limitations = ''.join(f'<li>{html.escape(item)}</li>' for item in report["limitations"])
    document = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hassan · Nile Delta image review</title><style>
body{font:16px/1.55 system-ui,sans-serif;background:#101821;color:#e8edf5;margin:0;padding:28px;max-width:1500px}
h1{font-size:30px;margin-bottom:4px}h2{font-size:22px;margin-top:32px}a{color:#9dd6ff}a:focus-visible{outline:3px solid #fff}
.note{padding:16px;border-left:4px solid #edbe67;background:#26303c}.images{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
figure{margin:0}img{width:100%;height:auto;border-radius:6px}figcaption{padding:8px 0}table{border-collapse:collapse;width:100%}
td,th{text-align:left;padding:10px;border-bottom:1px solid #526075}.scroll{overflow-x:auto}small{color:#c2ccd7}
@media(max-width:900px){.images{grid-template-columns:1fr}body{padding:16px}}
</style><main><small>LOCAL RESEARCH · HG-01 · F3–F5 PREPARATION</small>
<h1>Nile Delta image review</h1><p>Terra / MODIS · 29–33°E, 29–32°N · 1200 × 900 pixels</p>
<p class="note">June 1 and June 15 are the initial visual comparison candidate. These are daily visualization dates;
exact capture times are unknown. July contains cloud, softer detail and a black southeast edge.
Scientific change detection is not approved by this diagnostic.</p>
<div class="images">''' + ''.join(cards) + '''</div><h2>Measured alignment diagnostics</h2>
<p>Shift is [down, right] in output pixels, estimated for the second image relative to the first.
Zero indicates no detected whole-pixel translation; it does not certify subpixel accuracy.
Edge correlation ranges from −1 to 1 and is not a physical-change score.</p>
<div class="scroll"><table><thead><tr><th>Visualization dates</th><th>Estimated shift</th><th>Global edge correlation</th>
<th>Supported patches</th><th>Status</th></tr></thead><tbody>''' + ''.join(rows) + '''</tbody></table></div>
<p>Six fixed 256 × 256 patches, top-left coordinates: (128,192), (472,192), (816,192),
(128,496), (472,496), (816,496). Screening: edge correlation ≥ 0.6, peak-to-sidelobe ratio ≥ 8,
translation ≤ 16 pixels per axis, edge standard deviation ≥ 0.5. Global estimates involving July
are flagged because black pixels can bias the peak.</p><h2>Limits and interpretation</h2><ul>''' + limitations + '''</ul>
<p><a href="pair-validation.json">Full diagnostic evidence (JSON)</a></p>
<small>Imagery: NASA GIBS / ESDIS · MODIS_Terra_CorrectedReflectance_TrueColor. Originals remain unchanged.</small>
</main></html>'''
    destination.write_text(document, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "data/Imagery_Data/bronze/raw/hg-01")
    parser.add_argument("--output", type=Path, default=ROOT / "output/hassan-imagery/review")
    args = parser.parse_args()
    raw, output = args.raw.resolve(), args.output.resolve()
    if output == raw or output.is_relative_to(raw):
        raise ValueError("Write diagnostics outside the originals directory")
    manifest_bytes = (raw / "manifest.json").read_bytes()
    records = json.loads(manifest_bytes)["records"]
    if len(records) < 2 or len({r["asset_id"] for r in records}) != len(records):
        raise ValueError("At least two uniquely identified records are required")
    assets = {r["asset_id"]: load_asset(r, raw) for r in records}
    analysis_dir = output / "analysis"
    report = {"schema_version": 1, "method": METHOD, "computed_at_utc": datetime.now(timezone.utc).isoformat(),
              "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
              "validator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "pillow": pillow_version},
              "parameters": PARAMETERS, "grayscale": "Unweighted mean of decoded RGB code values, then gradient magnitude",
              "window": "Separable Hann; normalized cross-power FFT; integer peak; NCC on overlapping edges",
              "asset_quality": {key: value["quality"] for key, value in assets.items()},
              "pairs": [compare(a, b, assets, analysis_dir=analysis_dir) for a, b in itertools.combinations(records, 2)],
              "limitations": LIMITATIONS, "publication_status": "local_only", "science_accepted": False}
    write_json(output / "pair-validation.json", report)
    review_html(report, records, assets, output / "index.html")
    for pair in report["pairs"]:
        print(f"{' / '.join(pair['dates'])}: {pair['status']}; {pair.get('supported_patch_count', 0)}/{len(PATCHES)} supported patches")
    print(f"Local review: {output / 'index.html'}")


if __name__ == "__main__":
    main()
