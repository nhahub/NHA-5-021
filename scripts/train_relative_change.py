"""Train a paired boosted-tree candidate with crop context and scene-relative color evidence."""

from pathlib import Path
import argparse
import json

import numpy as np
from catboost import CatBoostClassifier
from train_city_cover import pair
from collect_city_cover_cases import city
from nvip_imagery.relative_cover import relative_features, vector


def run(base, extra, out):
    rng = np.random.default_rng(1071)
    out.mkdir(exist_ok=True)
    manifest = json.loads((extra / "selection.json").read_bytes())
    train = [
        (base, n) for n in json.loads((base / "expanded-training.json").read_bytes())
    ]
    train.extend((extra, n) for n in manifest["new_train"])
    val = json.loads((base / "cohorts.json").read_bytes())["validation"]
    sets = [
        {city(n) for _, n in train},
        {city(n) for n in val},
        {city(n) for n in manifest["test"]},
    ]
    if any(sets[i] & sets[j] for i, j in ((0, 1), (0, 2), (1, 2))):
        raise ValueError("City overlap")
    x = []
    y = []
    for folder, n in train:
        imgs, labels = pair(folder, "train", n)
        a, b = map(relative_features, imgs)
        ga, gb = [m == 1 for m in labels]
        ids = rng.choice(ga.size, 3300, replace=False)
        for f, t, old, new in [(a, b, ga, gb), (b, a, gb, ga)]:
            x.append(vector(f, t)[ids])
            y.append((~old & new).ravel()[ids])
    model = CatBoostClassifier(
        iterations=480,
        depth=7,
        learning_rate=0.12,
        loss_function="Logloss",
        task_type="GPU",
        devices="0",
        gpu_ram_part=0.25,
        random_seed=1071,
        thread_count=4,
        verbose=False,
        allow_writing_files=False,
    )
    model.fit(np.concatenate(x), np.concatenate(y).astype(np.int32))
    model.save_model(str(out / "boosted.cbm"))
    model.save_model(str(out / "boosted.onnx"), format="onnx")
    cuts = np.arange(0.10, 0.81, 0.01)
    counts = np.zeros((len(cuts), 3), dtype=np.int64)
    for n in val:
        imgs, labels = pair(base, "test", n)
        a, b = map(relative_features, imgs)
        ca, cb = [(m == 1).ravel() for m in labels]
        f = model.predict_proba(vector(a, b))[:, 1]
        r = model.predict_proba(vector(b, a))[:, 1]
        for i, t in enumerate(cuts):
            gain = (f >= t) & (f > r)
            loss = (r >= t) & (r > f)
            tp = (gain & ~ca & cb).sum() + (loss & ca & ~cb).sum()
            counts[i] += [tp, gain.sum() + loss.sum() - tp, (ca != cb).sum() - tp]
    options = []
    for t, (tp, fp, fn) in zip(cuts, counts):
        options.append(
            dict(
                threshold=float(t),
                precision=tp / max(1, tp + fp),
                recall=tp / max(1, tp + fn),
                f1=2 * tp / max(1, 2 * tp + fp + fn),
            )
        )
    eligible = [v for v in options if v["precision"] >= 0.64]
    best = max(eligible or options, key=lambda v: v["f1"])
    (out / "boosted.json").write_text(json.dumps(best, indent=2))
    print(best, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("base", "extra", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    run(a.base, a.extra, a.out)
