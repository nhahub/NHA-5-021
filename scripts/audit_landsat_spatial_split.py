#!/usr/bin/env python3
"""Look for same-year, overlapping benchmark tiles without using test labels.

SIFT candidates are verified against original RGB pixels after integer translation.
No match is evidence limited by this method, not proof of geographic independence.
"""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import valid_pixels


def shifted_overlap(a, b, dx, dy):
    """Compare a(x,y) with b(x+dx,y+dy); ignore black/white padding."""
    h, w = a.shape[:2]
    x0, x1 = max(0, -dx), min(w, b.shape[1] - dx)
    y0, y1 = max(0, -dy), min(h, b.shape[0] - dy)
    if x1 <= x0 or y1 <= y0:
        return {"valid_overlap_pixels": 0, "near_exact_fraction": 0.0}
    left, right = a[y0:y1, x0:x1], b[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
    valid = valid_pixels(left, right)
    error = np.abs(left.astype(np.int16) - right.astype(np.int16)).max(axis=2)[valid]
    return {"valid_overlap_pixels": int(valid.sum()),
            "near_exact_fraction": float((error <= 2).mean()) if error.size else 0.0,
            "median_max_channel_error": float(np.median(error)) if error.size else None,
            "a_overlap_bounds_xyxy": [x0, y0, x1, y1],
            "b_overlap_bounds_xyxy": [x0 + dx, y0 + dy, x1 + dx, y1 + dy]}


def main():
    index = ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs.jsonl"
    rows = [json.loads(line) for line in index.read_text().splitlines()]
    observations = {}
    for row in rows:
        for side, prefix in (("A", "before"), ("B", "after")):
            key = row["decoded_sha256"][side]
            item = observations.setdefault(key, {"path": row[f"{prefix}_path"],
                "group": row["spatial_group"], "split": row["split"], "years": set()})
            item["years"].add(row[f"year_{prefix}"])
    cv2.setNumThreads(4)
    cv2.setRNGSeed(42)
    detector = cv2.SIFT_create(nfeatures=1600, contrastThreshold=0.02)
    cache, by_year = {}, defaultdict(list)
    for key, item in observations.items():
        with Image.open(resolve_data_path(ROOT, item["path"])) as image:
            rgb = np.asarray(image).copy()
        mask = valid_pixels(rgb, rgb).astype(np.uint8) * 255
        # Keep descriptors away from artificial padding edges.
        mask = cv2.erode(mask, np.ones((9, 9), np.uint8))
        points, descriptors = detector.detectAndCompute(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), mask)
        cache[key] = (rgb, points, descriptors)
        for year in item["years"]:
            by_year[year].append(key)
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    seen, evidence, candidates = set(), [], []
    comparisons = 0
    for year, keys in sorted(by_year.items()):
        for ka, kb in combinations(keys, 2):
            a, b = observations[ka], observations[kb]
            pair_key = tuple(sorted((ka, kb)))
            if a["group"] == b["group"] or pair_key in seen:
                continue
            seen.add(pair_key)
            comparisons += 1
            ia, pa, da = cache[ka]; ib, pb, db = cache[kb]
            if da is None or db is None or len(db) < 2:
                continue
            matches = [m for pair in matcher.knnMatch(da, db, k=2)
                       if len(pair) == 2 for m, n in [pair] if m.distance < 0.7 * n.distance]
            if len(matches) < 8:
                continue
            xa = np.float32([pa[m.queryIdx].pt for m in matches])
            xb = np.float32([pb[m.trainIdx].pt for m in matches])
            affine, inliers = cv2.estimateAffinePartial2D(xa, xb, method=cv2.RANSAC,
                ransacReprojThreshold=1.5, maxIters=3000, confidence=0.995)
            if affine is None or int(inliers.sum()) < 8:
                continue
            item = {"year": year, "group_a": a["group"], "group_b": b["group"],
                    "split_a": a["split"], "split_b": b["split"],
                    "path_a": a["path"], "path_b": b["path"],
                    "sift_inliers": int(inliers.sum()), "affine_a_to_b": affine.tolist()}
            if not np.allclose(affine[:, :2], np.eye(2), atol=0.02):
                candidates.append(item)
                continue
            dx, dy = np.rint(affine[:, 2]).astype(int)
            item.update(shifted_overlap(ia, ib, int(dx), int(dy)))
            item["translation_xy"] = [int(dx), int(dy)]
            if item["valid_overlap_pixels"] >= 1024 and item["near_exact_fraction"] >= 0.95:
                evidence.append(item)
            else:
                candidates.append(item)
        print(f"Checked same-year observations through {year}: {comparisons} comparisons", flush=True)
    cross = [e for e in evidence if e["split_a"] != e["split_b"]]
    report = {"created_at_utc": datetime.now(timezone.utc).isoformat(),
              "index_sha256": hashlib.sha256(index.read_bytes()).hexdigest(),
              "opencv": cv2.__version__, "unique_observations": len(observations),
              "same_year_cross_group_comparisons": comparisons,
              "verified_overlaps": evidence, "cross_split_verified_overlaps": cross,
              "unverified_feature_candidates": candidates,
              "test_labels_used": False,
              "limitations": ["Only same-year near-translated overlapping imagery is tested",
                  "Small, textureless or transformed overlaps may be missed",
                  "No georeferencing: geographic independence remains unproven"]}
    out = ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-spatial-audit.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"verified_overlaps": len(evidence), "cross_split_overlaps": len(cross),
                      "unverified_candidates": len(candidates)}, indent=2), flush=True)


if __name__ == "__main__":
    main()
