"""Compare transit classifiers with nested, physical-star-grouped training folds."""

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import sklearn
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score
from sklearn.model_selection import ParameterGrid, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from compare_gold_transits import ROOT, prepare, summarize
from lightcurve_identity import IDENTIFIERS


def local_morphology(profile, observed, duty_cycle):
    """Measure shape within a single scaled local view, using observed bins only."""
    coordinate = (np.arange(len(profile)) + 0.5) * 2 / len(profile) - 1
    # Gold local views extend to three durations or half a period, whichever is shorter.
    radius = np.abs(coordinate) / max(1 / 6, duty_cycle)
    core = radius <= 0.6
    edge = (radius > 0.6) & (radius <= 1.05)
    background = (radius >= 1.35) & (radius <= 2.7)

    def values(region):
        return profile[region & observed]

    def median(region):
        bins = values(region)
        return np.median(bins) if len(bins) >= 3 else np.nan

    reference = median(background)
    depth = reference - median(core)
    background_bins = values(background)
    noise = 1.4826 * np.median(np.abs(background_bins - reference)) if len(background_bins) >= 3 else np.nan
    amplitude = max(abs(depth), 0.1)
    left = edge & (coordinate < 0)
    right = edge & (coordinate > 0)
    return np.array([
        np.clip(depth / max(noise, 0.1), -40, 40),
        np.clip((reference - median(edge)) / amplitude, -4, 4),
        np.clip(abs(median(left) - median(right)) / amplitude, 0, 4),
        np.clip(abs(median(background & (coordinate < 0)) - median(background & (coordinate > 0))) / amplitude, 0, 4),
    ])


def grouped_folds(missions, labels, groups, count, seed):
    strata = np.array([f"{mission}:{int(label)}" for mission, label in zip(missions, labels)])
    expected = set(strata)
    if len(expected) != 2 * len(set(missions)):
        raise ValueError("Each mission requires both classes")
    splitter = StratifiedGroupKFold(n_splits=count, shuffle=True, random_state=seed)
    folds = list(splitter.split(np.zeros(len(labels)), strata, groups))
    seen = np.zeros(len(labels), dtype=int)
    for fit, check in folds:
        if set(groups[fit]) & set(groups[check]):
            raise ValueError("A physical star crosses the fold")
        if set(strata[fit]) != expected or set(strata[check]) != expected:
            raise ValueError("Every fold must include both classes for each mission")
        seen[check] += 1
    if not np.all(seen == 1):
        raise ValueError("Each signal must get one out-of-fold prediction")
    return folds


def macro_average_precision(missions, labels, scores):
    return float(np.mean([
        average_precision_score(labels[missions == mission], scores[missions == mission])
        for mission in np.unique(missions)
    ]))


def estimator(kind, hyperparameters, seed):
    if kind == "pca_logistic":
        return make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
            StandardScaler(),
            PCA(n_components=hyperparameters["variance"], svd_solver="full"),
            LogisticRegression(C=hyperparameters["C"], class_weight="balanced", max_iter=3000),
        )
    if kind == "catalog_svm":
        model = SVC(gamma="scale", class_weight="balanced", **hyperparameters)
    elif kind in {"shape_boosting", "morphology_boosting"}:
        model = HistGradientBoostingClassifier(
            random_state=seed, early_stopping=False, class_weight="balanced", **hyperparameters
        )
    else:
        raise ValueError(f"Unknown transit candidate {kind}")
    return make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
        StandardScaler(),
        model,
    )


