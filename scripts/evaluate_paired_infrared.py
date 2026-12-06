"""Train signed change detectors on matched DynamicEarthNet samples and report every test location."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from train_city_cover import pack


def vectors(first, second):
    return np.column_stack((first, second, second - first))


def decisions(fwd, rev, threshold):
    return (fwd >= threshold) & (fwd > rev), (rev >= threshold) & (rev > fwd)


def stats(pred, truth):
    gain, loss = pred
    inc, dec = truth
    tp = int(np.sum(gain & inc) + np.sum(loss & dec))
    flagged = int(gain.sum() + loss.sum())
    actual = int(inc.sum() + dec.sum())
    return dict(
        tp=tp,
        fp=flagged - tp,
        fn=actual - tp,
        precision=tp / max(1, flagged),
        recall=tp / max(1, actual),
        f1=2 * tp / max(1, flagged + actual),
    )


def run(cache, catalog, folder):
    data = dict(np.load(cache, allow_pickle=False))
    rows = [
        r
        for r in map(json.loads, catalog.read_text().splitlines())
        if r["status"] == "eligible_for_benchmark_experiment"
    ]
    locations = np.array([r["aoi"] for r in rows])
    result = {}
    for fields, mode in [(8, "RGB"), (12, "RGB_NIR")]:
        result[mode] = {}
        a, b = [data["train" + str(i)][:, :fields] for i in range(2)]
        x = np.vstack((vectors(a, b), vectors(b, a)))
        for cover, key in [(1, "vegetation"), (2, "water")]:
            ca, cb = [data["train" + str(i)] == cover for i in (2, 3)]
            y = np.concatenate((~ca & cb, ca & ~cb))
            model = ExtraTreesClassifier(
                n_estimators=24,
                max_depth=16,
                min_samples_leaf=12,
                n_jobs=4,
                random_state=19,
            )
            model.fit(x, y)
            report = {}
            for split in ("val", "test"):
                a1, b1 = [data[split + str(i)][:, :fields] for i in (0, 1)]
                ca, cb = [data[split + str(i)] == cover for i in (2, 3)]
                true = (~ca & cb, ca & ~cb)
                fwd = model.predict_proba(vectors(a1, b1))[:, 1]
                rev = model.predict_proba(vectors(b1, a1))[:, 1]
                if split == "val":
                    scores = [
                        (stats(decisions(fwd, rev, t), true)["f1"], t)
                        for t in np.arange(0.025, 0.901, 0.025)
                    ]
                    _, threshold = max(scores)
                pred = decisions(fwd, rev, threshold)
                overall = stats(pred, true)
                regions = {}
                for loc in np.unique(locations[data[split + "4"]]):
                    mask = locations[data[split + "4"]] == loc
                    regions[loc] = stats(
                        tuple(p[mask] for p in pred), tuple(v[mask] for v in true)
                    )
                report[split] = dict(overall=overall, locations=regions)
            report["threshold"] = threshold
            if mode == "RGB_NIR":
                np.savez_compressed(
                    folder / ("paired-nir-" + key + ".npz"),
                    decision_cut=threshold,
                    **pack(model),
                )
            result[mode][key] = report
            print(
                mode,
                key,
                report["val"]["overall"],
                report["test"]["overall"],
                flush=True,
            )
    (folder / "paired-spectral-scores.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("cache", "catalog", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    run(a.cache, a.catalog, a.out)
