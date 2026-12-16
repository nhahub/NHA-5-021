# Vegetation boundary experiment · 15 December

The three-network boundary ensemble is the leading candidate for further evaluation. On ten reused development cities it located 48.82% of changed pixels. It still missed more than half. No deployment or independent accuracy claim follows from this run.

| Method | Directional F1 | Gain recall | Loss recall | Change located | Near-edge change located | Stable false flags |
|---|---:|---:|---:|---:|---:|---:|
| Production replay | 18.72% | 8.83% | 24.82% | 19.17% | 15.87% | 8.90% |
| Per-date | 42.62% | 28.08% | 52.05% | 43.99% | 40.09% | 6.34% |
| Per-date ensemble | 44.38% | 29.85% | 53.35% | 45.33% | 41.52% | 6.06% |
| Per-date ensemble with flips | 44.71% | 29.99% | 53.80% | 45.65% | 41.85% | 6.02% |
| Boundary loss | 45.03% | 32.30% | 54.41% | 47.19% | 43.59% | 6.35% |
| Boundary ensemble | 47.42% | 34.28% | 56.15% | 48.82% | 45.32% | 5.88% |
| Boundary ensemble with flips | 47.72% | 34.36% | 56.40% | 49.01% | 45.53% | 5.79% |
| Boundary plus temporal loss | 43.45% | 31.40% | 53.31% | 46.22% | 42.67% | 6.77% |
| Boundary plus temporal ensemble | 47.01% | 34.15% | 56.50% | 49.00% | 45.59% | 6.13% |
| Boundary plus temporal ensemble with flips | 47.54% | 34.54% | 56.95% | 49.39% | 46.00% | 6.04% |

[Machine-readable results](vegetation-boundaries.json) · [Original protocol](diagnosis.md)

- Same 137 training pairs in 48 cities, eight epochs, 144 updates per run, seeds 41–43. The only extra supervision is a focal term weighted 0.75 on a five-cell morphological gradient of each date's training mask. The temporal variant also penalizes wrong signed differences. No reference masks enter inference.
- Near-edge recall measures any detected direction among the 63,738 changed cells within two grid cells of either date's boundary. The denominator includes unsupported cells. Directional F1 requires correct direction at the exact cell. Scores pool ten cities per run, then average the three runs for individual networks. Ensembles average logits across the three seeds before thresholding. Flips add separate horizontal and vertical passes.
- Matched boundary gain was 2.41 points for individual networks (paired city bootstrap 95% interval +1.26 to +3.74) and 3.04 points for the ensemble (+1.16 to +5.30). Use paired_intervals in evaluate_vegetation_unets.py with expanded_ensemble as the reference and edge_ensemble as the challenger to reproduce the latter. Both use 2,000 draws, seed 20261215, conditional on these fits. Single-network false flags increased slightly. Temporal loss failed to improve the point estimate. Mirrored inference added only 0.30 points to the boundary ensemble, inside the historical 1.63-point tie band, with nine forward passes instead of three.
- All ten real pairs and ten two-cell shifts were answered per method, with no shift false flags. All ten shadow controls were withheld. The gate deserves credit for those abstentions. Independent regions, additional lighting controls and CPU and memory budgets remain open. Keep the public model unchanged.

Run from the repository root in the imagery training environment with the local city archive. The validation files share a directory with reserved data. The script selects only validation names from the cohort file.

```powershell
$env:CUBLAS_WORKSPACE_CONFIG=':4096:8'
python scripts/diagnose_vegetation_coverage.py "$archive/city-cover-78" vegetation-boundaries.json --boundaries
```
