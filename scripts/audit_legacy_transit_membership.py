"""Reconstruct the shipped SVM cohorts and check frozen Gold membership without scoring either model."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from lightcurve_identity import IDENTIFIERS, physical_stars
from lightcurve_views import partitions
from report_training_supplement import panel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.transit import numeric_features, transit_image, visual_features

EVIDENCE = ROOT / "AI/evaluations/2026-12-07/lightcurves"
DATA = ROOT / "data/lightcurves"
TRAINING_REVISION = "432553881dc61155fa6183f5cd85b26dc4ad13f2"
EVALUATION_SPLITS = ("validation", "test")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_sha(frame):
    return hashlib.sha256(frame.to_csv(index=False, lineterminator="\n").encode()).hexdigest()


def legacy_numeric_features(mission, period_days, duration_hr, depth_ppm):
    """Preserve the tabular input contract from the original training revision."""
    if mission not in ("Kepler", "TESS"):
        raise ValueError("Expected a Kepler or TESS signal")
    period, duration, depth = map(float, (period_days, duration_hr, depth_ppm))
    if not all(math.isfinite(value) and value > 0 for value in (period, duration, depth)):
        raise ValueError("Expected finite positive inputs")
    if depth > 1_000_000 or period > 200_000 or duration > 10_000:
        raise ValueError("Inputs exceed the historical ranges")
    return np.array([np.log10(period), np.log10(duration), np.log10(depth),
                     np.log10(duration / (24 * period)), float(mission == "TESS")])


def numeric_cohort(frame, feature_function):
    indices, features = [], []
    for row in frame.itertuples():
        try:
            vector = feature_function(row.mission, row.period_days, row.duration_hr, row.depth_ppm)
        except ValueError:
            continue
        indices.append(row.Index)
        features.append(vector)
    return frame.loc[indices], features


def visual_cohort(rows):
    indices, features = [], []
    for mission, segment in (("Kepler", "quarter"), ("TESS", "sector")):
        for path in sorted((DATA / "legacy_sample" / mission.lower()).glob("*.parquet")):
            star_id = int(path.stem.split("_")[1])
            subset = rows[(rows.mission == mission) & (rows.star_id == star_id)]
            if subset.empty:
                continue
            curve = pd.read_parquet(path, columns=["time", "flux", "quality", segment])
            for row in subset.itertuples():
                image = transit_image(curve.time, curve.flux, curve.quality, curve[segment],
                                      row.period_days, row.epoch_lk, row.duration_hr)
                if image.getextrema() != (0, 255):
                    raise ValueError(f"Expected a black-and-white legacy plot for {row.signal_id}")
                # The current extractor leaves these rendered plots at the historical contrast.
                features.append(visual_features(image))
                indices.append(row.Index)
    return rows.loc[indices], features


def verify_membership(frame, features, name, model):
    artifact = ROOT / f"AI/models/{name}.json"
    checksum = sha(artifact)
    if checksum != model["sha256"]:
        raise ValueError(f"{name} artifact checksum mismatch")
    counts = {}
    cohort_hashes = {}
    for split, part in frame.groupby("split"):
        counts[split] = dict(signals=len(part), stars=part.split_group.nunique(),
                             positives=int(part.label.eq("planet").sum()))
        cohort_hashes[split] = csv_sha(part[["signal_id", "physical_group"]].sort_values("signal_id"))
    if counts != model["partitions"]:
        raise ValueError(f"{name} historical membership totals differ: {counts}")

    params = json.loads(artifact.read_bytes())
    training_rows = frame.split.eq("train").to_numpy()
    scaler = StandardScaler().fit(np.stack(features)[training_rows])
    for actual, saved in ((scaler.mean_, params["mean"]), (scaler.scale_, params["scale"])):
        np.testing.assert_allclose(actual, saved, rtol=1e-9, atol=1e-10)
    return dict(artifact_sha256=checksum, partitions=counts, sorted_id_sha256=cohort_hashes,
                training_scaler_verified=True)


def verify_frozen_gold(folder, ledger):
    identity_fields = ["signal_id", "mission", "physical_group", "split_conflict", "split",
                       "label", "array_sha256"]
    fields = identity_fields + ["period_days", "duration_hr", "depth_ppm"]
    gold = pd.read_parquet(folder / "signals.parquet", columns=fields)
    if not gold.signal_id.is_unique or gold[identity_fields].isna().any().any():
        raise ValueError("Missing or duplicate Gold signal identity")
    gold = gold.loc[gold.split.isin(EVALUATION_SPLITS)]
    reference_rows = ledger.loc[ledger.split.isin(EVALUATION_SPLITS) & ledger.result.eq("accepted")]
    pd.testing.assert_frame_equal(
        gold[identity_fields].sort_values("signal_id").reset_index(drop=True),
        reference_rows[identity_fields].sort_values("signal_id").reset_index(drop=True),
        check_dtype=False,
    )
    reference = json.loads((EVIDENCE / "training-supplement.json").read_bytes())["protected"]
    protected = {}
    for split in EVALUATION_SPLITS:
        subset = panel(gold.loc[gold.split.eq(split)])
        protected[split] = dict(signals=len(subset), sha256=csv_sha(subset))
        if protected[split] != reference[split]:
            raise ValueError(f"Gold {split} membership, labels or recorded array hashes differ")
    return gold, protected


def overlap(evaluation_rows, historical):
    result = {}
    for split, population in historical.groupby("split"):
        matched = evaluation_rows.loc[evaluation_rows.physical_group.isin(population.physical_group)]
        result[split] = dict(
            signals=len(matched),
            stars=matched.physical_group.nunique(),
            identical_signal_ids=int(evaluation_rows.signal_id.isin(population.signal_id).sum()),
        )
    return result


def audit(gold_folder):
    target_path = DATA / "bronze/targets.parquet"
    manifest_path = ROOT / "AI/models/manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    target_sha = sha(target_path)
    if (target_sha != manifest["source_targets_sha256"] or manifest["seed"] != 42
            or manifest["version"] != "nvip-exoplanet-demo-v1"):
        raise ValueError("Unexpected shipped catalog, release or partition seed")
    ledger_path = EVIDENCE / "signal-ledger.csv.gz"
    ledger = pd.read_csv(ledger_path)
    if not ledger.signal_id.is_unique:
        raise ValueError("Duplicate ledger signal IDs")
    gold, protected = verify_frozen_gold(gold_folder, ledger)

    rows = pd.read_parquet(target_path)
    rows["split"] = rows.split_group.map(partitions(rows))
    mapping, identity_audit = physical_stars(rows, IDENTIFIERS)
    rows = rows.merge(mapping, on="signal_id", validate="one_to_one")
    identity_fields = ["signal_id", "mission", "star_id", "split", "label", "physical_group", "split_conflict"]
    pd.testing.assert_frame_equal(
        rows[identity_fields].sort_values("signal_id").reset_index(drop=True),
        ledger[identity_fields].sort_values("signal_id").reset_index(drop=True),
        check_dtype=False,
    )
    rows = rows.loc[rows.label.isin(["planet", "not_planet"])]
    if len(rows) != manifest["source_labeled_signals"] or manifest["visual_rejected"] != 0:
        raise ValueError("Unexpected labeled population or rejected historical plots")
    tabular, tabular_features = numeric_cohort(rows, legacy_numeric_features)
    if len(rows) - len(tabular) != manifest["tabular_excluded"]:
        raise ValueError("Unexpected number of historically excluded tabular signals")
    tabular_verification = verify_membership(tabular, tabular_features, "tabular", manifest["models"]["tabular"])
    visual, visual_vectors = visual_cohort(rows)
    visual_verification = verify_membership(visual, visual_vectors, "visual", manifest["models"]["visual"])

    panels = {}
    for (mission, split), population in gold.groupby(["mission", "split"]):
        resolved = population.loc[population.label.isin(["planet", "not_planet"])]
        after_quarantine = resolved.loc[~resolved.split_conflict]
        paired, _ = numeric_cohort(after_quarantine, numeric_features)
        for name, cohort in (("all_resolved_before_quarantine", resolved),
                             ("resolved_after_quarantine", after_quarantine),
                             ("eligible_paired", paired)):
            ids = cohort[["signal_id", "physical_group"]].sort_values("signal_id")
            panels[f"{mission}_{split}_{name}"] = dict(
                signals=len(cohort), stars=ids.physical_group.nunique(),
                positives=int(cohort.label.eq("planet").sum()), sorted_id_sha256=csv_sha(ids),
                tabular=overlap(cohort, tabular), visual=overlap(cohort, visual),
            )
    return {
        "legacy_training_revision": TRAINING_REVISION,
        "model_manifest_sha256": sha(manifest_path),
        "source_targets_sha256": target_sha,
        "ledger_sha256": sha(ledger_path),
        "tic_identifiers_sha256": sha(IDENTIFIERS),
        "physical_identity": identity_audit,
        "protected_gold": protected,
        "historical_membership": {"tabular": tabular_verification, "visual": visual_verification},
        "prediction_calls": 0,
        "panels": panels,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path, help="rebuilt Gold directory")
    args = parser.parse_args()
    print(json.dumps(audit(args.gold), indent=2))
