#!/usr/bin/env python3
"""Count completed Delta reference tasks and reject unreviewed/inconsistent masks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path


def inspect(plan):
    results = []
    for task in plan["tasks"]:
        label_paths = [resolve_data_path(ROOT, r["label_path"]) for r in task["observations"]]
        directory = label_paths[0].parent
        review = json.loads((directory / "review.json").read_text())
        valid_path = directory / "joint_valid.png"
        with Image.open(valid_path) as image:
            valid = np.asarray(image) > 0
        errors, unreviewed, uncertain = [], [], []
        if hashlib.sha256(valid_path.read_bytes()).hexdigest() != task.get("joint_valid_sha256"):
            errors.append("Joint source quality mask changed or provenance is missing")
        if valid.shape != (128,128):
            raise ValueError("Joint quality mask has invalid dimensions")
        grids, known = [], []
        for path in label_paths:
            with rasterio.open(path) as src:
                labels = src.read(1)
                grids.append((str(src.crs), tuple(src.transform)))
                if src.count != 1 or src.dtypes[0] != "uint8" or labels.shape != (128,128):
                    errors.append("Invalid categorical mask dimensions or dtype")
                    continue
            if not np.isin(labels, [1,2,3,4,5,254,255]).all():
                errors.append("Unknown land-cover code")
            unreviewed.append(int(((labels == 255) & valid).sum()))
            uncertain.append(int(((labels == 254) & valid).sum()))
            known.append((labels >= 1) & (labels <= 5))
        expected = ("EPSG:32636", (30.0, 0.0, task["bounds"][0], 0.0, -30.0, task["bounds"][3], 0.0, 0.0, 1.0))
        if len(grids) != 2 or any(g != expected for g in grids):
            errors.append("Label rasters moved away from the source grid")
        usable = int((known[0] & known[1] & valid).sum()) if len(known) == 2 else 0
        accepted = (review.get("status") == "accepted" and bool(review.get("reviewer"))
                    and bool(review.get("independent_reviewer"))
                    and review["reviewer"] != review["independent_reviewer"]
                    and bool(review.get("reviewed_at")) and not any(unreviewed)
                    and len(unreviewed) == 2 and not errors and usable > 0)
        if review.get("status") == "accepted" and not accepted:
            errors.append("Acceptance requires complete labels, usable comparison pixels and two distinct named reviewers")
        results.append({"task_id": task["task_id"], "accepted": bool(accepted),
                        "unreviewed_valid_pixels_by_date": unreviewed,
                        "usable_joint_pixels": usable,
                        "uncertain_valid_pixels_by_date": uncertain, "errors": errors})
    return {"tasks": len(results), "accepted_tasks": sum(r["accepted"] for r in results),
            "tasks_with_errors": sum(bool(r["errors"]) for r in results), "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    plan = json.loads((ROOT / "data/Imagery_Data/gold/catalogs/nile-delta-reference-plan.json").read_text())
    result = inspect(plan)
    out = ROOT / "output/delta-reference-status.json"; out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("tasks", "accepted_tasks", "tasks_with_errors")}, indent=2))
    if result["tasks_with_errors"] or (args.require_complete and result["accepted_tasks"] != result["tasks"]):
        sys.exit(1)


if __name__ == "__main__":
    main()
