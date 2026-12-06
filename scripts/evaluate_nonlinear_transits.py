"""Evaluate a nonlinear transit measurement model using star-group splits and unseen TESS stars."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import GroupShuffleSplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.inference import Classifier
from AI.transit import numeric_features


def confusion(labels, scores):
    positive = np.asarray(scores) >= 0
    return dict(
        tp=int(sum(labels & positive)),
        tn=int(sum(~labels & ~positive)),
        fp=int(sum(~labels & positive)),
        fn=int(sum(labels & ~positive)),
    )


def run(external, output):
    targets = pd.read_parquet(ROOT / "data/lightcurves/bronze/targets.parquet")
    rows = targets[targets.label.isin(["planet", "not_planet"])]
    groups = rows.split_group.drop_duplicates().to_numpy()

    def partition(values, fraction):
        return next(
            GroupShuffleSplit(n_splits=1, test_size=fraction, random_state=42).split(
                values, groups=values
            )
        )

    train, rest = partition(groups, 0.4)
    val, test = partition(groups[rest], 0.5)
    subsets = dict(
        train=set(groups[train]),
        validation=set(groups[rest][val]),
        test=set(groups[rest][test]),
    )
    samples = {key: [] for key in subsets}
    seen = {}
    for r in rows.itertuples():
        group = next(k for k in subsets if r.split_group in subsets[k])
        if seen.setdefault((r.mission, r.star_id), group) != group:
            raise ValueError("Star crosses partitions")
        try:
            f = numeric_features(r.mission, r.period_days, r.duration_hr, r.depth_ppm)
        except ValueError:
            continue
        samples[group].append((f, r.label == "planet"))
    outside = json.loads(external.read_bytes())
    if any(("TESS", r["tic"]) in seen for r in outside):
        raise ValueError("External star overlaps a labeled record")
    samples["outside"] = [
        (
            numeric_features("TESS", r["period"], r["duration"], r["depth"]),
            r["positive"],
        )
        for r in outside
    ]
    arrays = {
        k: (np.stack([r[0] for r in v]), np.array([r[1] for r in v]))
        for k, v in samples.items()
    }
    model = GradientBoostingClassifier(
        n_estimators=100, max_depth=2, min_samples_leaf=20, random_state=42
    )
    model.fit(*arrays["train"])
    incumbent = Classifier("tabular")
    results = {}
    for k in ("validation", "test", "outside"):
        x, y = arrays[k]
        results[k] = dict(
            incumbent=confusion(y, [incumbent.score(r) for r in x]),
            candidate=confusion(y, model.decision_function(x)),
        )
    output.write_text(json.dumps(results, indent=2))
    print(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("external", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.external, args.output)
