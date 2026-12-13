"""Replay the frozen transit development fits on a targeted TESS training supplement."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, balanced_accuracy_score

from audit_tess_cadence_shortcut import family_scores, training_rows
from compare_gold_transits import prepare_rows
from evaluate_transit_development import estimator, grouped_folds, local_morphology


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measures(labels, score, threshold):
    y = np.asarray(labels, dtype=bool)
    if len(set(y)) != 2 or not np.isfinite(score).all():
        raise ValueError("Both classes and finite scores are required")
    positive = score >= threshold
    return {
        "average_precision": float(average_precision_score(y, score)),
        "balanced_accuracy": float(balanced_accuracy_score(y, positive)),
        "true_positive": int((y & positive).sum()), "false_negative": int((y & ~positive).sum()),
        "true_negative": int((~y & ~positive).sum()), "false_positive": int((~y & positive).sum()),
    }


def candidates(gold, rows):
    with tempfile.TemporaryDirectory() as temp:
        cache = Path(temp)
        meta, shapes = prepare_rows(gold, rows, cache)
        with np.load(cache / "reference-panel.npz", allow_pickle=False) as panel:
            if not np.array_equal(panel["ids"], meta.signal_id):
                raise ValueError("Local view order changed")
            duty = np.power(10, shapes[:, 1] - shapes[:, 0]) / 24
            morphology = np.stack([
                local_morphology(values, mask.astype(bool), ratio)
                for (values, mask), ratio in zip(panel["local"], duty)
            ])
    return meta, {
        "catalog_svm": shapes[:, :5], "shape_boosting": shapes,
        "morphology_boosting": np.column_stack((shapes, morphology)),
    }


def verify_disjoint(earlier, extra):
    if set(earlier.physical_group) & set(extra.physical_group) or set(earlier.signal_id) & set(extra.signal_id):
        raise ValueError("Supplement overlaps a baseline physical star or signal")
    if not extra.mission.eq("TESS").all() or not extra.split.eq("train").all():
        raise ValueError("Only TESS training supplements are eligible")


def counts(panel):
    totals = panel.assign(positive=panel.label.eq("planet")).groupby("product_family").positive.agg(["sum", "size"])
    return {family: {"planet": int(row["sum"]), "not_planet": int(row["size"] - row["sum"])}
            for family, row in totals.iterrows()}


def folds_for(panel, protocol, seed):
    return grouped_folds(panel.mission.to_numpy(), panel.label.eq("planet").to_numpy(),
                         panel.physical_group.to_numpy(), protocol["outer_folds"], seed)


def run(original_gold, development, augmented_gold, supplement, protocol_path, queue):
    manifest = development / "development.csv"
    previous = json.loads((development / "results.json").read_bytes())
    protocol = json.loads(protocol_path.read_bytes())
    plan = json.loads(queue.read_bytes())
    if (protocol["source_split"] != "train" or previous["scored_source_split"] != "train"
            or previous["development_manifest_sha256"] != digest(manifest)
            or previous["protocol_sha256"] != digest(protocol_path)):
        raise ValueError("Frozen training protocol or development manifest differs")
    baseline = training_rows(original_gold, manifest)
    added = training_rows(augmented_gold, supplement)
    verify_disjoint(baseline, added)
    plan_fields = ["star_id", "physical_group", "product_family", "label"]
    planned_stars = pd.DataFrame(plan["stars"])[plan_fields]
    products = [product for row in plan["stars"] for product in row["products"]]
    if (plan["mission"] != "TESS" or plan["split"] != "train" or len(set(products)) != len(products)
            or len(products) != plan["selected_products"] or planned_stars.star_id.duplicated().any()
            or not planned_stars.sort_values("star_id").reset_index(drop=True).equals(
                added[plan_fields].drop_duplicates().sort_values("star_id").reset_index(drop=True))):
        raise ValueError("Supplement and frozen acquisition plan differ")

    original_meta, original_x = candidates(original_gold, baseline)
    extra_meta, extra_x = candidates(augmented_gold, added)
    old_predictions = pd.read_csv(development / "development-predictions.csv")
    if (not baseline.signal_id.equals(original_meta.signal_id)
            or not old_predictions.signal_id.equals(original_meta.signal_id)):
        raise ValueError("Baseline features and prediction manifest differ")
    extra = added.set_index("signal_id", drop=False).loc[extra_meta.signal_id].reset_index(drop=True)
    excluded_ids = sorted(set(added.signal_id) - set(extra.signal_id))
    old_tess = baseline[baseline.mission.eq("TESS")]
    extra_y = extra.label.eq("planet").to_numpy()
    all_rows = pd.concat([baseline, extra]).sort_values("signal_id").reset_index(drop=True)
    all_tess = all_rows.mission.eq("TESS").to_numpy()
    all_y = all_rows.label.eq("planet").to_numpy()
    report = {
        "source_split": "train", "holdout_predictions": 0,
        "input_sha256": {p.name: digest(p) for p in [manifest, protocol_path, queue, supplement,
            development / "results.json", development / "development-predictions.csv"]},
        "planned_products": len(products), "supplement_stars": added.physical_group.nunique(),
        "eligible_supplement_stars": extra.physical_group.nunique(), "excluded_signal_ids": excluded_ids,
        "baseline_tess_counts": counts(old_tess), "acquired_tess_counts": counts(added),
        "eligible_supplement_counts": counts(extra), "combined_eligible_tess_counts": counts(all_rows[all_tess]),
        "frozen_family_rate_supplement": measures(extra_y, family_scores(baseline, extra), .5),
        "seeds": {},
    }
    for seed in protocol["seeds"]:
        print(f"Replaying seed {seed}", flush=True)
        folds = folds_for(baseline, protocol, seed)
        fold_id = np.full(len(baseline), -1)
        for k, (_, check) in enumerate(folds):
            fold_id[check] = k
        assignment = pd.DataFrame({"signal_id": baseline.signal_id, "fold": fold_id}).to_csv(index=False, lineterminator="\n")
        signature = hashlib.sha256(assignment.encode()).hexdigest()
        family_oof = np.full(len(all_rows), np.nan)
        for fit, check in folds_for(all_rows, protocol, seed):
            family_oof[check] = family_scores(all_rows.iloc[fit], all_rows.iloc[check])
        per_seed = {
            "combined_tess_family_oof": measures(all_y[all_tess], family_oof[all_tess], .5),
            "supplement_models": {},
        }
        for name, features in original_x.items():
            recipe = previous["seeds"][str(seed)][name]
            if recipe["fold_assignment_sha256"] != signature:
                raise ValueError("Historical physical-star folds differ")
            extra_scores = []
            replay = np.full(len(baseline), np.nan)
            for fold, (fit, check) in enumerate(folds):
                frozen = recipe["folds"][fold]
                if frozen["fold"] != fold:
                    raise ValueError("Frozen model fold order changed")
                model = estimator(name, frozen["parameters"], seed)
                model.fit(features[fit], original_meta.label.eq("planet").to_numpy()[fit])
                replay[check] = model.decision_function(features[check])
                extra_scores.append(model.decision_function(extra_x[name]))
            if not np.allclose(replay, old_predictions[f"{name}_{seed}"], rtol=1e-7, atol=1e-8):
                raise ValueError(f"Could not reproduce original out-of-fold scores for {name}, seed {seed}")
            per_seed["supplement_models"][name] = measures(extra_y, np.mean(extra_scores, axis=0), 0)
        report["seeds"][str(seed)] = per_seed
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("original_gold", "development", "augmented_gold", "supplement", "protocol", "queue", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    result = run(args.original_gold, args.development, args.augmented_gold, args.supplement, args.protocol, args.queue)
    args.output.write_bytes((json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
