#!/usr/bin/env python3
"""Fit a reproducible pixel-level Random Forest as a diagnostic SCD baseline.

Uses only training tiles for fitting. Validation metrics estimate performance by
uniform sampling within each pair and area weighting. Test tiles remain unused.
This is not a spatial neural network or validated Nile Delta model.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import joblib
import numpy as np
from PIL import Image
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, classification_report

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import CLASSES, PALETTE, pixel_features, summarize, describe_changes


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_pair(row):
    arrays = []
    for key in ("before_path", "after_path", "label_path", "valid_mask_path"):
        with Image.open(resolve_data_path(ROOT, row[key])) as image:
            arrays.append(np.asarray(image).copy())
    from nvip_imagery.landsat_scd import checked_pair_mask
    checked_pair_mask(*arrays)
    return tuple(arrays)


def features_at(a, b, indices):
    return pixel_features(a.reshape(-1, 3)[indices][None],
                          b.reshape(-1, 3)[indices][None])[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "output/landsat-scd-baseline-v2")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--allow-unverified-quality", action="store_true",
                        help="Explicitly accept missing cloud QA for exploratory benchmark training")
    args = parser.parse_args()
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "metrics.json").exists():
        raise FileExistsError("Choose a new output directory to preserve the existing experiment")
    if args.index.name != "landsat-scd-pairs-v2.jsonl":
        raise ValueError("Use the v2 split; the original training/test split has verified overlap")
    quality = json.loads(args.index.with_name("landsat-scd-quality-v2.json").read_text())
    audit = json.loads(args.index.with_name("landsat-scd-spatial-audit-v2.json").read_text())
    if audit["index_sha256"] != digest(args.index) or audit["cross_split_verified_overlaps"]:
        raise ValueError("Resolve stale spatial evidence or active overlap before fitting")
    if quality["cross_split_exact_image_collisions"]:
        raise ValueError("Resolve image leakage before fitting")
    rows = [json.loads(line) for line in args.index.read_text().splitlines()]
    train = [r for r in rows if r["split"] == "train" and r["valid_pixels"]]
    validation = [r for r in rows if r["split"] == "validation" and r["valid_pixels"]]
    rng = np.random.default_rng(args.seed)
    xs, ys = [], []
    started = time.monotonic()
    for i, row in enumerate(train):
        a, b, labels, mask = read_pair(row)
        labels, valid = labels.ravel(), mask.ravel() > 0
        chosen = []
        for label in range(len(CLASSES)):
            indices = np.flatnonzero(valid & (labels == label))
            if len(indices):
                chosen.append(rng.choice(indices, min(64, len(indices)), replace=False))
        indices = np.concatenate(chosen)
        xs.append(features_at(a, b, indices)); ys.append(labels[indices])
        if i % 100 == 0:
            print(f"Prepared training pixels from {i + 1}/{len(train)} pairs", flush=True)
    x, y = np.concatenate(xs), np.concatenate(ys)
    config = {"n_estimators": 64, "max_depth": 18, "min_samples_leaf": 8,
              "max_features": "sqrt", "class_weight": "balanced_subsample",
              "n_jobs": 4, "random_state": args.seed}
    model = RandomForestClassifier(**config)
    print(f"Fitting on {len(y)} sampled pixels from training tiles only", flush=True)
    model.fit(x, y)
    model_path = out / "random-forest.joblib"
    joblib.dump(model, model_path)
    actual, predicted, weights = [], [], []
    for i, row in enumerate(validation):
        a, b, labels, mask = read_pair(row)
        candidates = np.flatnonzero(mask.ravel() > 0)
        chosen = rng.choice(candidates, min(512, len(candidates)), replace=False)
        prediction = model.predict(features_at(a, b, chosen))
        actual.append(labels.ravel()[chosen]); predicted.append(prediction)
        weights.append(np.full(len(chosen), len(candidates) / len(chosen)))
        if i % 100 == 0:
            print(f"Sampled validation pixels from {i + 1}/{len(validation)} pairs", flush=True)
    actual, predicted, weights = map(np.concatenate, (actual, predicted, weights))
    cm = confusion_matrix(actual, predicted, labels=range(len(CLASSES)), sample_weight=weights)
    tp = np.diag(cm); union = cm.sum(0) + cm.sum(1) - tp
    iou = np.divide(tp, union, out=np.full(len(CLASSES), np.nan), where=union > 0)
    classification = classification_report(actual, predicted, labels=list(range(len(CLASSES))),
                                            target_names=CLASSES, sample_weight=weights,
                                            zero_division=0, output_dict=True)
    binary = confusion_matrix(actual > 0, predicted > 0, labels=[False, True], sample_weight=weights)
    tn, fp, fn, true_change = binary.ravel()
    report = {
        "model": "Random Forest over paired rendered RGB colors and differences",
        "created_at_utc": datetime.now(timezone.utc).isoformat(), "config": config,
        "dataset_index_sha256": digest(args.index), "model_sha256": digest(model_path),
        "code_sha256": {str(p.relative_to(ROOT)): digest(p) for p in
                        (Path(__file__), ROOT / "src/nvip_imagery/landsat_scd.py")},
        "python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__,
        "training_pairs": len(train), "training_pixels_sampled": len(y),
        "training_sample_class_counts": np.bincount(y, minlength=10).tolist(),
        "validation_pairs": len(validation), "validation_pixels_sampled": len(actual),
        "validation_sampling": "Up to 512 uniformly sampled valid pixels per pair; weight = valid pixels / sampled pixels",
        "classification_report": classification, "weighted_confusion_matrix": cm.tolist(),
        "per_class_iou": {name: float(value) if np.isfinite(value) else None for name, value in zip(CLASSES, iou)},
        "macro_iou": float(np.nanmean(iou)),
        "binary_change_iou": float(true_change / (true_change + fp + fn)) if true_change + fp + fn else None,
        "binary_change_precision": float(true_change / (true_change + fp)) if true_change + fp else None,
        "binary_change_recall": float(true_change / (true_change + fn)) if true_change + fn else None,
        "test_set_evaluated": False,
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "limitations": quality["limitations"] + [
            "One fixed exploratory configuration, no hyperparameter search",
            "Pixel colors alone ignore spatial context",
            "Metrics use sampled validation pixels and reused years within one study region",
            "No calibrated probabilities, geographic-generalization or Egypt accuracy claim"],
    }
    (out / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    # Four examples selected by reference label counts to inspect change types.
    chosen_rows = {}
    for column in (1, 3, 5, 9):
        best = max(validation, key=lambda r: r["class_counts_valid"][column])
        chosen_rows[best["pair_id"]] = best
    previews = []
    for pair_id, row in chosen_rows.items():
        a, b, labels, mask = read_pair(row)
        valid = mask > 0
        features = pixel_features(a, b).reshape(-1, 14)
        prediction = np.full(labels.shape, 255, dtype=np.uint8)
        prediction[valid] = model.predict(features[valid.ravel()])
        display_pred = np.full((*labels.shape, 3), 110, dtype=np.uint8)
        display_pred[valid] = PALETTE[prediction[valid]]
        display_ref = np.full_like(display_pred, 110)
        display_ref[valid] = PALETTE[labels[valid]]
        prediction_path = out / f"{pair_id}_prediction.png"
        reference_path = out / f"{pair_id}_reference.png"
        Image.fromarray(display_pred).save(prediction_path)
        Image.fromarray(display_ref).save(reference_path)
        counts = np.bincount(prediction[valid], minlength=10)
        previews.append({"pair_id": pair_id, "model_prediction_summary": summarize(counts),
                         "reference_summary": row["reference_summary"],
                         "predicted_description": describe_changes(counts, origin="model prediction"),
                         "reference_description": describe_changes(row["class_counts_valid"], origin="reference labels"),
                         "selection": "Largest validation reference counts for selected transition classes"})
    (out / "examples.json").write_text(json.dumps(previews, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("training_pairs", "training_pixels_sampled",
                                            "validation_pairs", "macro_iou", "binary_change_iou",
                                            "test_set_evaluated")}, indent=2), flush=True)


if __name__ == "__main__":
    main()
