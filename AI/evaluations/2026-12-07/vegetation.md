# Regional vegetation change evaluation

The production model stays in service. The two challengers gained 2.63 and 3.95 percentage points in pooled directional F1 across the three fresh regions. Both paired 95% intervals included zero. The 27 tiles come from three geographic clusters. Using each pixel or adjacent tile as an independent geographic sample would overstate precision.

| RGB method | Regional F1 gain over production, points (95% interval) | City change pixels found | City stable pixels flagged | Shifted stable pixels flagged |
|---|---:|---:|---:|---:|
| Registered production | Reference | 26.72% | 12.80% | 0% |
| Segment both dates then compare | +2.63 (−0.45 to +8.73) | 50.92% | 6.95% | 0.79% |
| Paired directional classifier | +3.95 (−2.20 to +12.14) | 13.33% | 0.26% | 0% |

The intervals average seeds 41–43 and resample whole regions 2,000 times. The three diagnostic columns use the prespecified first seed. The 20 city pairs have been examined previously. Production and both challengers answered all 20, and all 80 shifted controls. The per-date approach recovered more city change and introduced false change under small shifts. The paired model missed many real gains. In Zambia its gain recall was 0.13% versus 32.38% for production on the annual reference.

All methods share the production registration and lighting checks. They answered nine of nine tiles in Sinop, nine of nine in Lusaka and six of nine in Kafr El Sheikh. All-pairs metrics count withheld changes as misses. The [machine-readable report](vegetation-results.json) includes gain/loss precision and recall, answered-only scores, abstentions, timings and source IDs. Nineteen of 20 shadow-only pairs were withheld. The remaining shadow example still produced false flags under production. The localized-edit panel has no direction labels. It checks that the gate permits localized changes.

The regional references require adjacent-year agreement in annual land-cover maps. These maps approximate acquisition-date conditions and can miss short-lived changes. The smallest defensible unit for geographic uncertainty here is the region. More independently labeled regions are needed for release. The RGB endpoint continues to report water as inconclusive. In the earlier per-date water experiment in Xinjiang, there were zero correct detections among 619 labeled gains and 1,446 losses. [Earlier water assessment](../2026-12-05/city-round-report.md)

To reproduce, use the original city archive and the raster/imagery dependencies. The acquisition script stores selected 2020/2023 Sentinel-2 scenes, reference windows and checksums in the local regional cache. The experiment fits 48 city tiles with separate training and evaluation cities.

```sh
python scripts/acquire_vegetation_regions.py REGIONAL_CACHE --protocol AI/evaluations/2026-12-07/vegetation-protocol.json
python scripts/evaluate_pilot_vegetation.py CITY_ARCHIVE REGIONAL_CACHE vegetation-results.json
```

The first-seed median CPU times across the 20 city pairs were 193 ms for production, 263 ms for per-date and 241 ms for paired inference. Challenger timings include calling the production pipeline to reuse its exact registration. The previously measured production cold request took 1.08 s and peaked at 255.1 MiB. No new artifact was promoted for a standalone deployment memory test. [Release measurements](../2026-12-06/release-selection.md)
