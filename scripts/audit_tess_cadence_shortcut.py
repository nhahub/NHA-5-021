"""Measure how much a transit label can be guessed from the TESS product family alone."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, balanced_accuracy_score

from evaluate_transit_development import grouped_folds


def training_rows(gold, manifest):
    """Resolve only manifest-listed training signals and verify the frozen identities."""
    panel = pd.read_csv(manifest)
    if (panel.empty or panel.signal_id.duplicated().any() or not panel.split.eq("train").all()
            or not panel.label.isin(["planet", "not_planet"]).all()):
        raise ValueError("Expected unique, resolved training signals")
    source = pd.read_parquet(
        gold / "signals.parquet",
        filters=[("split", "==", "train"), ("signal_id", "in", panel.signal_id.tolist())],
    )
    identity = ["signal_id", "mission", "label", "split", "array_sha256"]
    for column in ["physical_group", "product_family", "star_id"]:
        if column in panel:
            identity.append(column)
    aligned = panel[identity].merge(source, on=identity, how="left", validate="one_to_one", indicator=True)
    if (not aligned["_merge"].eq("both").all() or aligned.split_conflict.isna().any()
            or aligned.split_conflict.any() or aligned[["physical_group", "product_family"]].isna().any().any()):
        raise ValueError("Manifest differs from the verified Gold training panel")
    return aligned.drop(columns="_merge")


def family_scores(fit, check):
    """Laplace-smoothed rates estimated using labels from the fitting panel only."""
    scores = np.empty(len(check))
    for (mission, family), indices in check.groupby(["mission", "product_family"]).indices.items():
        rows = fit[fit.mission.eq(mission)]
        matched = rows[rows.product_family.eq(family)]
        selected = matched if len(matched) else rows
        if selected.empty:
            raise ValueError(f"No training observations for mission {mission}")
        scores[indices] = (selected.label.eq("planet").sum() + 1) / (len(selected) + 2)
    return scores


def audit(gold, development, protocol_path):
    protocol = json.loads(protocol_path.read_bytes())
    if protocol["source_split"] != "train":
        raise ValueError("Only the training split may be scored")
    aligned = training_rows(gold, development)
    missions = aligned.mission.to_numpy(dtype=str)
    labels = aligned.label.eq("planet").to_numpy()
    groups = aligned.physical_group.to_numpy(dtype=str)
    tess = missions == "TESS"
    counts = aligned[tess].assign(positive=labels[tess]).groupby("product_family").positive.agg(["sum", "size"])
    results = {
        "development_manifest_sha256": hashlib.sha256(development.read_bytes()).hexdigest(),
        "tess_training_counts": {
            family: {"signals": int(row["size"]), "positives": int(row["sum"])}
            for family, row in counts.iterrows()
        },
        "seed_results": {},
        "holdout_predictions": 0,
    }
    for seed in protocol["seeds"]:
        scores = np.full(len(labels), np.nan)
        for fit, check in grouped_folds(missions, labels, groups, protocol["outer_folds"], seed):
            scores[check] = family_scores(aligned.iloc[fit], aligned.iloc[check])
        results["seed_results"][str(seed)] = {
            "tess_average_precision": float(average_precision_score(labels[tess], scores[tess])),
            "tess_balanced_accuracy": float(balanced_accuracy_score(labels[tess], scores[tess] >= 0.5)),
        }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "development", "protocol", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.write_bytes((json.dumps(audit(args.gold, args.development, args.protocol), indent=2) + "\n").encode())
