# High-resolution building change · 15 December 2026

**Development only.** The strongest S2Looking result found 35.29% of newly built area and 27.70% of demolished area on the validation subset. Keep building detection off the public site. These models label changed pixels, not individual buildings or all existing roofs. No final test or deployment benchmark was run.

## Data and leakage audit

The pilot uses the first training and validation file from each pinned mirror. Additional files in the full archive do not enter this experiment. The original 1024 × 1024 image pairs stay outside Git. At preparation time RGB is averaged to 512 × 512 and masks use nearest-neighbor sampling.

| Source | Original train / validation | Retained train / validation | Target |
|---|---:|---:|---|
| [S2Looking](https://github.com/S2Looking/Dataset) | 219 / 167 | 218 / 166 | Construction and demolition |
| [LEVIR-CD](https://justchenhao.github.io/LEVIR/) | 112 / 64 | 107 / 61 | Any building change |

The [S2Looking paper, Figure 2](https://www.mdpi.com/2072-4292/13/24/5094) defines label 1 as newly built and label 2 as demolished. The [official label range checksums](building-labels.json) cover 3,500 training and 500 validation pairs. For every pilot pair both masks were combined and compared with the authors' binary mask and the mirror before resizing. On training sample 3975 the two decoded mirror images separately matched the original dates pixel for pixel. Overlapping directions were ignored, affecting 34,011 training and 25,442 validation cells at analysis scale. Training included 566,629 construction versus 211,754 demolition cells. Fewer demolition examples and small change fractions complicate training.

Eight LEVIR-CD masks were excluded for nonbinary values. S2Looking training pair 3578 shared an exact RGB image with validation pair 3308. Validation pair 1131 also overlapped 4880. Retaining validation first left 1,104 distinct decoded RGB hashes across 552 pairs. Exact hashes cannot establish geographic independence or detect all near duplicates. No comparison with the earlier low-resolution Landsat results is valid across these datasets.

[Image file manifest](building-pilot.json) · [Individual fits, confusion matrices and excluded IDs](building-fits.json) · [Combined predictions](building-symmetry.json)

## Validation

| Training and prediction | Directional F1 | Construction recall | Demolition recall | Stable false flags | Binary F1 | LEVIR-CD binary F1 |
|---|---:|---:|---:|---:|---:|---:|
| S2Looking, mean of three runs | 26.04% | 37.04% | 28.58% | 1.74% | 26.86% | 15.87% |
| Mixed, mean of three runs | 25.34% | 34.97% | 9.01% | 1.06% | 25.95% | 4.78% |
| S2Looking ensemble | 32.17% | 36.27% | 27.57% | 1.01% | 33.10% | 16.15% |
| S2Looking ensemble, both orders | 33.07% | 35.29% | 27.70% | 0.88% | 34.06% | 16.62% |
| Mixed ensemble | 29.67% | 34.79% | 6.49% | 0.66% | 30.45% | 0.86% |
| Mixed ensemble, both orders | 29.65% | 22.33% | 19.91% | 0.31% | 30.74% | 11.08% |

Only the last column uses LEVIR-CD. Binary F1 credits changed area regardless of direction. Directional F1 pools correct construction and demolition cells and penalizes reversal. All pairs were scored with no gate. The first 20 validation pairs per dataset also had identical-date and two-cell horizontal shift controls, cropping eight columns per side. Both S2Looking ensemble approaches produced zero false pixels on those S2Looking controls. The raw scores include control counts and GPU allocation. No CPU release budget was tested.

All six fits use a shared-encoder U-Net, 600 AdamW steps, 8 crops of 128 × 128, seeds 41–43, focal and Dice losses, date reversal with correct target swaps, rotations, change sampling and unchanged controls. The mixed arm replaces one in four updates with LEVIR-CD, summing probabilities of change across directions. It reduces directional supervision to 450 steps. Two mixed fits never predicted demolition. Averaging the three runs' logits and adding reverse-order logits with their directions swapped partially recovers demolition but costs construction recall. Do not interpret the small differences as independent improvements. Next compare full-resolution crops with a fixed number of directional updates and separate binary pretraining, then validate on independent geography.

## Reproduction

Use Python 3.12 with requests, PyArrow, NumPy and Pillow for the download and preparation. Add the project imagery training dependencies including CUDA PyTorch 2.7.1 and OpenCV for fitting. Supply a fresh local folder outside Git as $root. Use the pilot manifest even if additional files have arrived.

```powershell
$raw = "$root/bronze/raw"
python scripts/download_building_research.py $raw
python scripts/download_building_directions.py "$raw/directions"
python scripts/prepare_building_research.py $root AI/evaluations/2026-12-15/building-pilot.json
$env:CUBLAS_WORKSPACE_CONFIG=':4096:8'
python scripts/train_high_resolution_buildings.py $root "$root/fits.json"
python scripts/evaluate_building_symmetry.py $root "$root/fits.json" "$root/symmetry.json"
```

To resume the larger training and validation download use `python scripts/download_building_research.py $raw --limit 0`. No test images are requested. Preserve the pilot cache separately. [LEVIR-CD](https://justchenhao.github.io/LEVIR/) permits academic use only. Commercial rights for S2Looking have not been established. Keep all imagery and trained artifacts local and resolve rights before product use.
