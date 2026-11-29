"""Audit frozen website releases on 36 Landsat-SCD pairs from Tumushuke, China."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.change_prediction import DEFAULT_RELEASE, onnx_session
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import checked_pair_mask
from nvip_imagery.yolo_pairs import digest, paired_grid

INDEX = ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl"


def select_rows():
    groups = defaultdict(list)
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["split"] == "validation":
            groups[row["spatial_group"]].append(row)
    if set(groups) != {"00", "01", "02"}:
        raise ValueError("Unexpected Landsat validation split")
    def order(row):
        return hashlib.sha256(("water-transfer-v1/" + row["pair_id"]).encode()).digest()
    return [r for group in sorted(groups) for r in sorted(groups[group], key=order)[:12]]


def load_case(row):
    rasters = []
    for key, source in (("before_path", "A"), ("after_path", "B"), ("label_path", "label")):
        path = resolve_data_path(ROOT, row[key])
        if digest(path) != row["sha256"][source]:
            raise ValueError(f"Source checksum mismatch: {row['pair_id']}")
        with Image.open(path) as im:
            rasters.append(np.array(im))
    a, b, labels = rasters
    with Image.open(resolve_data_path(ROOT, row["valid_mask_path"])) as mask:
        valid = checked_pair_mask(a, b, labels, np.asarray(mask))
    valid[:32] = valid[-32:] = False
    valid[:, :32] = valid[:, -32:] = False
    support = np.asarray(Image.fromarray(valid.astype(np.float32)).resize((256, 256), Image.Resampling.BOX)) >= 1
    truth = np.asarray(Image.fromarray(labels).resize((256, 256), Image.Resampling.NEAREST))
    return Image.fromarray(a), Image.fromarray(b), truth, support


def run(releases, out):
    if (releases / "selection.json").is_file():
        selection = json.loads((releases / "selection.json").read_text())
        sizes = {releases / "release" / f"change-{name}-v2": selection["sizes"][name]
                 for name in selection["ranking"][:3]}
    else:
        catalog = json.loads((releases / "catalog.json").read_text())
        folders = [releases / m["id"] for m in catalog["models"]]
        sizes = {p: json.loads((p / "manifest.json").read_text())["input_size"] for p in folders}
    sizes = {DEFAULT_RELEASE: json.loads((DEFAULT_RELEASE / "manifest.json").read_text())["input_size"], **sizes}
    rows = select_rows()
    result = {"index_sha256": digest(INDEX), "split": "validation", "spatial_groups": ["00", "01", "02"],
              "sample_seed": "water-transfer-v1/", "border_pixels": 32,
              "pair_ids": [r["pair_id"] for r in rows], "models": {}}
    cases = [load_case(row) for row in rows]
    for folder, input_size in sizes.items():
        weights = folder / "model.onnx"
        sha = digest(weights)
        if sha != json.loads((folder / "onnx-manifest.json").read_text())["sha256"]:
            raise ValueError("Wrong model weights")
        session = onnx_session(weights)
        counts = np.zeros((2, 3), np.int64)
        valid_total = dry_total = dry_fp = 0
        for a, b, truth, valid in cases:
            tensor, _, _ = paired_grid(a, b, input_size)
            bits = session.run(["bits"], {"images": tensor})[0]
            for idx, ref in enumerate((truth == 5, np.isin(truth, (8, 9)))):
                pred = (bits & (4 << idx)) != 0
                counts[idx] += [np.sum(pred & ref & valid), np.sum(pred & ~ref & valid), np.sum(~pred & ref & valid)]
            # Unchanged pixels have no absolute cover label in Landsat-SCD.
            known_dry = np.isin(truth, (1, 2, 3, 4, 6, 7)) & valid
            dry_fp += int(np.count_nonzero(known_dry & ((bits & 12) != 0)))
            dry_total += int(known_dry.sum())
            valid_total += int(valid.sum())
        tp, fp, fn = map(int, counts.sum(axis=0))
        result["models"][folder.name] = dict(sha256=sha, pairs=len(cases), valid_pixels=valid_total,
            directional_counts=dict(zip(("water_gain", "water_loss"), counts.tolist())),
            water_precision=tp / (tp + fp) if tp + fp else None, water_recall=tp / (tp + fn) if tp + fn else None,
            known_dry_transition_pixels=dry_total, false_water_on_known_dry=dry_fp,
            known_dry_transition_fpr=dry_fp / dry_total if dry_total else None)
        print(folder.name, result["models"][folder.name], flush=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--releases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.releases, args.out)
