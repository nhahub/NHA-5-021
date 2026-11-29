#!/usr/bin/env python3
"""Offline input preflight and versioned Delta Silver preparation; never train.

All published benchmark records are inspected, including held-out format checks.
No model is fitted, evaluated or selected using the held-out records.
"""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.dynamic_earthnet import read_rgb_infra, array_digest
from nvip_imagery.input_contracts import (POLICY, encoded_input, landsat_c2_input,
                                        require_same_grid, LANDSAT_BANDS)
from nvip_imagery.landsat_scd import validate_arrays, valid_pixels

CATALOG = ROOT / "data/Imagery_Data/gold/catalogs"
SILVER = ROOT / "data/Imagery_Data/silver/processed/landsat-c2-inputs-v1"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rows(name):
    return [json.loads(line) for line in (CATALOG / name).read_text().splitlines()]


def image(path):
    with Image.open(path) as im:
        return np.asarray(im).copy()


def verify_benchmarks():
    scd = rows("landsat-scd-pairs-v2.jsonl")
    padding = 0
    for i, row in enumerate(scd, 1):
        paths = [resolve_data_path(ROOT, row[k]) for k in ("before_path", "after_path", "label_path")]
        for path, key in zip(paths, ("A", "B", "label")):
            if sha(path) != row["sha256"][key]:
                raise ValueError(f"Source checksum mismatch: {path}")
        a, b, labels = map(image, paths)
        validate_arrays(a, b, labels)
        if a.shape != (416, 416, 3):
            raise ValueError("Unexpected Landsat-SCD source dimensions")
        valid = valid_pixels(a, b)
        saved = image(resolve_data_path(ROOT, row["valid_mask_path"]))
        if (saved.dtype != np.uint8 or saved.shape != valid.shape or
                not np.isin(saved, [0, 255]).all() or not np.array_equal(saved > 0, valid)):
            raise ValueError("Stored benchmark validity differs from its declared padding policy")
        for data in (a, b):
            tensor = encoded_input(data, "landsat-scd-rgb")
            if not np.isfinite(tensor).all(): raise ValueError("Nonfinite normalized RGB")
        padding += int((~valid).sum())
        if i % 500 == 0: print(f"Landsat-SCD: {i}/{len(scd)} pairs checked", flush=True)
    dynamic = rows("dynamic-earthnet-observations-v1.jsonl")
    for i, row in enumerate(dynamic, 1):
        data = read_rgb_infra(*(resolve_data_path(ROOT, row[k]).read_bytes()
                              for k in ("rgb_path", "infrared_path")))
        if array_digest(data) != row["decoded_sha256"]:
            raise ValueError("Decoded RGB/NIR image changed")
        tensor = encoded_input(data, "dynamic-earthnet-rgbnir")
        if not np.isfinite(tensor).all(): raise ValueError("Nonfinite normalized RGB/NIR")
        if i % 300 == 0: print(f"DynamicEarthNet: {i}/{len(dynamic)} observations checked", flush=True)
    limitation = {"cloud_quality": "unknown; publisher pixel QA unavailable",
                  "geographic_independence": "not established by image-only overlap audits",
                  "training_eligibility": "exploratory benchmark only; explicit quality acknowledgement required",
                  "website_eligibility": False}
    return {"landsat_scd": {**limitation, "pairs_checked": len(scd),
                "splits": dict(Counter(r["split"] for r in scd)), "padding_excluded_pixels": padding,
                "input": "HWC uint8 RGB -> CHW float32 /255; A, B, B-A for spatial model"},
            "dynamic_earthnet": {**limitation, "observations_checked": len(dynamic),
                "splits": dict(Counter(r["split"] for r in dynamic)),
                "input": "HWC uint8 R,G,B,NIR -> CHW float32 /255; encoded colour, not reflectance"}}


