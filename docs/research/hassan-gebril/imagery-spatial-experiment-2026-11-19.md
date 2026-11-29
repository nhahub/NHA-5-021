# Imagery spatial experiment — 19 November 2026

## Scope and acceptance

Continue F4 toward same-area, different-year water/farmland change masks and
grounded descriptions. Compare spatial learning against the initial pixel model,
check separation of training and evaluation data, and prepare independent Delta
reference work. All changes and weights remain local on `hassan-gebril`.
Researcher-facing acceptance requires reliable class-specific evaluation and
independent target-region evidence; simply completing a training run is insufficient.

## Corrected data split

The first check looked only for identical whole images. A new audit made 1,818
same-year comparisons between tile groups using
[SIFT features](https://docs.opencv.org/4.x/da/df5/tutorial_py_sift_intro.html), then
verified candidate translations against the original RGB pixels. It confirmed
99 overlapping observation pairs, 84 of them across the original training/test
split. In 28 observation years, groups 20/21/22 share 137-pixel strips with test
groups 30/31/32. The matched RGB pixels are near-exact under the recorded check.
The audit inspected images, not test labels or test model performance.

The v2 split excludes all three overlapping training groups. Validation and test
identities remain fixed; no reserved observations were moved into training.

| Assignment | Tile groups | Pairs |
|---|---|---:|
| Train | 10, 11, 12 | 606 |
| Validation | 00, 01, 02 | 567 |
| Reserved test | 30, 31, 32 | 606 |
| Excluded overlap buffer | 20, 21, 22 | 606 |

All originals are preserved. New experiments additionally exclude 32 border
pixels on each side. No verified overlaps remain between active split groups
under this check. Feature matching can miss narrow or textureless overlaps;
geographic independence is still unproven without source coordinates. The entire
benchmark remains one region in China.

The first model was already fitted on overlapping v1 training imagery. It must
never use the v2 test group as unseen evaluation. Its earlier validation result
is retained as historical evidence; the detected overlap did not involve the
validation groups. New models start afresh on v2. Test performance remains unmeasured.

Catalogues: `landsat-scd-pairs-v2.jsonl`, `landsat-scd-quality-v2.json`, and
`landsat-scd-spatial-audit-v2.json` under `data/Imagery_Data/gold/catalogs/`.
The original audit and v1 catalogues remain available for provenance.

## Controlled forest experiment

Two new forests use identical samples, configurations and seeds. One uses the
14 original paired-pixel features; the other adds valid-normalized means,
standard deviations and signed mean differences in 5 × 5 and 17 × 17 windows.
Training samples are uniform within each training pair rather than balanced
equally across classes. Validation uses identical seeded pixel locations and
valid-area weights for every model. Only the comparison between the two new
forests isolates neighbourhood features: the historical model also differs in
training data, sampling and forest configuration.

| Model | Change precision | Change recall | Mean class IoU |
|---|---:|---:|---:|
| Historical balanced pixel forest, rescored | 40.11% | 89.12% | 11.67% |
| New uniform pixel forest | 69.98% | 42.53% | 13.18% |
| New uniform neighbourhood forest | 73.21% | 43.70% | 13.54% |

Neighbourhood features give a modest improvement over the matched pixel control.
False positives fall relative to the historical model, but recall also falls
substantially; it would be misleading to present precision alone as success.
Transition classification remains weak. The saved results and weights are in
`output/landsat-scd-context-control/`. These are sampled validation estimates,
not independent test results or evidence of Nile Delta performance.

## Spatial neural experiment

A small U-Net consumes ordered earlier RGB, later RGB and signed differences.
It learns from paired 128 × 128 crops, with identical rotations/reflections
applied to both images, labels and valid masks. Temporal order is never reversed.
Unlabelled/padding pixels do not contribute to loss. Moderate, bounded class
weights and a binary Dice term reduce the dominance of unchanged pixels.

Validation evaluates every valid pixel of all 567 validation images after the
same border exclusion. A second score uses exactly the forest experiment's
sample locations and weights for a direct comparison. The best checkpoint is
chosen by full-validation mean class IoU, so its score is a model-selection score,
not an independent final evaluation. No model prediction becomes a reference label.

The experiment uses an isolated Python 3.12 environment and the official
[PyTorch 2.7.1 CUDA 11.8 distribution](https://pytorch.org/get-started/previous-versions/)
for the local GTX 1660 SUPER. The downloaded wheel must match publisher SHA-256
`80855ec840b7b06372ff43535d01393a8ec101842618d1f9ed629572b52aed71`.
Run completion, actual library versions, checkpoint/source hashes and metrics
are established by `output/landsat-scd-spatial/metrics.json`, not this design note.

The run completed: 489,018 parameters, 12 rounds × 120 optimizer updates,
eight random 128 × 128 crops per update (11,520 crop instances). The best
checkpoint was round 12. The training/validation loop took 357 seconds on the
GPU; this excludes the environment download, preparation and final diagnostics.

| Neural evaluation | Change precision | Change recall | Change IoU | Mean class IoU |
|---|---:|---:|---:|---:|
| Exact forest sample locations and weights | 61.38% | 61.63% | 44.41% | 16.57% |
| All 51,250,427 valid validation pixels | 61.55% | 61.72% | 44.55% | 16.68% |

Against the matched neighbourhood forest, the neural model improves mean class
overlap and recall, but reduces precision. It is not an across-the-board win.
Its water transition IoUs on full validation are 0.033% (desert → water),
0.015% (water → farmland) and 0.717% (water → desert). All are below 1%, so water
gain/loss descriptions from this checkpoint would be unreliable. Desert →
farmland reaches 48.82% IoU; other transition classes remain uneven.

A fixed 96-pair training diagnostic gives 23.35% mean class IoU, versus 16.68%
on validation. These populations differ in geography and class mix; this does
not isolate underfitting from generalization failure. The data imbalance, limited
geographic diversity, RGB-only inputs and short initial training budget remain
plausible contributors, not established sole causes. Test pixels were not scored.

The saved checkpoint, executed-source snapshots, learning history, full and
matched-sample confusion matrices, four class-mask examples and explicitly
labelled predicted/reference descriptions are in `output/landsat-scd-spatial/`.
The [numerical neural-run evidence](results/landsat-spatial-v2.json) and
[matched forest comparison](results/landsat-context-control-v2.json) are also
retained in the repository, with hashes linking them to the original local
metrics. Model weights and executed-source snapshots remain local.
Next work should address rare-class learning and geographic coverage, review
Delta reference labels, and compare a longer or pretrained spatial model under
the same split. No production or Egypt-accuracy claim is justified by this run.

## Delta reference preparation

A numerical-storage defect was discovered while inspecting the reference
previews: the initial collector inherited the final aerosol band's uint8 output
profile even though the combined source array was uint16. This truncated the
saved GeoTIFF values. The earlier dtype verification was insufficient. The
original full-window display PNGs were generated from the in-memory source
arrays and were unaffected, but the first reference packet derived from the
saved files was invalid and has been rebuilt.

All eight windows were recollected after forcing uint16 output. Each stored
nine-band array was compared pixel-for-pixel with the downloaded native arrays,
and cached files now reject the wrong dtype. Regression tests reproduce the
mixed uint8-QA/uint16-reflectance case. The 16 faulty files and associated records
are preserved under `raw/landsat-c2-delta/quarantine-uint8-2026-11-19/` and must
never be used as source data. Current source catalogues and reference provenance
refer to the corrected files; original unreviewed label templates were retained.

`data/Imagery_Data/silver/processed/delta-reference-v1/` contains 64 non-overlapping
128 × 128 paired review tasks from the four application-area pairs. Each task
has normal-colour and infrared previews, a joint quality mask, two georeferenced
land-cover label templates and source-linked review metadata. All 128 new label
rasters start at 255 (unreviewed). **Zero tasks currently supply accepted reference
labels.** This packet is preparation for annotation, not a new labelled dataset.

Each date is labelled independently: water, cultivated farmland, other vegetation,
built surface, bare ground, uncertain or unreviewed. A second reviewer checks the
interpretation and registration. The validator rejects incomplete labels,
unknown classes, shifted grids, absent independent review and wholly uncertain
masks. Only common valid, known-class pixels can enter a later comparison.
Temporal land-cover labels do not capture every possible within-class change.

## Reproduce and inspect

Install the spatial requirements in an isolated environment; use the linked
official CUDA wheel command when GPU training is intended. Preserve the existing
viewer environment. The initial forest runs used the already-installed Conda
scikit-learn 1.9.1; inspect their saved versions before loading their checkpoints.

```text
python scripts/audit_landsat_spatial_split.py
python scripts/prepare_landsat_spatial_split.py
python scripts/train_landsat_context_control.py
python scripts/train_landsat_spatial.py
python scripts/prepare_delta_reference.py
python scripts/validate_delta_reference.py
python scripts/review_landsat_dataset.py
```

The scripts retain existing experiments and reference edits. Use
`validate_delta_reference.py --require-complete` for downstream work that must
refuse unreviewed data. Tests cover paired augmentation, temporal direction,
ignored-label loss, overlap detection, metric interpretation and reference gates.
The local gallery is `output/landsat-dataset-review/index.html`.

Verification so far: the complete repository suite passed 133 tests with no
failures, errors or skips. After adding cached-preview regeneration, the focused
three-test native-storage suite also passed. The old v1 training split and
`--require-complete` on the unreviewed Delta packet both fail as intended.
