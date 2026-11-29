#!/usr/bin/env python3
"""Verify prepared DynamicEarthNet lineage and derived masks, offline.

This checks consistency with supplied labels, not their scientific correctness.
It does not fit a model or score the reserved test split.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.dynamic_earthnet import MONTHS, DAYS, checked_splits, checked_labels, read_rgb_infra, transitions, image_validity


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""): h.update(block)
    return h.hexdigest()


def main():
    catalog = ROOT / "data/Imagery_Data/gold/catalogs"
    raw = ROOT / "data/Imagery_Data/bronze/raw/dynamic-earthnet"
    index = catalog / "dynamic-earthnet-pairs-v1.jsonl"
    quality = json.loads((catalog / "dynamic-earthnet-quality-v1.json").read_text())
    if digest(index) != quality["index_sha256"]: raise ValueError("Pair index changed since preparation")
    owners = checked_splits(json.loads((raw / "monthly/DynamicEarthNet/split.json").read_text()),
                            {"train": 55, "val": 10, "test": 10})
    files = [json.loads(line) for line in (catalog / "dynamic-earthnet-files-v1.jsonl").read_text().splitlines()]
    for record in files:
        path = (raw / "monthly" / record["archive_member"]).resolve()
        if not path.is_relative_to(raw): raise ValueError("Unsafe source path")
        if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:
            raise ValueError(f"Extracted source integrity failure: {record['archive_member']}")
    observations = [json.loads(line) for line in (catalog / "dynamic-earthnet-observations-v1.jsonl").read_text().splitlines()]
    by_id = {r["observation_id"]: r for r in observations}
    if len(by_id) != len(observations): raise ValueError("Duplicate observation IDs")
    for row in observations:
        month = row["label_month_index"]
        if owners[row["aoi"]] != row["split"] or row["nominal_date"] != MONTHS[month].isoformat() or row["day_index"] != DAYS[month]:
            raise ValueError("Observation split or monthly-date mapping is inconsistent")
    pairs = [json.loads(line) for line in index.read_text().splitlines()]
    if len({r['pair_id'] for r in pairs}) != len(pairs): raise ValueError("Duplicate pair IDs")
    aoi, labels = None, None
    for n, pair in enumerate(pairs, 1):
        if pair["aoi"] != aoi:
            aoi = pair["aoi"]
            labels = checked_labels((resolve_data_path(ROOT, pair["label_array_path"])).read_bytes())
        before, after = by_id[pair["before_observation_id"]], by_id[pair["after_observation_id"]]
        if before["aoi"] != after["aoi"] or before["split"] != after["split"] or pair["split"] != owners[aoi]:
            raise ValueError("Pair crosses locations or splits")
        ia, ib = pair["before_label_index"], pair["after_label_index"]
        if not 0 <= ia < 12 or ib != ia + 12: raise ValueError("Annual pair is not the same nominal month")
        images = [read_rgb_infra((resolve_data_path(ROOT, obs["rgb_path"])).read_bytes(), (resolve_data_path(ROOT, obs["infrared_path"])).read_bytes())
                  for obs in (before, after)]
        valid = image_validity(images[0]) & image_validity(images[1])
        semantic, bits = transitions(labels[ia], labels[ib], valid)
        if int(valid.sum()) != pair["valid_pixels"]: raise ValueError("Pair validity count changed")
        for key, wanted in (("transition", semantic), ("gain_loss", bits)):
            path = resolve_data_path(ROOT, pair[key + "_path"])
            if digest(path) != pair[key + "_sha256"]: raise ValueError("Derived mask hash changed")
            with Image.open(path) as image:
                if not np.array_equal(np.asarray(image), wanted):
                    raise ValueError("Derived mask differs from ordered source label maps")
        if n % 100 == 0: print(f"Validated {n}/{len(pairs)} annual pairs", flush=True)
    result = {"status": "pass", "source_files_sha256_verified": len(files),
              "observations_checked": len(observations), "annual_pairs_recomputed": len(pairs),
              "index_sha256": digest(index), "scientific_label_accuracy_verified": False,
              "test_model_metrics_computed": False}
    out = ROOT / "output/dynamic-earthnet-verification"
    out.mkdir(parents=True, exist_ok=True)
    (out / "offline-validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
