# Kepler and TESS training readiness, 7 December 2026

The frozen archive yielded **2,088 signals from 1,903 stars**. All 2,088 compressed array hashes verified. The largest loss still happens at acquisition. Of 17,594 Bronze candidates, 15,496 belong to stars with incomplete product downloads. Of the remaining 2,098 signals, six failed local transit coverage and four failed global bin coverage. Every candidate has one outcome in the [signal ledger](lightcurves/signal-ledger.csv.gz).

| Source | Complete / catalog stars | Gold signals | Planet | False positive | Unresolved |
|---|---:|---:|---:|---:|---:|
| Kepler long cadence | 1,260 / 8,214 | 1,441 | 344 | 818 | 279 |
| TESS, three product families | 653 / 7,731 | 647 | 14 | 197 | 436 |

The earlier 1,000-star notebook selection and the archive-wide restoration cover different populations. In the original sample Silver retained the 1,437 signals belonging to the 940 planned successes and 291 additional stars. In this restoration every Bronze star has at least one product listed. The inventory had 22,328 verified products out of 174,521 when frozen. Products from partially downloaded stars are included in that transfer count. Only complete stars entered Gold. The earlier 1,643-array local snapshot was superseded by this rebuild. [Original reconciliation](../../../data/lightcurves/restoration-audit.md) · [Frozen inventory](../../../data/lightcurves/restoration-manifest/2026-12-07/snapshot.json)

## Data integrity and leakage

Kepler long cadence was approximately 1,765 s. TESS SPOC targeted products were 120 s. Both TESS full-frame families included 200, 600 and 1,800 s cadences. Kepler and SPOC report electrons per second. The QLP SAP column did not specify a flux unit in these FITS files. All three use relative flux after independent segment normalization. Time columns were TDB days, with mission-specific BJD offsets. Twelve controlled 1% transit injections into real training-star observations retained the injected differential depth under masked detrending, across all four families. This covers known-epoch injections and does not establish sensitivity to unknown shallow transits. [FITS and depth evidence](lightcurves/readiness.json)

All 7,731 Bronze TIC IDs were returned by MAST. There were 110 direct KIC links and 111 Kepler/TESS positional pairs within five arcseconds. These can overlap. The original mission/star partition alone missed physical links across catalogs. The conservative identity groups connected 61 groups across partitions in Bronze. Six Gold signals were quarantined before fitting or scoring (four training, one validation, one reserved test). A close neighbor may be a different star, so the exclusion errs toward independence. Unresolved candidates remain available for inference only. The audit produces post-quarantine [training scalar statistics](lightcurves/training-scalers.json). Fold-specific estimators fit their own transformations inside each training fold. [Cross-matches](tic-identifiers.csv) · [Balance by source and partition](lightcurves/class-balance.csv)

A separate reconstruction verified the training scalers and partition counts of both shipped SVMs. The paired Gold evaluation panels shared zero audited physical stars with either model’s training partition after quarantine. All 265 paired validation signals and 252 paired reserved-test signals reuse their historical tabular evaluation IDs. A fresh cohort is required to claim independent replication. [Legacy model membership audit](lightcurves/legacy-membership.md)

## Classifier comparison

809 resolved signals had all incumbent inputs in training and 265 in validation. There were 226 eligible Kepler validation signals with 63 positives. TESS had 39 with **one positive**. Every model saw the same eligible validation signals. The code reconstructs the shipped mission/star partition, holds the test partition closed and uses three-fold physical-star-grouped tuning inside training. The CNN used global and local views with observed-bin masks, seeds 41–43 and validation loss for epoch selection. AP means average precision, a stepwise summary of the precision–recall curve.

| Configuration | Kepler precision | Recall | AP | Balanced accuracy | TESS AP* |
|---|---:|---:|---:|---:|---:|
| Shipped catalog SVM | 54.9% | 88.9% | 66.8% | 80.3% | 5.0% |
| Catalog logistic regression | 46.5% | 84.1% | 40.5% | 73.4% | 7.7% |
| Logistic, signal shape and catalog | 55.3% | 90.5% | 64.7% | 81.1% | 25.0% |
| PCA then logistic, same inputs | 52.8% | 90.5% | 63.2% | 79.6% | 25.0% |
| Gradient boosting, same inputs | 74.0% | 90.5% | 86.0% | 89.1% | 50.0% |
| Global/local CNN, three seeds | 53.8–55.3% | 82.5–90.5% | 78.1–79.9% | 78.4–80.2% | 20.0–25.0% |

*With a single confirmed TESS validation example, AP largely describes the rank of that one object. A correctly classified positive cannot establish sensitivity to other TESS planets. Bootstrap intervals conditional on the presence of both classes are recorded for reproducibility and should not be used to infer TESS population reliability.*

On Kepler the boosting improvement in balanced accuracy was **8.77 percentage points**, with paired 95% star-bootstrap interval **+3.85 to +13.80**. Validation selected the challenger. Production promotion is held for independent evaluation with adequate resolved TESS positives. No test predictions were produced in this comparison. The published JSON includes metrics and intervals for each mission, the feature and PCA comparisons, hyperparameters and measured estimator timings. [Results](transit-validation.json) · [Frozen promotion rules](gates.json)

## Reproduce

