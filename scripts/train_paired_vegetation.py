"""Evaluate an RGB classifier trained directly on signed vegetation transitions."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from train_city_cover import features, pack, pair
from train_urban_water import temporal


def fit(root, names):
    rng = np.random.default_rng(618)
    samples, labels = [], []
    for name in names:
        images, masks = pair(root, "train", name)
        a, b = map(features, images)
        ca, cb = [m == 1 for m in masks]
        ids = rng.choice(ca.size, min(4500, ca.size), replace=False)
        for x, y, old, new in ((a, b, ca, cb), (b, a, cb, ca)):
            samples.append(temporal(x, y)[ids])
            labels.append((~old & new).ravel()[ids])
    forest = ExtraTreesClassifier(
        n_estimators=30, max_depth=17, min_samples_leaf=12, random_state=618, n_jobs=4
    )
    return forest.fit(np.concatenate(samples), np.concatenate(labels))


def score(model, root, names, cuts):
    counts = np.zeros((len(cuts), 3), dtype=np.int64)
    for name in names:
        imgs, masks = pair(root, "test", name)
        a, b = map(features, imgs)
        ca, cb = [(m == 1).ravel() for m in masks]
        fwd = model.predict_proba(temporal(a, b))[:, 1]
        rev = model.predict_proba(temporal(b, a))[:, 1]
        true_gain = ~ca & cb
        true_loss = ca & ~cb
        for i, t in enumerate(cuts):
            gain = (fwd >= t) & (fwd > rev)
            loss = (rev >= t) & (rev > fwd)
            tp = (gain & true_gain).sum() + (loss & true_loss).sum()
            counts[i] += [
                tp,
                gain.sum() + loss.sum() - tp,
                true_gain.sum() + true_loss.sum() - tp,
            ]
    return [
        dict(
            tp=int(tp),
            fp=int(fp),
            fn=int(fn),
            precision=tp / max(1, tp + fp),
            recall=tp / max(1, tp + fn),
        )
        for tp, fp, fn in counts
    ]


def run(root, expansion, fresh, output):
    groups = json.loads((root / "cohorts.json").read_bytes())
    names = json.loads(expansion.read_bytes())
    forest = fit(root, names)
    cuts = np.arange(0.05, 0.91, 0.025)
    val = score(forest, root, groups["validation"], cuts)
    eligible = [i for i, v in enumerate(val) if v["precision"] >= 0.60]
    i = max(eligible, key=lambda i: val[i]["recall"])
    new_names = json.loads((fresh / "selection.json").read_bytes())
    test = score(forest, fresh, new_names, [cuts[i]])[0]
    output.write_text(
        json.dumps(
            dict(
                training=names,
                test_cities=new_names,
                validation=val[i],
                threshold=cuts[i],
                test=test,
            ),
            indent=2,
        )
    )
    np.savez_compressed(
        output.with_suffix(".npz"), decision_cut=cuts[i], **pack(forest)
    )
    print("threshold", cuts[i], "validation", val[i], "new cities", test)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "expanded_training", "fresh", "output"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    run(a.root, a.expanded_training, a.fresh, a.output)
