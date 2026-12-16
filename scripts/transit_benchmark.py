"""Train-only transit benchmark. Prepare with the astronomy stack, fit neural
models with transit_networks.py, then summarize with the astronomy stack."""
import argparse
from transit_storage import save_predictions
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss, precision_score, recall_score

from compare_gold_transits import ROOT, prepare
from evaluate_transit_development import fit_candidate, grouped_folds
from lightcurve_identity import IDENTIFIERS

PROTOCOL = ROOT / "AI/evaluations/2026-12-11/transit-development-protocol.json"
SEEDS = (41, 42, 43)
CLASSICAL = ("catalog_svm", "pca_logistic", "shape_boosting")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(gold):
    rows = pd.read_parquet(gold / "signals.parquet")
    if rows.signal_id.duplicated().any() or rows.array.duplicated().any():
        raise ValueError("Duplicate identifier or array reference")
    usable = rows[~rows.split_conflict & rows.split.isin(["train", "validation", "test"])]
    if usable.groupby("physical_group").split.nunique().gt(1).any():
        raise ValueError("A physical star crosses scored partitions")
    if usable.groupby("array_sha256").split.nunique().gt(1).any():
        raise ValueError("Identical signal bytes cross partitions")
    for row in rows.itertuples():
        path = (gold / row.array).resolve()
        if not path.is_relative_to(gold.resolve()) or digest(path) != row.array_sha256:
            raise ValueError(f"Integrity failure for {row.signal_id}")
    return {"signals_sha256": digest(gold / "signals.parquet"), "verified_arrays": len(rows),
            "quarantined": int(rows.split_conflict.sum()), "unresolved": int(rows.label.eq("to_score").sum()),
            "scored_star_overlap": 0, "scored_array_overlap": 0}


def fold_arrays(groups, missions, labels):
    assignments = {}
    for seed in SEEDS:
        outer = np.full(len(groups), -1)
        inner = np.full((4, len(groups)), -1)
        for i, (fit, check) in enumerate(grouped_folds(missions, labels, groups, 4, seed)):
            outer[check] = i
            for j, (_, valid) in enumerate(grouped_folds(missions[fit], labels[fit], groups[fit], 3, seed+i)):
                inner[i, fit[valid]] = j
        assignments[f"outer{seed}"] = outer
        assignments[f"inner{seed}"] = inner
    return assignments


def prepare_panel(gold, out):
    check = audit(gold)
    print("Verified", check, flush=True)
    meta, x = prepare(gold, IDENTIFIERS, out, splits=("train",))
    if not meta.split.eq("train").all() or not meta.label.isin(["planet", "not_planet"]).all():
        raise ValueError("Resolved training rows only")
    missions = meta.mission.to_numpy(dtype=str)
    labels = meta.label.eq("planet").to_numpy()
    groups = meta.physical_group.to_numpy(dtype=str)
    assignments = fold_arrays(groups, missions, labels)
    np.savez_compressed(out / "folds.npz", **assignments, x=x, missions=missions, groups=groups,
                        labels=labels, ids=meta.signal_id.to_numpy(dtype=str))
    check.update(development_sha256=digest(out / "development.csv"), protocol_sha256=digest(PROTOCOL),
                 identity_sha256=digest(IDENTIFIERS), numpy=np.__version__, sklearn=sklearn.__version__,
                 folds_sha256=digest(out / "folds.npz"), views_sha256=digest(out / "reference-panel.npz"))
    (out / "audit.json").write_text(json.dumps(check, indent=2)+"\n")
    print(meta.groupby(["mission", "label"]).size(), flush=True)