Use Python with the scientific dependencies listed in the [data card](../../../data/lightcurves/restored-data-card.md). Install PyTorch for the CNN. CACHE, GOLD and DEV below are separate local directories outside Git. A full rebuild requires the FITS products in the frozen manifest.

```sh
E=AI/evaluations/2026-12-07
S=data/lightcurves/restoration-manifest/2026-12-07
python scripts/build_restored_lightcurves.py "$GOLD" --cache "$CACHE" --products "$S/products.csv.gz"
python scripts/report_lightcurve_cohort.py "$CACHE" "$S" "$GOLD" "$E/tic-identifiers.csv" "$DEV/audit"
python scripts/compare_gold_transits.py "$GOLD" "$E/tic-identifiers.csv" "$DEV" "$DEV/transit-validation.json"
python scripts/train_transit_reference.py "$DEV/reference-panel.npz" --validation-only
python scripts/compare_gold_transits.py "$GOLD" "$E/tic-identifiers.csv" "$DEV" "$DEV/transit-validation.json" --append-cnn
python scripts/restore_lightcurve_archive.py "$CACHE" --mode fetch --training-queue "$E/lightcurves/training-acquisition.csv" --limit 128 --workers 3 --rate 2
```

The queue prioritizes 734 incomplete positive TESS training stars, after cross-mission quarantine. Additional training downloads belong to a later snapshot. Reserve a representative evaluation cohort independently of training acquisition. Keep the original release gate and inspect new evaluation outcomes only after model and threshold selection.


## Targeted training supplement

128 verified products completed 94 additional TESS training stars. After the quality cuts, Gold increased from 2,088 to **2,182 signals from 1,995 stars**. 92 of the 94 newly completed stars yielded Gold arrays, adding 94 positive training signals. TESS now has 104 training positives, one validation positive and three reserved test positives. The identities, labels and array hashes of all 289 validation and 269 reserved test signals (including unresolved signals in those partitions) were compared between builds. See the exact counts and hashes below. No test predictions were produced.

The same boosting comparison on the same 265 eligible validation signals moved from 89.1% to **86.1% Kepler balanced accuracy**. Its paired advantage over the shipped SVM was +5.77 points (95% interval +0.55 to +10.96). Kepler AP was 85.6%. Training acquisition improved class representation. It did not improve this validation score. One positive still prevents a reliable TESS performance estimate. [Paired validation](transit-additional-training.json) · [Frozen panel hashes and array verification](lightcurves/training-supplement.json) · [Supplemental product manifest](lightcurves/training-supplement-products.csv.gz)


## Rebuild the expanded Gold cohort from the two frozen manifests

Use the archived FITS cache and a fresh output directory for each build. The checkout supplies the Bronze target table, the physical-star cross-match and both verified product manifests. Set `CACHE` to the archive root containing `Kepler/` and `TESS/`. Set `DEV` to a local directory outside the checkout with space for both Gold builds. Run from the repository root.

```sh
E=AI/evaluations/2026-12-07
S=data/lightcurves/restoration-manifest/2026-12-07
ORIGINAL_GOLD="$DEV/original-gold"
EXPANDED_GOLD="$DEV/expanded-gold"
python scripts/build_restored_lightcurves.py "$ORIGINAL_GOLD" --cache "$CACHE" --products "$S/products.csv.gz"
python scripts/build_restored_lightcurves.py "$EXPANDED_GOLD" --cache "$CACHE" --products "$S/products.csv.gz" --training-products "$E/lightcurves/training-supplement-products.csv.gz" --products-sha256 5de521e95f10f7329a70101f2c1d1f6cbbe4d9d12fc8361c28a281db9ce40844
python scripts/verify_gold_partitions.py "$ORIGINAL_GOLD" "$EXPANDED_GOLD" "$E/lightcurves/training-supplement.json" "$DEV/rebuilt-scaler-audit.json"
python -c 'import json, sys; from pathlib import Path; actual, expected = (json.loads(Path(f).read_bytes()) for f in sys.argv[1:]); sys.exit(0 if actual == expected else "Gold audit differs from frozen report")' "$DEV/rebuilt-scaler-audit.json" "$E/lightcurves/scaler-audit.json"
```

The 22,307 base products and 128 supplemental TESS products identify 2,007 complete stars. The builder verifies product identities and checksums and rejects overlapping targets, duplicate products and stars outside the eligible TESS training cohort. The SHA-256 covers the canonical merged CSV sorted by mission, star and product ID. The expected expanded result is 2,182 accepted signals from 1,995 stars. Eight signals failed local transit coverage and five failed global coverage. [Inventory hashes](lightcurves/manifest-reproduction.json)

A separate build from those manifests reproduced all 2,182 array paths and SHA-256 hashes. The signal and exclusion tables, scalers, and validation report also matched byte for byte.

## Saved scaler and array audit

The rebuild embeds the physical star ID and quarantine flag in each Gold row. The original scalers use 835 resolved training signals. The expanded scalers use 929. Six conflicting signals are quarantined in each cohort. All eight saved scaler medians and interquartile ranges were recomputed from eligible rows, and every exported scaled value and missing-data mask was checked. No fitted physical star also appears in a scored partition.

The verifier rehashed 2,088 original arrays and 2,182 expanded arrays. The 289 validation and 269 reserved-test identities, labels and array checksums match the pre-acquisition reference. [Counts, hashes and scaler sample sizes](lightcurves/scaler-audit.json)
