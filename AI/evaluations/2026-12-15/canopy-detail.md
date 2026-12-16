# Vegetation boundaries in paired RGB images

**15 December 2026 · Development only.** The candidate detects vegetation gain and loss. Grass is not separately labeled. No production model or water behavior changed.

[Training and hashes](canopy-training.json) · [Ten validation cities](canopy-ten.json) · [27 previously studied cities](canopy-27.json) · [Earlier reference](vegetation-boundaries.md)

| Cities and method | Directional F1 | Boundary F1 | Boundary change recall | Stable false flags |
|---|---:|---:|---:|---:|
| 10, previous boundary ensemble | 47.42% | 44.74% | 45.32% | 5.87% |
| 10, contour ensemble | 51.68% | 49.47% | 53.13% | 6.07% |
| 10, contour with agreement | 51.79% | 49.40% | 50.58% | 5.41% |
| 27, previous boundary ensemble | 49.60% | 48.69% | 50.24% | 5.87% |
| 27, contour ensemble | 52.94% | 53.38% | 56.34% | 5.99% |
| 27, contour with agreement | 53.15% | 53.41% | 54.10% | 5.42% |

Boundary F1 checks the exact cell and direction within two cells of either reference edge. Boundary change recall counts either direction. Unsupported changes count as missed. The paired 95% intervals for boundary F1 gain with agreement are +3.23 to +6.35 points across ten cities and +2.85 to +6.60 across 27 (2,000 city draws, seed 20261215). Both groups have been inspected during development. The reserved cohort remains unopened.

The same 137 training pairs from 48 cities train each arm with seeds 41, 42 and 43. The eight-epoch reference reproduced the original validation counts on the training device. The CPU replay is used for the table. The new 24-epoch runs use 128-pixel crops, normalized RGB, excess green and local contrast, a green-red ratio, rotations, lighter color jitter and cosine decay. The contour variant adds a 0.18-weighted three-cell morphological gradient loss. Its small difference from the contrast run alone is inside the 1.63-point historical tie band. Do not credit the whole gain to the contour term.

The agreement rule requires two seeds supporting the same direction as the mean logits. It sacrifices some recall for fewer false flags. A second diagnostic checks whether a channel-neutral brightness multiplier explains at least 99.9% of cells within 1.5 RGB units while at least 5% visibly change. This withheld the remaining Memphis shadow comparison, which otherwise generated 1,401 false pixels with agreement. All 37 real pairs and 37 two-cell shift controls were answered with zero shifted false flags. All 37 shadow and 37 tint controls were withheld. Abstaining on a controlled exposure change cannot establish robustness to real shadows. Tiny changes in predominantly dimmed scenes could also be withheld.

## Reproduce

Use the external city archive, including the previously reported 20 and seven city groups. The replay verifies weight hashes and training separation. The input manifests and trained files stay local.

~~~powershell
$env:CUBLAS_WORKSPACE_CONFIG=':4096:8'
python scripts/evaluate_canopy_detail.py "$archive/city-cover-78" "$archive/canopy-detail"
python scripts/replay_canopy_detail.py "$archive" "$archive/canopy-detail"
~~~

An independent regional comparison and a CPU latency and memory check are still required before deployment.