def classical(out):
    protocol = json.loads(PROTOCOL.read_text())
    protocol["parameter_grids"]["pca_logistic"] = {"variance": [.9, .99], "C": [.1, 1, 10]}
    with np.load(out / "folds.npz", allow_pickle=False) as f:
        x, m, y, groups, ids = [f[key] for key in ("x", "missions", "labels", "groups", "ids")]
    for name in CLASSICAL:
        for seed in SEEDS:
            scores, info = fit_candidate(name, x[:, :5] if name == "catalog_svm" else x, m, y, groups,
                                         protocol, seed, ids)
            save_predictions(out / f"{name}-{seed}.npz", ids=ids, scores=scores, info=json.dumps(info))
            print(name, seed, info["elapsed_seconds"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "classical", "summarize"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--gold", type=Path)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT):
        raise ValueError("Keep all arrays and predictions outside Git")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.mode == "prepare":
        if args.gold is None:
            parser.error("prepare needs --gold")
        prepare_panel(args.gold, args.out)
    elif args.mode == "classical":
        classical(args.out)
    else:
        summarize(args.out)


def paired_gain(labels, decisions, baseline, groups):
    """Resample whole stars; average paired differences across seeds inside each resample."""
    unique, inv = np.unique(groups, return_inverse=True)
    differences = (decisions.astype(float)-baseline.astype(float)).mean(axis=0)
    rng = np.random.default_rng(20261215)
    weights = rng.multinomial(len(unique), np.full(len(unique), 1/len(unique)), size=2000)
    fractions = []
    for label in (True, False):
        mask = labels == label
        counts = np.bincount(inv[mask], minlength=len(unique))
        change = np.bincount(inv[mask], weights=differences[mask], minlength=len(unique))
        n = weights @ counts
        fractions.append(np.divide(weights @ change, n, out=np.full(len(n), np.nan), where=n > 0))
    diff = (fractions[0]-fractions[1])/2
    return np.nanquantile(diff, [.025, .975]).tolist()


def metrics(labels, scores):
    predicted = scores >= 0
    probability = 1/(1+np.exp(-scores.clip(-40, 40)))
    recall = recall_score(labels, predicted)
    specificity = recall_score(~labels, ~predicted)
    return dict(precision=float(precision_score(labels, predicted, zero_division=0)),
                recall=float(recall), specificity=float(specificity),
                balanced_accuracy=float((recall+specificity)/2),
                average_precision=float(average_precision_score(labels, scores)),
                roc_auc=float(roc_auc_score(labels, scores)),
                uncalibrated_sigmoid_brier=float(brier_score_loss(labels, probability)))


def summarize(out):
    audit_info = json.loads((out/"audit.json").read_text())
    if digest(out/"folds.npz") != audit_info["folds_sha256"]:
        raise ValueError("Stale assignments")
    with np.load(out/"folds.npz", allow_pickle=False) as f:
        labels, groups, missions, ids = (f[k] for k in ("labels", "groups", "missions", "ids"))
        fold_hashes = {str(s): hashlib.sha256(f[f"outer{s}"].tobytes()).hexdigest() for s in SEEDS}
    report = dict(audit=audit_info, train_count=len(ids), predictions_outside_train=0, fold_hashes=fold_hashes,
                  seeds=list(SEEDS), candidates={}, cohort={}, missing=[])
    for m in np.unique(missions):
        idx = missions == m
        report["cohort"][m] = dict(signals=int(idx.sum()), positives=int(labels[idx].sum()),
                                    physical_stars=int(len(set(groups[idx]))))
    for kind in (*CLASSICAL, "cnn", "resnet", "multimodal", "charts", "charts_alternate"):
        scores, training, batch = [], [], []
        alternate = kind == "charts_alternate"
        for seed in SEEDS:
            path = out / f"{'charts' if alternate else kind}-{seed}.npz"
            if not path.exists():
                break
            with np.load(path, allow_pickle=False) as p:
                if not np.array_equal(ids, p["ids"]):
                    raise ValueError("Out-of-fold IDs changed")
                scores.append(p["alternate" if alternate else "scores"])
                meta = json.loads(str(p["info"]))
                training.append(meta["elapsed_seconds"])
                batch.extend([fold["batch_ms"] for fold in meta["folds"] if "batch_ms" in fold])
        if len(scores) != len(SEEDS):
            if kind == "catalog_svm":
                raise ValueError("Missing reference predictions")
            report["missing"].append(kind)
            continue
        scores = np.array(scores)
        if not np.isfinite(scores).all():
            raise ValueError("Incomplete scores")
        if kind == "catalog_svm":
            baseline = scores
        result = {"total_fit_and_score_seconds": sum(training)}
        if batch and not alternate:
            result["median_batch_ms_per_signal"] = float(np.median(batch))
        for m in np.unique(missions):
            idx = missions == m
            rows = [metrics(labels[idx], p[idx]) for p in scores]
            means = {k: float(np.mean([row[k] for row in rows])) for k in rows[0]}
            means["per_seed_balanced_accuracy"] = [row["balanced_accuracy"] for row in rows]
            means["paired_balanced_gain_95"] = paired_gain(labels[idx], scores[:, idx] >= 0,
                                                           baseline[:, idx] >= 0, groups[idx])
            result[m] = means
        report["candidates"][kind] = result
        print(kind, {m: round(result[m]["balanced_accuracy"], 3) for m in np.unique(missions)})
    (out/"summary.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
