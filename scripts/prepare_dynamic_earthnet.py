#!/usr/bin/env python3
"""Validate labelled monthly observations and derive same-month annual pairs.

Preserve the complete source ZIP. Extract only the exact labelled dates and label
arrays; keep daily unlabelled observations in the archive. Never alter originals.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.dynamic_earthnet import (CLASSES, CHANGE_BITS, MONTHS, DAYS, checked_splits,
    safe_member, read_rgb_infra, checked_labels, transitions, change_counts, array_digest, image_validity)


def sha_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def preserve(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(body).digest():
            raise ValueError(f"Existing extracted original changed: {path}")
    else:
        with path.open("xb") as target:
            target.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "data/Imagery_Data/bronze/raw/dynamic-earthnet")
    parser.add_argument("--processed", type=Path, default=ROOT / "data/Imagery_Data/silver/processed/dynamic-earthnet-v1")
    args = parser.parse_args()
    raw, processed = args.raw.resolve(), args.processed.resolve()
    catalog = ROOT / "data/Imagery_Data/gold/catalogs"
    catalog.mkdir(parents=True, exist_ok=True)
    processed.mkdir(parents=True, exist_ok=True)
    archive_path = raw / "DynamicEarthNet.zip"
    verification = json.loads((raw / "download-verification.json").read_text())
    if sha_file(archive_path) != verification["sha256"]:
        raise ValueError("Downloaded archive hash changed")
    started = time.monotonic()
    observations, pairs, files, duplicates = [], [], [], defaultdict(list)
    label_totals = {s: np.zeros(7, np.int64) for s in ("train", "val", "test")}
    transition_totals = {s: np.zeros(49, np.int64) for s in label_totals}
    excluded, warnings = [], []
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate archive member names")
        for name in names:
            safe_member(name)
        split_bytes = archive.read("DynamicEarthNet/split.json")
        splits = json.loads(split_bytes)
        owners = checked_splits(splits, {"train": 55, "val": 10, "test": 10})
        preserve(raw / "monthly/DynamicEarthNet/split.json", split_bytes)
        archive_set = set(names)
        for aoi_index, (aoi, split) in enumerate(sorted(owners.items())):
            label_name = f"DynamicEarthNet/labels/{aoi}.npy"
            label_bytes = archive.read(label_name)
            labels = checked_labels(label_bytes)
            label_path = raw / "monthly" / label_name
            preserve(label_path, label_bytes)
            files.append({"archive_member": label_name, "bytes": len(label_bytes),
                          "sha256": hashlib.sha256(label_bytes).hexdigest()})
            images = []
            per_location_observations = []
            for month, day in enumerate(DAYS):
                bodies, source_paths = [], []
                for band in ("rgb", "infra"):
                    member = f"DynamicEarthNet/{split}/{aoi}/{aoi}_{day}_{band}.jpeg"
                    if member not in archive_set:
                        raise ValueError(f"Missing exact labelled-date image: {member}")
                    body = archive.read(member)
                    destination = raw / "monthly" / member
                    preserve(destination, body)
                    files.append({"archive_member": member, "bytes": len(body),
                                  "sha256": hashlib.sha256(body).hexdigest()})
                    bodies.append(body)
                    source_paths.append(destination.relative_to(ROOT).as_posix())
                image = read_rgb_infra(*bodies)
                valid = image_validity(image)
                key = array_digest(image)
                obs_id = f"den-{aoi}-{MONTHS[month].isoformat()}"
                duplicates[key].append({"observation_id": obs_id, "aoi": aoi, "split": split})
                observation = {"observation_id": obs_id, "aoi": aoi, "split": split,
                    "nominal_date": MONTHS[month].isoformat(), "day_index": day,
                    "observation_time_utc": None, "rgb_path": source_paths[0], "infrared_path": source_paths[1],
                    "label_array_path": label_path.relative_to(ROOT).as_posix(), "label_month_index": month,
                    "shape": [1024, 1024, 4], "dtype": "uint8", "decoded_sha256": key,
                    "encoded_all_zero_pixels": int((~valid).sum()),
                    "pixels_with_any_clipped_channel": int(np.any(image == 255, axis=-1).sum()),
                    "class_counts": np.bincount(labels[month].ravel(), minlength=7).tolist(),
                    "crs": None, "spatial_footprint": None,
                    "pairing_basis": "Publisher location ID and monthly label/date mapping"}
                observations.append(observation)
                per_location_observations.append(observation)
                label_totals[split] += np.bincount(labels[month][valid], minlength=7)
                images.append(image)
            for month in range(12):
                before, after = per_location_observations[month], per_location_observations[month + 12]
                valid = image_validity(images[month]) & image_validity(images[month + 12])
                semantic, bits = transitions(labels[month], labels[month + 12], valid)
                pair_id = f"den-{aoi}-{month + 1:02d}-2018-2019"
                semantic_path = processed / "transitions" / f"{pair_id}.png"
                bits_path = processed / "gain-loss" / f"{pair_id}.png"
                for path, array in ((semantic_path, semantic), (bits_path, bits)):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    Image.fromarray(array).save(path)
                counts = np.bincount(semantic[valid], minlength=49)
                transition_totals[split] += counts
                status = "eligible_for_benchmark_experiment" if valid.any() else "excluded_no_valid_pixels"
                if not valid.any(): excluded.append(pair_id)
                if valid.mean() < 0.95: warnings.append({"pair_id": pair_id, "valid_fraction": float(valid.mean())})
                pairs.append({"pair_id": pair_id, "aoi": aoi, "split": split, "status": status,
                    "before_observation_id": before["observation_id"], "after_observation_id": after["observation_id"],
                    "before_date": before["nominal_date"], "after_date": after["nominal_date"],
                    "before_rgb_path": before["rgb_path"], "before_infrared_path": before["infrared_path"],
                    "after_rgb_path": after["rgb_path"], "after_infrared_path": after["infrared_path"],
                    "label_array_path": before["label_array_path"], "before_label_index": month,
                    "after_label_index": month + 12, "transition_path": semantic_path.relative_to(ROOT).as_posix(),
                    "gain_loss_path": bits_path.relative_to(ROOT).as_posix(),
                    "transition_sha256": sha_file(semantic_path), "gain_loss_sha256": sha_file(bits_path),
                    "valid_pixels": int(valid.sum()), "transition_counts": counts.tolist(),
                    "gain_loss_counts": change_counts(bits), "same_nominal_month": True,
                    "registration_status": "publisher_aligned_grid; independent audit pending"})
            print(f"Prepared {aoi_index + 1}/75 locations: {aoi} ({split})", flush=True)
    collision_groups = [v for v in duplicates.values() if len(v) > 1]
    cross_split = [v for v in collision_groups if len({item['split'] for item in v}) > 1]
    for name, rows in (("dynamic-earthnet-observations-v1.jsonl", observations),
                       ("dynamic-earthnet-pairs-v1.jsonl", pairs),
                       ("dynamic-earthnet-files-v1.jsonl", files)):
        (catalog / name).write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows), encoding="utf-8")
    report = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "processing_version": "dynamic-earthnet-v1",
        "archive": verification, "monthly_observations": len(observations), "annual_pairs": len(pairs),
        "monthly_extracted_source_files": len(files) + 1, "location_counts": {s: len(v) for s, v in splits.items()},
        "pair_counts": dict(Counter(p["split"] for p in pairs)), "excluded_pair_ids": excluded,
        "exact_decoded_duplicate_groups": collision_groups, "cross_split_exact_image_collisions": cross_split,
        "low_valid_fraction_warnings": warnings,
        "valid_monthly_label_counts": {s: v.tolist() for s, v in label_totals.items()},
        "annual_transition_counts": {s: v.tolist() for s, v in transition_totals.items()},
        "classes": dict(enumerate(CLASSES)), "semantic_transition_encoding": "before_class * 7 + after_class; 255 invalid",
        "gain_loss_bits": CHANGE_BITS, "vegetation_classes": [1, 2], "water_class": 5,
        "wetlands_handling": "Kept separate; not silently treated as water or vegetation",
        "source_originals_modified": False, "split_basis": "Original split.json; complete location grouping",
        "quality_status": "blocked_cross_split_duplicates" if cross_split else "prepared_for_registration_audit",
        "index_sha256": sha_file(catalog / "dynamic-earthnet-pairs-v1.jsonl"),
        "processing_code_sha256": {p.relative_to(ROOT).as_posix(): sha_file(p) for p in
            (Path(__file__), ROOT / "src/nvip_imagery/dynamic_earthnet.py")},
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "limitations": ["Compressed JPEG inputs are not calibrated surface reflectance",
            "Only monthly images are decoded/shape-checked; every archive member has ZIP CRC verification",
            "All-zero padding exclusion is not a cloud/shadow QA mask",
            "Nominal frame dates may include gap-filled pixels from other acquisition dates",
            "CRS, exact acquisition times and geographic footprints unavailable in this processed release",
            "No claim of geographic independence beyond location IDs and the separately reported image audits",
            "Label inspection includes held-out files for integrity, not model selection or tuning",
            "Cross-dataset performance and researcher-facing accuracy remain unmeasured"]}
    (catalog / "dynamic-earthnet-quality-v1.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("monthly_observations", "annual_pairs", "pair_counts",
        "quality_status", "elapsed_seconds")}), flush=True)
    if cross_split:
        raise ValueError("Resolve duplicate imagery across splits before training")


if __name__ == "__main__":
    main()
