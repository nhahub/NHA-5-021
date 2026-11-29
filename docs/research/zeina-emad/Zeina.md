# Zeina Emad — Light Curves, Transit Classification & Candidate Confidence

**Owner:** Zeina Emad Hamza Mohamed Hussein  
**Branch:** `zeina-emad` (**only this engineer writes to this branch**)  
**Feature:** **7 — Light Curve Analysis & Candidate Confidence Score**  
**Source validation deadline:** **22 Oct 2026 (proposed)**  
**Critical consumer:** Fares Ahmed (Feature 8 priority pipeline needs candidate-linked confidence metadata).  
**Core references:** *Nasa Features.md*, Feature 7; proposal PDF pp. 2, 4, 7, 9–10.

## Your mission

**27 November integration.** The current Bronze and Silver tables and notebooks
are merged for classification preparation. The repository contains 17,594 targets,
940 reported successful downloads from the 1,000-star plan, and 1,437 Silver signal
records. The latest individual curve and signal files need separate transfer from
Zeina. The prior 206 shared curves are preserved in `data/lightcurves/legacy_sample/`.

**Collection update — 25 October 2026:** the shared initial sample contains 200
Kepler curves (12,080,728 rows), source catalog tables, signal labels and a
coverage manifest in [data/lightcurves](../../../data/lightcurves/README.md).
Use `python scripts/validate_project_data.py` before processing. Run
`notebooks/lightcurves/lightcurvers_bronze.ipynb` if intentionally collecting more.
**Integration update — 20 November 2026:** six TESS curve files are now shared,
with 983,509 rows. They decoded successfully, matched TESS label-table IDs and
had no duplicate sector/time rows. Missing flux/error values remain preserved.
See the [integration review](../team-integration-2026-11-20.md).
Next: source/header lineage and acknowledgements, mission/label policy, explicit
mixed-label handling and candidate/star join review before cleaning and model splits.
See the [collection audit](../team-data-audit-2026-10-25.md).

Source real Kepler/TESS **light-curve time series**, distinguish planet-like transit patterns from instrumental/astrophysical false positives **using correctly interpreted labels**, train/evaluate a defensible model baseline, and deliver a scientifically qualified **candidate confidence output** to Fares Ahmed.

## W1 — Data feasibility & label integrity

