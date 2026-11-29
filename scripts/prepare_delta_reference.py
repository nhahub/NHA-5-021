#!/usr/bin/env python3
"""Prepare unlabelled, georeferenced review tasks; never invent reference labels."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import rasterio
from rasterio.windows import Window, transform, bounds

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
OUT = ROOT / "data/Imagery_Data/silver/processed/delta-reference-v1"
CLASSES = {"1": "water", "2": "cultivated farmland", "3": "other vegetation",
           "4": "built surface", "5": "bare ground", "254": "uncertain", "255": "unreviewed"}


def preview(bands):
    reflectance = bands.astype(np.float32) * 0.0000275 - 0.2
    return (np.clip(reflectance / 0.3, 0, 1) ** (1 / 1.5) * 255).astype(np.uint8).transpose(1, 2, 0)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = ROOT / "data/Imagery_Data/gold/catalogs/nile-delta-landsat-pairs.json"
    records = json.loads(source.read_text())["records"]
    tasks = []
    for area in sorted({r["area"] for r in records}):
        observations = sorted([r for r in records if r["area"] == area], key=lambda r: r["year"])
        arrays, masks, profiles = [], [], []
        for row in observations:
            path = resolve_data_path(ROOT, row["path"])
            if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("Source window changed")
            with rasterio.open(path) as src:
                if src.dtypes != ("uint16",) * 9:
                    raise ValueError("Source window must preserve all native uint16 values")
                arrays.append(src.read()); profiles.append(src.profile)
            with Image.open(ROOT / "data/Imagery_Data/silver/processed/landsat-c2-delta" /
                            f"{area}_{row['year']}_valid.png") as im:
                masks.append(np.asarray(im) > 0)
        for y in range(0, 512, 128):
            for x in range(0, 512, 128):
                task_id = f"{area}_r{y//128}_c{x//128}"
                directory = OUT / task_id; directory.mkdir(exist_ok=True)
                joint = masks[0][y:y+128, x:x+128] & masks[1][y:y+128, x:x+128]
                Image.fromarray(joint.astype(np.uint8)*255).save(directory / "joint_valid.png")
                window = Window(x, y, 128, 128)
                task = {"task_id": task_id, "area": area, "window_xywh": [x, y, 128, 128],
                        "crs": "EPSG:32636", "bounds": list(bounds(window, profiles[0]["transform"])),
                        "joint_valid_pixels": int(joint.sum()), "observations": [],
                        "joint_valid_sha256": hashlib.sha256((directory / "joint_valid.png").read_bytes()).hexdigest(),
                        "status": "unreviewed", "reviewer": None, "independent_reviewer": None,
                        "reviewed_at": None, "notes": ""}
                for row, data, profile in zip(observations, arrays, profiles):
                    year = row["year"]
                    crop = data[:, y:y+128, x:x+128]
                    Image.fromarray(preview(crop[[2, 1, 0]])).save(directory / f"{year}_rgb.png")
                    Image.fromarray(preview(crop[[3, 2, 1]])).save(directory / f"{year}_infrared.png")
                    label = directory / f"{year}_landcover.tif"
                    if not label.exists():
                        label_profile = {"driver": "GTiff", "height": 128, "width": 128,
                            "count": 1, "dtype": "uint8", "crs": profile["crs"],
                            "transform": transform(window, profile["transform"]),
                            "nodata": 255, "compress": "deflate"}
                        with rasterio.open(label, "w", **label_profile) as dst:
                            dst.write(np.full((1, 128, 128), 255, dtype=np.uint8))
                            dst.update_tags(status="UNREVIEWED", classes=json.dumps(CLASSES),
                                            source_item=row["source_item"])
                    task["observations"].append({"year": year, "date": row["acquisition_datetime"],
                        "source_item": row["source_item"], "source_sha256": row["sha256"],
                        "label_path": label.relative_to(ROOT).as_posix()})
                metadata = directory / "review.json"
                if not metadata.exists():
                    metadata.write_text(json.dumps(task, indent=2) + "\n")
                elif json.loads(metadata.read_text())["observations"] != task["observations"]:
                    existing = json.loads(metadata.read_text())
                    if existing.get("status") != "unreviewed":
                        raise ValueError("Source changed underneath a reviewed task; explicit review is required")
                    for observation in task["observations"]:
                        with rasterio.open(resolve_data_path(ROOT, observation["label_path"])) as src:
                            if np.any(src.read(1) != 255):
                                raise ValueError("Preserve existing labels for review after the source change")
                    metadata.write_text(json.dumps(task, indent=2) + "\n")
                tasks.append(task)
    plan = {"purpose": "Independent reference annotation preparation; no collected ground truth yet",
            "classes": CLASSES, "source_catalog_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "task_count": len(tasks), "tasks": tasks,
            "acceptance": "Both dates labelled on joint-valid pixels; named independent review; uncertainty excluded"}
    (ROOT / "data/Imagery_Data/gold/catalogs/nile-delta-reference-plan.json").write_text(json.dumps(plan, indent=2)+"\n")
    (OUT / "README.md").write_text("""# Nile Delta reference labelling packet

64 non-overlapping paired review tiles from four 2018/2026 area pairs. Each tile
is 128 x 128 pixels at 30 m. All new label rasters start at 255 = unreviewed.
These files are templates, not ground truth or training labels.

Open the source observations and georeferenced *_landcover.tif masks in a GIS
annotation tool. Review both RGB and infrared previews; infrared colours are not
natural colour. Use the original source windows for numeric measurements.
Label each date independently: 1 water, 2 cultivated farmland, 3 other vegetation,
4 built surface, 5 bare ground, 254 uncertain, 255 unreviewed. Use uncertainty for
mixed pixels, crop/fallow ambiguity, poor registration or unreadable evidence.
Do not copy predictions or spectral thresholds into accepted reference labels.
Class similarity alone does not establish absence of all possible physical change.

joint_valid.png defines the common quality-filtered comparison area. A second
reviewer must check registration, class interpretation and disagreement. Fill
reviewer, independent_reviewer, reviewed_at, notes and status in review.json.
Only status=accepted after this review can be considered for evaluation. Record
uncertain pixels explicitly; unreviewed pixels are never unchanged pixels.
Re-running preparation preserves existing label masks and review.json files.

Run scripts/validate_delta_reference.py to inspect progress. Add --require-complete
when a downstream operation must reject incomplete reference annotations.
""", encoding="utf-8")
    print(f"Prepared {len(tasks)} paired review tasks; no reference labels were assigned.")


if __name__ == "__main__":
    main()
