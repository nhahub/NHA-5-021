#!/usr/bin/env python3
"""Image-only overlap and sampled registration diagnostics; never use test labels.

Failure to match does not prove geographic independence. Preserve ambiguous
matches and acquisition/registration limitations in the report.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys
import time

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
sys.path.insert(0, str(ROOT / "scripts"))
from audit_landsat_spatial_split import shifted_overlap


def image_features(row):
    with Image.open(resolve_data_path(ROOT, row["rgb_path"])) as image:
        rgb = np.asarray(image).copy()
    small = cv2.resize(rgb, (512, 512), interpolation=cv2.INTER_AREA)
    detector = cv2.SIFT_create(nfeatures=1200, contrastThreshold=0.02)
    kp, desc = detector.detectAndCompute(cv2.cvtColor(small, cv2.COLOR_RGB2GRAY), None)
    points = np.float32([k.pt for k in kp]).reshape(-1, 2)
    return row, rgb, points, desc


def match_features(a, b):
    _, _, pa, da = a
    _, _, pb, db = b
    if da is None or db is None or min(len(da), len(db)) < 2:
        return {"status": "insufficient_texture", "inliers": 0}
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    reverse = {m.queryIdx: m.trainIdx for m in matcher.match(db, da)}
    good = [m for pair in matcher.knnMatch(da, db, k=2) if len(pair) == 2
            for m, n in [pair] if m.distance < 0.7 * n.distance
            and reverse.get(m.trainIdx) == m.queryIdx]
    if len(good) < 12:
        return {"status": "insufficient_matches", "matches": len(good), "inliers": 0}
    xa = np.float32([pa[m.queryIdx] for m in good])
    xb = np.float32([pb[m.trainIdx] for m in good])
    affine, inliers = cv2.estimateAffinePartial2D(xa, xb, method=cv2.RANSAC,
        ransacReprojThreshold=1.5, maxIters=3000, confidence=0.995)
    if affine is None or inliers is None:
        return {"status": "no_consistent_transform", "matches": len(good), "inliers": 0}
    keep = inliers.ravel().astype(bool)
    count = int(keep.sum())
    singular_values = np.linalg.svd(affine[:, :2], compute_uv=False)
    if singular_values.min() < 0.1 or singular_values.max() > 10:
        return {"status": "degenerate_transform", "matches": len(good), "inliers": count}
    if count < 3 or min(np.ptp(xa[keep], axis=0).max(), np.ptp(xb[keep], axis=0).max()) < 20:
        return {"status": "insufficient_spatial_support", "matches": len(good), "inliers": count}
    affine[:, 2] *= 2  # transform expressed in original 1024-pixel coordinates
    error = (xa[keep] * 2) @ affine[:, :2].T + affine[:, 2] - xb[keep] * 2
    centres = np.array([[256, 256], [768, 256], [256, 768], [768, 768]], float)
    motion = centres @ affine[:, :2].T + affine[:, 2] - centres
    return {"status": "supported" if count >= 20 and count / len(good) >= 0.3 else "weak_transform",
        "matches": len(good), "inliers": count, "affine_a_to_b": affine.tolist(),
        "median_inlier_residual_pixels": float(np.median(np.linalg.norm(error, axis=1))),
        "median_grid_displacement_pixels": float(np.median(np.linalg.norm(motion, axis=1)))}


def main():
    started = time.monotonic()
    cv2.setNumThreads(1)
    cv2.setRNGSeed(42)
    catalog = ROOT / "data/Imagery_Data/gold/catalogs"
    obs = [json.loads(line) for line in (catalog / "dynamic-earthnet-observations-v1.jsonl").read_text().splitlines()]
    index = catalog / "dynamic-earthnet-pairs-v1.jsonl"
    sampled_months = {"01", "07", "10"}
    sampled = [r for r in obs if r["nominal_date"][5:7] in sampled_months]
    with ThreadPoolExecutor(max_workers=4) as pool:
        cached = list(pool.map(image_features, sampled))
    lookup = {(item[0]["aoi"], item[0]["nominal_date"]): item for item in cached}
    temporal_jobs = [(lookup[(aoi, f"2018-{month}-01")], lookup[(aoi, f"2019-{month}-01")])
                     for aoi in sorted({r["aoi"] for r in obs}) for month in sorted(sampled_months)]
    def temporal(job):
        a, b = job
        return {"aoi": a[0]["aoi"], "split": a[0]["split"],
                "before": a[0]["observation_id"], "after": b[0]["observation_id"], **match_features(a, b)}
    with ThreadPoolExecutor(max_workers=4) as pool:
        temporal_results = list(pool.map(temporal, temporal_jobs))
    print(f"Registration diagnostics completed for {len(temporal_results)} annual pairs", flush=True)
    spatial_jobs = []
    for month in ("01", "07"):
        candidates = [x for x in cached if x[0]["nominal_date"] == f"2018-{month}-01"]
        spatial_jobs.extend((a, b) for a, b in combinations(candidates, 2) if a[0]["split"] != b[0]["split"])
    def spatial(job):
        a, b = job
        result = match_features(a, b)
        if result["status"] != "supported": return None
        result.update({"aoi_a": a[0]["aoi"], "aoi_b": b[0]["aoi"],
                       "split_a": a[0]["split"], "split_b": b[0]["split"],
                       "observation_a": a[0]["observation_id"], "observation_b": b[0]["observation_id"]})
        affine = np.asarray(result["affine_a_to_b"])
        result["near_exact_overlap_verified"] = False
        if np.allclose(affine[:, :2], np.eye(2), atol=0.02):
            dx, dy = np.rint(affine[:, 2]).astype(int)
            overlap = shifted_overlap(a[1], b[1], int(dx), int(dy))
            result.update(overlap)
            result["near_exact_overlap_verified"] = bool(overlap["valid_overlap_pixels"] >= 4096
                                                          and overlap["near_exact_fraction"] >= 0.95)
        return result
    spatial_results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for number, result in enumerate(pool.map(spatial, spatial_jobs), 1):
            if result is not None: spatial_results.append(result)
            if number % 300 == 0: print(f"Checked {number}/{len(spatial_jobs)} cross-split image pairs", flush=True)
    verified = [r for r in spatial_results if r["near_exact_overlap_verified"]]
    supported = [r for r in temporal_results if r["status"] == "supported"]
    shifted = [r for r in supported if r["median_grid_displacement_pixels"] > 6]
    report = {"created_at_utc": datetime.now(timezone.utc).isoformat(),
        "index_sha256": hashlib.sha256(index.read_bytes()).hexdigest(), "opencv": cv2.__version__,
        "test_labels_used": False, "sampled_annual_pairs": len(temporal_results),
        "method": "Reciprocal SIFT matches, ratio filter, nondegenerate affine RANSAC, original-pixel overlap confirmation",
        "audit_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "supported_annual_registrations": len(supported), "registration_flags_over_6_pixels": shifted,
        "annual_registration_results": temporal_results, "cross_split_image_comparisons": len(spatial_jobs),
        "verified_cross_split_overlaps": verified, "unresolved_cross_split_feature_matches":
            [r for r in spatial_results if not r["near_exact_overlap_verified"]],
        "quality_status": "review_required" if verified or shifted or spatial_results else "sampled_checks_passed",
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "limitations": ["Only January/July cross-location imagery and January/July/October annual registration sampled",
            "Textureless, non-translational and small overlaps can escape detection",
            "No geographic footprints available; absence of detected overlap is not proof of independence",
            "Registration does not verify label accuracy, cloud masking or physical change"]}
    target = catalog / "dynamic-earthnet-spatial-audit-v1.json"
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("sampled_annual_pairs", "supported_annual_registrations",
        "cross_split_image_comparisons", "quality_status", "elapsed_seconds")}), flush=True)


if __name__ == "__main__":
    main()