Start investigations at [MAST](https://archive.stsci.edu/), [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/) and official pages linked by the [NASA Space Apps exoplanet challenge](https://www.spaceappschallenge.org/2025/challenges/a-world-away-hunting-for-exoplanets-with-ai/). These are **investigation leads**; select and test exact catalog/API endpoints, not just portals.

1. Retrieve **real light-curve samples** from Kepler and/or TESS with stable IDs/mission sectors/quarters.
2. Record **time** column units and reference (`BJD`, mission-specific offsets or another official time basis); **flux** type (SAP, PDCSAP, calibrated etc.) and unit/normalization; quality masks and NaNs.
3. Show examples *associated with a planet candidate* and *associated with catalog false-positive dispositions* if feasible. **Explicitly verify** that labels link to the sampled light-curve object and mean what the model assumes.
4. Distinguish stellar variability, eclipsing binaries, instrumental artifacts and genuine transits. A light-curve dip does **not** confirm a planet.
5. Define candidate/star join keys with **Fares Ahmed**; test real shared sample IDs and document unknown/ambiguous joins.
6. Investigate class balance, observed cadence/time gaps, repeat observations of the same target, source-level selection bias and licensing/size constraints.
7. Write `docs/research/zeina-emad/kepler-tess-lightcurves.md` with real download links/commands, 3 sample IDs where feasible, label source, schema and failed cases.

**Deliver by Thu 22 Oct:** at least one real downloaded LC, mission/time/flux dictionary, evidence for positive/negative label availability, and documented link to candidate catalog. If no trustworthy labels exist, **do not** promise a supervised classifier; propose anomaly discovery as a scope change requiring admin review.

## W2–W4 — Light-curve preparation & visual analysis

Minimum reproducible processing:

```text
Raw light curve (Bronze)
  -> verify scientific time basis + flux definition + quality flags
  -> remove/mark invalid data, preserve masks and intervals
  -> detrend/normalize using versioned rules (don't remove transits)
  -> candidate/star joins + splits
  -> derived transit / variability features and traceable plots (Silver/Gold)
```

Provide:

- Raw/processed light curve plots, quality flags, selected interval labels and units.
- Missing-data handling and deterministic preprocessing pipeline; before/after sample counts.
- Derived candidate-linked features such as transit depth, duration, possible periodicity/SNR **when scientifically measurable**; output null/unknown instead of guesses.
- A documented **baseline** (for example interpretable tabular/classical classifier with real features) before attempting a 1D CNN/sequence network.
- By **29 Oct**, stable output schema/payload including candidate/source IDs, mission, dataset version, flux/time units, and label semantics.

## W5–W7 — Candidate confidence modeling

1. Separate train/validation/test by **target star or another defensible independent entity**; prevent repeated quarters/sectors of the same star crossing partitions, and justify choices when labels are at catalog level.
2. Use imbalanced classification metrics: **PR-AUC**, class-specific precision/recall, confusion matrix and (if interpreting probability) calibration/Brier score; also show class prevalence. Accuracy alone is not acceptable.
3. Document preprocessing leakage checks (e.g. do not include catalog disposition as a predictor), experiment seeds, feature definitions and excluded fields.
4. Train/evaluate a simple baseline; compare an advanced model only if actual sample size and time permit.
5. If score is **not calibrated**, label it “model score” and do not display “96.3% chance of being a planet.” If calibrated, document calibration dataset and limits before calling output candidate confidence percentage.
6. Track data/model versions in MLflow if provisioned or in an equivalent reproducible local manifest while offline.
7. Supply candidate-linked results and explanation/uncertainty metadata to **Fares Ahmed** by **26 Nov**. Inform Shahd about plot/explanation UX requirements.

### Proposed prediction contract (not a real score)

```json
{
  "candidate_id": "verified-join-id",
  "light_curve_id": "verified-lightcurve-id",
  "mission": "verified-mission",
  "model_version": "model-v0.1",
  "dataset_version": "source-snapshot",
  "inference_time_utc": null,
  "raw_model_score": null,
  "calibrated_probability": null,
  "is_calibrated": false,
  "metrics_reference": "experiment-or-report-id",
  "label_provenance": "catalog-disposition-and-meaning",
  "limitations": []
}
```

Return a score only after model inference. No test fixture may be used as evidence of true candidate confidence.

## Acceptance criteria

- [ ] Real downloaded Kepler/TESS sample with accurate time/flux/quality meaning.
- [ ] Positive/false-positive label provenance documented, including uncertain labels.
- [ ] Candidate/star links agreed with Fares Ahmed; ambiguous joins do not silently succeed.
- [ ] Plots and preprocessing reproducible; missing values and quality flags handled correctly.
- [ ] Leakage-safe split, class balance, PR-AUC and precision/recall reported on held-out data.
- [ ] Probability claims require demonstrated calibration; otherwise UI uses “uncalibrated model score.”
- [ ] Data/model/processing versions and failure scenarios logged.
- [ ] Contract consumed by Fares Ahmed without conflating confidence with research priority.
- [ ] Work stays on `zeina-emad`; **admin** merges PR to `main`.

## Recommended issue sequence

`ZE-01` Exact LC & labels source → `ZE-02` Candidate join proof → `ZE-03` Time/flux cleaning and plot → `ZE-04` Leakage-safe baseline → `ZE-05` Validation/calibration → `ZE-06` Prediction contract + Fares integration → `ZE-07` Scientific reproducibility.

## Codex / Antigravity split

**Codex:** retrieval notebooks, deterministic preprocessing, split/tests, ML training and evaluation, inference contract.  
**Antigravity:** light-curve display semantics, uncertainty/caveat communication, labeling of confidence, interpretation UX and error/empty states.  
**Human Zeina:** verify official science definitions and labels, inspect plots and report reproducibility.

See [`github.md`](../../github.md) for repository policy and [research handoffs](../README.md).