def prepare_delta():
    sys.path.insert(0, str(ROOT / "scripts"))
    from validate_delta_reference import inspect
    reference = inspect(json.loads((CATALOG / "nile-delta-reference-plan.json").read_text()))
    if reference["tasks_with_errors"]:
        raise ValueError("Resolve inconsistent reference review records before input preparation")
    records = json.loads((CATALOG / "nile-delta-landsat-pairs.json").read_text())["records"]
    SILVER.mkdir(parents=True, exist_ok=True)
    prepared, grids, masks = [], {}, {}
    for row in records:
        path = resolve_data_path(ROOT, row["path"])
        if sha(path) != row["sha256"]: raise ValueError("Delta source checksum changed")
        with rasterio.open(path) as src:
            if (src.dtypes != ("uint16",) * 9 or src.count != 9 or src.crs is None or
                    tuple(src.descriptions) != LANDSAT_BANDS or src.shape != (512, 512) or
                    src.crs.to_epsg() != 32636 or src.res != (30, 30) or
                    not np.allclose(src.scales, [0.0000275] * 6 + [1] * 3) or
                    not np.allclose(src.offsets, [-0.2] * 6 + [0] * 3)):
                raise ValueError("Delta raster metadata does not match the native source contract")
            grid = {"crs": src.crs.to_string(), "transform": list(src.transform)[:6],
                    "height": src.height, "width": src.width}
            if grid["transform"] != row["transform"] or grid["crs"] != row["crs"]:
                raise ValueError("Delta catalogue and raster grids disagree")
            reflectance, valid, quality = landsat_c2_input(src.read(), row["bands"])
        area = row["area"]
        if area in grids: require_same_grid(grids[area], grid)
        grids[area] = grid
        masks.setdefault(area, []).append(valid)
        out = SILVER / f"{area}_{row['year']}.npz"
        # Never touch original GeoTIFFs or version-1 review masks.
        np.savez_compressed(out, reflectance=reflectance, valid=valid)
        prepared.append({"source_path": path.relative_to(ROOT).as_posix(), "source_sha256": row["sha256"],
            "path": out.relative_to(ROOT).as_posix(), "sha256": sha(out), "area": area,
            "year": row["year"], "bands": list(LANDSAT_BANDS[:6]), "grid": grid, **quality})
    joint = []
    for area, values in masks.items():
        if len(values) != 2: raise ValueError("Expected exactly two dates per Delta area")
        valid = values[0] & values[1]
        out = SILVER / f"{area}_joint_valid.png"
        Image.fromarray(valid.astype(np.uint8) * 255).save(out)
        joint.append({"area": area, "valid_pixels": int(valid.sum()), "total_pixels": int(valid.size),
                      "path": out.relative_to(ROOT).as_posix(), "sha256": sha(out)})
    return {"observations_checked": len(records), "records": prepared, "joint_masks": joint,
            "training_eligibility": "blocked: application-domain labels and model compatibility require separate acceptance",
            "website_eligibility": False, "accepted_reference_tasks": reference["accepted_tasks"],
            "reference_tasks": reference["tasks"],
            "input": "Native CHW uint16, six SR + three QA -> six CHW float32 reflectance; invalid=NaN",
            "limitation": "Strict aerosol filtering can exclude water disproportionately; inspect coverage before using summaries. Grid equality is not proof of subpixel registration."}


def main():
    source_names = ["landsat-scd-pairs-v2.jsonl", "dynamic-earthnet-observations-v1.jsonl",
                    "dynamic-earthnet-pairs-v1.jsonl", "nile-delta-landsat-pairs.json",
                    "nile-delta-reference-plan.json"]
    report = {"schema_version": 1, "policy": POLICY,
              "checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "source_catalog_sha256": {n: sha(CATALOG / n) for n in source_names},
              "code_sha256": {p.relative_to(ROOT).as_posix(): sha(p) for p in
                  (Path(__file__).resolve(), ROOT / "src/nvip_imagery/input_contracts.py")},
              "benchmarks": verify_benchmarks(), "delta": prepare_delta(),
              "model_training_performed": False, "scientific_acceptance": False}
    target = CATALOG / "imagery-input-readiness-v1.json"
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: complete input report saved to {target}", flush=True)


if __name__ == "__main__":
    main()
