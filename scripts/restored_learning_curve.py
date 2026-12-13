"""Fixed-panel learning curves for catalog and restored transit-view RBF classifiers."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from lightcurve_identity import IDENTIFIERS, attach_identity, physical_stars
from lightcurve_views import partitions

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.inference import Classifier
from AI.transit import numeric_features

SEEDS = (41, 42, 43)
METRICS = ("accuracy","balanced_accuracy","roc_auc","average_precision")


def metrics(y, s, w):
    pos, neg = np.sum(w[y]), np.sum(w[~y])
    pred = s >= 0
    tp, tn = np.sum(w[y & pred]), np.sum(w[~y & ~pred])
    order = np.argsort(-s, kind="stable")
    ends = np.r_[np.flatnonzero(np.diff(s[order]) != 0), len(s)-1]
    tp_curve = np.cumsum((w*y)[order])[ends]
    fp_curve = np.cumsum((w*~y)[order])[ends]
    recall = np.r_[0., tp_curve/pos]
    fpr = np.r_[0., fp_curve/neg]
    precision = np.divide(tp_curve, tp_curve+fp_curve, out=np.zeros_like(tp_curve,dtype=float), where=(tp_curve+fp_curve)>0)
    return np.array([(tp+tn)/(pos+neg), (tp/pos+tn/neg)/2,
                     np.trapezoid(recall, fpr), np.sum(np.diff(recall)*precision)])


def interval(y, s, group, reference=None):
    _, inv = np.unique(group, return_inverse=True)
    n = inv.max()+1
    rng = np.random.default_rng(20261206)
    w = np.ones(len(y))
    point = metrics(y, s, w)
    scores, gains = [], []
    for _ in range(2000):
        w = np.bincount(rng.integers(n, size=n), minlength=n)[inv]
        if not w[y].any() or not w[~y].any():
            continue
        current = metrics(y, s, w)
        scores.append(current)
        if reference is not None:
            gains.append(current[1] - metrics(y, reference, w)[1])
    ci = np.quantile(scores, [.025,.975], axis=0).T
    result = {k:dict(estimate=float(v), ci95=q.tolist()) for k,v,q in zip(METRICS,point,ci)}
    if gains:
        result["paired_balanced_accuracy_gain"] = dict(estimate=float(point[1] - metrics(y, reference, np.ones(len(y)))[1]),
                                                        ci95=np.quantile(gains,[.025,.975]).tolist())
    return result


def nested_train(rows, size, seed):
    groups = rows[rows.split.eq("train")].groupby("split_group").indices
    counts = sorted(groups, key=lambda g: hashlib.sha256(f"{seed}:{g}".encode()).digest())
    sizes = np.cumsum([len(groups[g]) for g in counts])
    n = len(counts) if size is None else int(np.argmin(np.abs(sizes-size)) + 1)
    return np.flatnonzero(rows.split.eq("train") & rows.split_group.isin(counts[:n]))


def run(gold, output):
    if output.exists():
        raise FileExistsError(f"Frozen result exists: {output}")
    t = pd.read_parquet(ROOT / "data/lightcurves/bronze/targets.parquet")
    t["split"] = t.split_group.map(partitions(t))
    identity, _ = physical_stars(t, IDENTIFIERS)
    t = attach_identity(t, identity)
    t = t[t.label.isin(["planet","not_planet"]) & ~t.split_conflict].copy()
    t["split_group"] = t.physical_group
    if gold:
        meta = pd.read_parquet(gold/"signals.parquet")
        t = t.merge(meta[["signal_id","array"]], on="signal_id", validate="one_to_one")
    records, tab, images = [], [], []
    for row in t.itertuples():
        try:
            x = numeric_features(row.mission,row.period_days,row.duration_hr,row.depth_ppm)
        except ValueError:
            continue
        records.append(row._asdict())
        tab.append(x)
        if gold:
            with np.load(gold/row.array, allow_pickle=False) as d:
                images.append(np.concatenate([np.clip(d["global"],-15,15), np.clip(d["local"],-15,15),
                                              d["global_observed"], d["local_observed"]]))
    rows = pd.DataFrame(records)
    y = rows.label.eq("planet").to_numpy()
    test = np.flatnonzero(rows.split.eq("test"))
    if len(np.unique(y[test])) < 2:
        raise ValueError("Test partition lacks both classes")
    tab = np.array(tab)
    group = rows.split_group.to_numpy()[test]
    incumbent = Classifier("tabular")
    scores = np.array([incumbent.score(x) for x in tab[test]])
    panel_hash = hashlib.sha256("\n".join(sorted(rows.iloc[test].signal_id)).encode()).hexdigest()
    report = dict(panel="Gold common panel" if gold else "catalog-only fixed panel", test_signals=len(test),
                  test_stars=len(set(group)), test_ids_sha256=panel_hash, seeds=SEEDS,
                  metric_note="PR-AUC reported as average precision; 95% paired percentile intervals sample whole stars",
                  incumbent_tabular=interval(y[test], scores, group), curves={})
    visual_margin = None
    if gold:
        with np.load(gold / "reference-panel.npz", allow_pickle=False) as panel:
            ids = panel["ids"]
            if len(np.unique(ids)) != len(ids):
                raise ValueError("Duplicate reference-panel signal")
            old = pd.Series(panel["visual_score"], index=ids)
            evaluated = rows.iloc[test].signal_id
            if set(evaluated) != set(ids[panel["split"] == "test"]):
                raise ValueError("Gold SVM and CNN test cohorts differ")
            visual_margin = old.loc[evaluated].to_numpy()
        valid = np.isfinite(visual_margin)
        report["visual_common_signals"] = int(valid.sum())
        if valid.any() and len(np.unique(y[test][valid])) == 2:
            report["shipped_visual_margin"] = interval(y[test][valid], visual_margin[valid], group[valid])
    for arm, array in ([("tabular",tab),("view",np.array(images))] if gold else [("tabular",tab)]):
        results = []
        for size in [1500,5000,10000,None]:
            available = int(rows.split.eq("train").sum())
            if size is not None and size > available:
                results.append(dict(requested=size, unavailable=True, eligible_training_signals=available))
                continue
            for seed in SEEDS:
                idx = nested_train(rows, size, seed)
                fit = make_pipeline(StandardScaler(), SVC(C=2, gamma="scale", class_weight="balanced", cache_size=600))
                fit.fit(array[idx], y[idx])
                s = fit.decision_function(array[test])
                results.append(dict(requested=size or "full", seed=seed, signals=len(idx), stars=rows.iloc[idx].split_group.nunique(),
                                    metrics=interval(y[test],s,group,scores if arm=="tabular" else None)))
                if arm == "view" and "shipped_visual_margin" in report:
                    valid = np.isfinite(visual_margin)
                    results[-1]["paired_common_visual"] = interval(y[test][valid],s[valid],group[valid],visual_margin[valid])
        report["curves"][arm] = results
    output.write_bytes((json.dumps(report, indent=2, allow_nan=False)+"\n").encode())
    print(report["panel"], len(test), output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gold", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    run(args.gold,args.output)
