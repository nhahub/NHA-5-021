# Construction and demolition from paired RGB imagery

**15 December 2026 · Development only.** The full training run found more demolitions. Its combined directional score did not improve reliably and it incorrectly marked more stable ground. Do not deploy this experiment. These scores describe changed pixels, not counts of individual buildings.

## Screened data

| Source | Listed train / validation | Accepted train / validation | Validation compared |
|---|---:|---:|---:|
| LEVIR-CD | 445 / 64 | 421 / 61 | 61 |
| S2Looking | 3,500 / 500 | 3,287 / 493 | 490 |

[24-file inventory](building-full-manifest.json) · [Source labels](building-labels.json) · [Excluded IDs and training hashes](building-full-fit.json) · [Comparison and controls](building-full-validation.json) · [Earlier experiment and use restrictions](building-high-resolution.md)

The screen rejected 27 nonbinary LEVIR-CD masks, 68 S2Looking training pairs sharing a date with validation and 152 within-split duplicates. All validation dates were reserved before selection. The comparison additionally excluded three tiles seen in pilot training. No test images were opened. Pixel-identical dates were screened by decoded RGB hash. Spatial independence is unproven.

Every seed saw all 3,708 training pairs through six reproducible views per pair (22,248 crops). Five 128-pixel views use the native grid, with three uniform positions and two favoring labeled changes. The last downsamples a 256-pixel context. Targeted positions fall back to other change or a uniform crop. This covers all pairs, with partial pixel coverage. S2Looking has 29,011,587 construction and 13,569,581 demolition training pixels before cropping. Both-label pixels are ignored.

A shared U-Net encoder and dilated context feed an ordered decoder that exchanges construction and demolition when the dates are reversed. Binary pretraining uses LEVIR-CD for six passes, then six directional passes use S2Looking. AdamW, cosine decay, focal plus Dice loss, rotations, exposure jitter and shifted unchanged examples are fixed across seeds 41–43. Training size, sampling, architecture and optimization all changed, so the effect of data volume alone is unknown.

## Matched results on 490 S2Looking validation pairs

| Model and grid | Construction recall | Demolition precision | Demolition recall | Demolition F1 | Directional F1 | Stable false flags |
|---|---:|---:|---:|---:|---:|---:|
| Pilot, both orders, 512 | 38.31% | 31.78% | 27.03% | 29.21% | 35.51% | 0.84% |
| Full, 512 | 49.60% | 32.62% | 33.02% | 32.82% | 34.80% | 1.52% |
| Full, 1024 | 53.72% | 27.99% | 38.00% | 32.24% | 34.45% | 1.83% |

The paired 512-grid demolition recall difference has a 95% tile bootstrap interval of +2.21 to +10.20 percentage points. Directional F1 spans −3.47 to +2.10 points. Stable false flags increased by 0.48 to 0.89 points. These 2,000 paired resamples use seed 20261215 and condition on the trained ensembles. They do not establish regional transfer. The native grid changes label sampling too.

On the 166 original validation pairs, directional F1 fell from 33.07% to 29.06%. On the 324 additional pairs, it moved from 36.78% to 38.15%. On LEVIR-CD, binary F1 rose from 16.62% to 19.06% while stable false flags rose from 3.41% to 5.88%. All full ensembles returned zero false flags in the identical and two-pixel shift controls on the first 20 pairs per source, excluding eight side columns. Next test hard negatives from unchanged development roofs, roads and shadow edges. Reserve independent geography for a frozen evaluation.

## Reproduction

Use the [pilot procedure](building-high-resolution.md) first to regenerate its cache and reference weights. Keep the same external root. Use PyArrow for preparation and the recorded CUDA PyTorch environment for training and comparison. The supplied manifest records the pinned source revisions. The scripts check hashes and fail on mismatched pilot artifacts. Retain the recorded Windows line endings for the pilot index.

~~~powershell
python scripts/download_building_research.py "$root/bronze/raw" --limit 0
python scripts/prepare_full_buildings.py "$root"
$env:CUBLAS_WORKSPACE_CONFIG=':4096:8'
python scripts/train_full_buildings.py "$root"
python scripts/evaluate_full_buildings.py "$root" "$root/full-training/validation.json"
~~~

No public model, weights, or rasters are included. The experiment inherits LEVIR-CD academic-use restrictions and unresolved commercial permissions for S2Looking.
