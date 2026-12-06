"""Replay the frozen 2019/2024 TERRA-CD cohort with the web model's signed change bits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.yolo_pairs import paired_grid, bits_from_cover


def evaluate(release, products, cohort):
    size = json.loads((release / "manifest.json").read_text())["input_size"]
    session = onnx_session(release / "model.onnx")
    totals = np.zeros((4, 3), dtype=np.int64)
    dry_pixels = false_water = 0
    for pair in cohort:
        frames, labels = [], []
        for year in ("2019", "2024"):
            name = pair["earlier"].replace("_2019_", f"_{year}_")
            for filename in (name, "m_" + name):
                path = products / filename
                if sha256(path.read_bytes()).hexdigest() != pair["files"][filename]:
                    raise ValueError(f"Invalid product hash for {filename}")
                with Image.open(path) as image:
                    if filename == name:
                        frames.append(image.convert("RGB"))
                    else:
                        labels.append(image.copy())
        data, support, _ = paired_grid(*frames, size)
        bits = session.run(["bits"], {"images": data})[0]
        shape = (bits.shape[1], bits.shape[0])
        valid = np.asarray(Image.fromarray(support.astype("float32")).resize(shape, Image.Resampling.BOX)) >= 1
        covers = []
        for mask in labels:
            classes = np.asarray(mask.resize(shape, Image.Resampling.NEAREST))
            if not set(np.unique(classes)) <= {0, 1, 2, 3}:
                raise ValueError("Unexpected TERRA-CD class ID")
            covers.append(np.take([2, 0, 1, 1], classes))
        truth = bits_from_cover(*covers)
        for j, flag in enumerate((1, 2, 4, 8)):
            measured, actual = (bits & flag) != 0, (truth & flag) != 0
            totals[j] += [np.sum(valid & measured & actual), np.sum(valid & measured & ~actual),
                          np.sum(valid & ~measured & actual)]
        dry = valid & (covers[0] != 2) & (covers[1] != 2)
        dry_pixels += int(dry.sum())
        false_water += int(np.sum(dry & ((bits & 12) != 0)))
    true, extra, missed = totals[2:].sum(axis=0)
    return dict(water_precision=true / max(1, true + extra), water_recall=true / max(1, true + missed),
                dry_fpr=false_water / max(1, dry_pixels), counts_tp_fp_fn=totals.tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("release", "products", "selection"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.release, args.products, json.loads(args.selection.read_bytes())), indent=2))