def fit_candidate(name, features, missions, labels, groups, protocol, seed, key):
    scores = np.full(len(labels), np.nan)
    fits = []
    outer_folds = grouped_folds(missions, labels, groups, protocol["outer_folds"], seed)
    fold_ids = np.full(len(labels), -1)
    start = perf_counter()
    for fold_id, (fit, check) in enumerate(outer_folds):
        inner_folds = grouped_folds(
            missions[fit], labels[fit], groups[fit], protocol["inner_folds"], seed + fold_id
        )
        options = []
        for parameters in ParameterGrid(protocol["parameter_grids"][name]):
            inner_scores = np.full(len(fit), np.nan)
            for inner_fit, inner_check in inner_folds:
                model = estimator(name, parameters, seed)
                model.fit(features[fit[inner_fit]], labels[fit[inner_fit]])
                inner_scores[inner_check] = model.decision_function(features[fit[inner_check]])
            ap = macro_average_precision(missions[fit], labels[fit], inner_scores)
            options.append((ap, parameters))
        best_ap, best_parameters = max(options, key=lambda option: option[0])
        model = estimator(name, best_parameters, seed)
        model.fit(features[fit], labels[fit])
        scores[check] = model.decision_function(features[check])
        fold_ids[check] = fold_id
        fits.append({
            "fold": fold_id, "training_signals": len(fit), "scored_signals": len(check),
            "inner_macro_average_precision": best_ap, "parameters": best_parameters,
        })
    if not np.isfinite(scores).all() or np.any(fold_ids < 0):
        raise ValueError(f"Incomplete out-of-fold predictions for {name}")
    assignment = pd.DataFrame({"signal_id": key, "fold": fold_ids}).to_csv(index=False, lineterminator="\n")
    return scores, {
        "folds": fits,
        "fold_assignment_sha256": hashlib.sha256(assignment.encode()).hexdigest(),
        "elapsed_seconds": perf_counter() - start,
    }


def run(gold, out, protocol_path):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("Keep generated arrays and predictions outside the repository")
    out.mkdir(parents=True, exist_ok=True)
    protocol_bytes = protocol_path.read_bytes()
    protocol = json.loads(protocol_bytes)
    if protocol["source_split"] != "train":
        raise ValueError("This evaluation may only score training-split stars")
    meta, shapes = prepare(gold, IDENTIFIERS, out, splits=("train",))
    if not meta.split.eq("train").all() or meta.signal_id.duplicated().any():
        raise ValueError("The development panel contains disallowed, or repeated, signals")
    with np.load(out / "reference-panel.npz", allow_pickle=False) as panel:
        if not np.array_equal(panel["ids"], meta.signal_id.to_numpy()):
            raise ValueError("The feature and identity records differ")
        local = panel["local"]
    if len(local) != len(meta):
        raise ValueError("The local view count differs from the development panel")
    # The shipped features store log10 of duration in hours and period in days.
    duty = np.power(10, shapes[:, 1] - shapes[:, 0]) / 24
    morphology = np.stack([
        local_morphology(values, mask.astype(bool), ratio)
        for (values, mask), ratio in zip(local, duty)
    ])
    features = {
        "catalog_svm": shapes[:, :5],
        "shape_boosting": shapes,
        "morphology_boosting": np.column_stack((shapes, morphology)),
    }
    missions = meta.mission.to_numpy(dtype=str)
    labels = meta.label.eq("planet").to_numpy()
    groups = meta.physical_group.to_numpy(dtype=str)
    report = {
        "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "development_manifest_sha256": hashlib.sha256((out / "development.csv").read_bytes()).hexdigest(),
        "environment": {"numpy": np.__version__, "scikit_learn": sklearn.__version__},
        "scored_source_split": "train",
        "holdout_predictions": 0,
        "cohort": {
            mission: {
                "signals": int(np.sum(missions == mission)),
                "positives": int(np.sum((missions == mission) & labels)),
                "physical_stars": int(len(set(groups[missions == mission]))),
            }
            for mission in np.unique(missions)
        },
        "seeds": {},
    }
    predictions = meta[["signal_id", "mission", "physical_group", "label"]].copy()
    for seed in protocol["seeds"]:
        per_seed = {}
        baseline = None
        for name, x in features.items():
            scores, fit_info = fit_candidate(name, x, missions, labels, groups, protocol, seed, meta.signal_id)
            if baseline is None:
                baseline = scores
            predictions[f"{name}_{seed}"] = scores
            per_seed[name] = {
                **fit_info,
                "macro_average_precision": macro_average_precision(missions, labels, scores),
                "by_mission": summarize(meta, scores, baseline),
            }
            print(f"Seed {seed} {name}: macro AP {per_seed[name]['macro_average_precision']:.4f}", flush=True)
        report["seeds"][str(seed)] = per_seed
    predictions.to_csv(out / "development-predictions.csv", index=False, lineterminator="\n")
    (out / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--protocol", required=True, type=Path)
    options = parser.parse_args()
    run(options.gold, options.out, options.protocol)
