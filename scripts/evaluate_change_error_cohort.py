"""Compare validation-selected models on the reserved TERRA-CD cities, once per frozen cohort."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.city_cover import directional_scores, features, load_forest
from nvip_imagery.relative_cover import predict_relative
from nvip_imagery.yolo_pairs import paired_grid


def export_tensor_model(folder):
    import onnx

    model = onnx.load(folder / "boosted.onnx")
    assert [n.op_type for n in model.graph.node] == ["TreeEnsembleClassifier", "ZipMap"]
    del model.graph.node[-1]
    del model.graph.output[:]
    model.graph.output.append(
        onnx.helper.make_tensor_value_info(
            "probability_tensor", onnx.TensorProto.FLOAT, ["N", 2]
        )
    )
    onnx.checker.check_model(model)
    onnx.save(model, folder / "relative.onnx")


def metrics(counts):
    tp, fp, fn = map(int, counts)
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
    )


def directed(fwd, rev, threshold):
    return np.where(
        (fwd >= threshold) & (fwd > rev),
        1,
        np.where((rev >= threshold) & (rev > fwd), 2, 0),
    )


def compare(pred, old, new, valid):
    gain = ~old & new & valid
    loss = old & ~new & valid
    tp = int(((pred == 1) & gain).sum() + ((pred == 2) & loss).sum())
    return [tp, int(((pred != 0) & valid).sum()) - tp, int((gain | loss).sum()) - tp]


def run(data, artifacts, dest):
    choices = json.loads((artifacts / "training.json").read_bytes())["selected"]
    boosted = json.loads((artifacts / "boosted.json").read_bytes())
    candidates = {"relative": boosted, "context": choices["vegetation"]}
    winner = max(
        candidates,
        key=lambda k: (candidates[k]["precision"] >= 0.64, candidates[k]["f1"]),
    )
    selection = json.loads((data / "selection.json").read_bytes())
    export_tensor_model(artifacts)
    models = {
        k: artifacts / v
        for k, v in [
            ("context", "vegetation.onnx"),
            ("relative", "relative.onnx"),
            ("water", "water.onnx"),
        ]
    }
    models["sentinel"] = ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx"
    sessions = {k: onnx_session(models[k]) for k in (winner, "water", "sentinel")}
    forest = load_forest()
    summary = {}
    water_errors = {}
    durations = {}
    cities = {}
    for name in selection["test"]:
        images, masks = [], []
        for filename in (name, name.replace("_2019_", "_2024_")):
            with Image.open(data / "test" / filename) as im:
                images.append(im.convert("RGB"))
            with Image.open(data / "test" / ("m_" + filename)) as im:
                masks.append(np.array(im))
        assert all(im.size == (256, 256) for im in images)
        assert all(set(np.unique(mask)) <= {0, 1, 2, 3} for mask in masks)
        grid, valid, _ = paired_grid(*images, 256)
        # This evaluation is for full-footprint co-registered RGB tiles.
        if not valid.all():
            raise ValueError(f"Incomplete footprint: {name}")
        feeds = {"before": grid[:1], "after": grid[1:]}
        start = perf_counter()
        a, b = map(features, images)
        old = directed(
            directional_scores(a, b, forest),
            directional_scores(b, a, forest),
            float(forest["decision_cut"]),
        )
        durations.setdefault("incumbent", []).append(perf_counter() - start)
        start = perf_counter()
        threshold = candidates[winner]["threshold"]
        if winner == "relative":
            new = predict_relative(sessions[winner], images, threshold)
        else:
            s = sessions[winner].run(["scores"], feeds)[0][0]
            new = directed(s[0], s[2], threshold)
        durations.setdefault(winner, []).append(perf_counter() - start)
        s = sessions["water"].run(["scores"], feeds)[0][0]
        w = directed(s[1], s[3], choices["water"]["threshold"])
        grid512, _, _ = paired_grid(*images, 512)
        flags = sessions["sentinel"].run(["bits"], {"images": grid512})[0]
        # Score each water direction independently, allowing legacy simultaneous flags.
        wa, wb = [m == 0 for m in masks]
        water_errors[name] = {}
        for model, gain, loss in [
            ("sentinel", flags & 4 != 0, flags & 8 != 0),
            ("context", w == 1, w == 2),
        ]:
            true_gain, true_loss = ~wa & wb, wa & ~wb
            flag_count = gain.astype(np.int64) + loss
            water_errors[name][model] = {
                "stable_dry_false_flags": int(flag_count[~wa & ~wb].sum()),
                "stable_water_false_flags": int(flag_count[wa & wb].sum()),
                "gain_called_loss": int((true_gain & loss).sum()),
                "loss_called_gain": int((true_loss & gain).sum()),
                "gains_missed_in_correct_direction": int((true_gain & ~gain).sum()),
                "losses_missed_in_correct_direction": int((true_loss & ~loss).sum()),
            }
        hit = ((flags & 4 != 0) & ~wa & wb).sum() + ((flags & 8 != 0) & wa & ~wb).sum()
        totals = {
            "water_sentinel": [
                int(hit),
                int((flags & 4 != 0).sum() + (flags & 8 != 0).sum() - hit),
                int((wa != wb).sum() - hit),
            ]
        }
        va, vb = [m >= 2 for m in masks]
        for key, pred, x, y in [
            ("incumbent", old, va, vb),
            (winner, new, va, vb),
            ("water_context", w, wa, wb),
        ]:
            totals[key] = compare(pred, x, y, valid)
        cities[name] = {key: metrics(v) for key, v in totals.items()}
        for key, v in totals.items():
            summary[key] = np.add(summary.get(key, [0, 0, 0]), v)
    report = dict(
        source_revision=selection["source_revision"],
        validation_candidates=candidates,
        water_validation=choices["water"],
        winner=winner,
        model_hashes={k: sha256(v.read_bytes()).hexdigest() for k, v in models.items()},
        counts={k: metrics(v) for k, v in summary.items()},
        cities=cities,
        water_error_labels=water_errors,
        median_cpu_seconds={k: float(np.median(v)) for k, v in durations.items()},
    )
    dest.write_text(json.dumps(report, indent=2) + "\n")
    print(report["counts"], report["median_cpu_seconds"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "artifacts", "dest"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    run(args.data, args.artifacts, args.dest)
