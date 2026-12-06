"""Compare raw and corroborated directional predictions from the same frozen ONNX model."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.change_prediction import ChangePredictor
from nvip_imagery.yolo_pairs import bits_from_cover, paired_grid, reference_pair


def corroborate_change(inputs, bits, table):
    """Keep a directional flag only when learned single-date color evidence increases toward that cover."""
    side = (bits.shape[1], bits.shape[0])
    scores = []
    for frame in inputs:
        rgb = Image.fromarray(frame.transpose(1, 2, 0)).resize(
            side, Image.Resampling.BOX
        )
        red, green, blue = np.asarray(rgb).transpose(2, 0, 1) // 16
        scores.append(table[:, red, green, blue].astype(np.int16))
    supported = bits.copy()
    for cover, gain, loss in ((1, 1, 2), (2, 4, 8)):
        earlier, later = scores[0][cover], scores[1][cover]
        supported[(later <= earlier) | (later < 64)] &= np.uint8(255 ^ gain)
        supported[(earlier <= later) | (earlier < 64)] &= np.uint8(255 ^ loss)
    return supported


def examples(source, products, model):
    if source == "terra":
        for name in json.loads((products / "selection.json").read_text()):
            frames, covers = [], []
            for year in ("2019", "2024"):
                file = name.replace("_2019_", f"_{year}_")
                with Image.open(products / file) as im:
                    frames.append(im.convert("RGB"))
                with Image.open(products / ("m_" + file)) as im:
                    cover = np.asarray(
                        im.resize((model.grid, model.grid), Image.Resampling.NEAREST)
                    )
                    covers.append(np.take([2, 0, 1, 1], cover))
            if frames[0].width != frames[0].height:
                raise ValueError("Expected a square TERRA tile")
            data, support, _ = paired_grid(*frames, model.size)
            valid = (
                np.asarray(
                    Image.fromarray(support.astype("float32")).resize(
                        (model.grid, model.grid), Image.Resampling.BOX
                    )
                )
                >= 1
            )
            yield name, data, covers, valid
    else:
        path = ROOT / "data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl"
        for row in map(json.loads, path.read_text().splitlines()):
            if (
                row["split"] != source
                or row["status"] != "eligible_for_benchmark_experiment"
            ):
                continue
            data, _ = reference_pair(products, row, model.size)
            _, covers = reference_pair(products, row, model.grid)
            yield row["pair_id"], data, covers, (covers != 255).all(axis=0)


def score(bits, truth, covers, valid):
    counts = []
    for flag in (1, 2, 4, 8):
        predicted, actual = bits & flag != 0, truth & flag != 0
        counts.extend(
            [
                np.sum(valid & predicted & actual),
                np.sum(valid & predicted & ~actual),
                np.sum(valid & ~predicted & actual),
            ]
        )
    dry = (covers[0] != 2) & (covers[1] != 2) & valid
    counts.extend([np.sum(dry & (bits & 12 != 0)), dry.sum()])
    return np.array(counts)


def evaluate(source, products, model_id, candidate):
    release = ROOT / "AI/models/rgb-change-v2"
    model = ChangePredictor(release / model_id, runtime="onnx")
    table = np.load(candidate, allow_pickle=False)
    sums = {name: np.zeros(14, dtype=np.int64) for name in ("original", "corroborated")}
    cases = []
    for name, data, covers, valid in examples(source, products, model):
        cases.append(name)
        truth = bits_from_cover(*covers)
        raw = model._forward(data)
        sums["original"] += score(raw, truth, covers, valid)
        sums["corroborated"] += score(
            corroborate_change(data, raw, table), truth, covers, valid
        )
    if not cases:
        raise ValueError("Empty cohort")
    metrics = {}
    for mode, counts in sums.items():
        result = {
            "dry_fpr": float(counts[-2] / max(1, counts[-1])),
            "counts": counts.tolist(),
        }
        for key, offset in (("vegetation", 0), ("water", 6)):
            tp, fp, fn = counts[offset : offset + 6].reshape(2, 3).sum(axis=0)
            result[key] = {
                "precision": tp / max(1, tp + fp),
                "recall": tp / max(1, tp + fn),
            }
        metrics[mode] = result
    return dict(
        model=model_id,
        source=source,
        cases=cases,
        metrics=metrics,
        weights=model.artifact_sha256,
        evidence_sha256=hashlib.sha256((candidate).read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["terra", "val", "test"])
    parser.add_argument("products", type=Path)
    parser.add_argument("model")
    parser.add_argument("output", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    result = evaluate(args.source, args.products, args.model, args.candidate)
    args.output.write_text(json.dumps(result, indent=2))
    print(result["metrics"])
