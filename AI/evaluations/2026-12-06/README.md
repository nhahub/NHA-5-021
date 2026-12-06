# Model and archive evaluation, 6 December 2026

**Decision.** Keep Sentinel v2 as the default for website RGB comparisons and keep water inconclusive. Neither satellite candidate passed the [precommitted release gates](gates.json). Both experiments ran on a GeForce GTX 1660 SUPER. No research weights are served. The [light-curve restoration audit](../../../data/lightcurves/restoration-audit.md) reconciles the historical data. See the [fixed-star learning curve](transit-learning-curve.md) and [registration/lighting evaluation](abstention.md) for the other experiments.

## RGB vegetation

The lighter candidate was AllenAI's Sentinel-2 single-image RGB ResNet50. It accepts three display bands and can consume the website input. The publisher specifies Sentinel-2 true-color imagery at 10 m and division of 8-bit values by 255. On city RGB tiles, scale and rendering can differ from pretraining. The independent regional panel uses native Sentinel-2 true color at 10 m. The downloaded checkpoint is 215,683,597 bytes. Its SHA-256 is verified before loading. The card specifies ODC-BY for model weights despite the Hub's Apache metadata badge. [Satlas model card](https://huggingface.co/allenai/satlas-pretrain) Â· [Publisher usage notes](https://github.com/allenai/satlaspretrain_models)

Each date was encoded with frozen features from the stem through layer 2. Two supervised heads learned either per-date vegetation masks or the three change classes directly. The 27-city comparison reused the previous three city-grouped folds and seeds 41â€“43. Model fitting never used the evaluation city's images. Intervals resample cities together across competing methods.

| City RGB arm | Directional F1 | Paired difference from v2, 95% CI (points) |
|---|---:|---:|
| Shipped v2 | 19.84% | reference |
| Previous per-date vegetation | 45.46% | +22.09 to +29.57 |
| Satlas per-date | 27.21% | +4.88 to +9.88 |
| Satlas two-date | 28.92% | +5.34 to +13.18 |

Satlas's two heads scored 18.26 and 16.54 points below the previous per-date candidate. See [predictions and paired intervals](satlas-city.json).

### External geographic transfer

For Chaco, Argentina, and Stung Treng, Cambodia, we froze coordinates, seasons, selection and reference rules before predicting. Each region contributes nine adjacent test tiles. These are two geographic observations. The reference requires two consecutive annual maps to agree at each endpoint. Annual mapped vegetation is a coarse proxy and can disagree with seasonal or acquisition-date vegetation. Only joint clear-surface and valid reference pixels enter scoring. Annual labels are excluded from the model inputs and registration. [Selection protocol](vegetation-region-protocol.json)

| RGB arm | All-pairs F1 | Paired F1 difference CI vs v2 (points) | Gain recall | Loss recall | Stable falsely flagged |
|---|---:|---:|---:|---:|---:|
| v2 | 0.77% | reference | 14.93% | 13.25% | 27.82% |
| v3.1 | 0.80% | 0.00 to +0.13 | 11.40% | 13.14% | 26.12% |
| Per-date vegetation | 2.12% | 0.00 to +1.83 | 2.89% | 19.68% | 17.01% |
| Per-date vegetation + revised gate | 2.12% | 0.00 to +1.83 | 2.89% | 19.68% | 17.01% |
| Satlas per-date | 1.51% | âˆ’0.02 to +0.73 | 2.46% | 15.89% | 15.31% |
| Satlas two-date | 2.22% | 0.00 to +1.45 | 0.16% | 8.91% | 5.03% |

All 18 pairs received answers. Chaco supplied 589,824 stable cells and no annotated transitions. Cambodia supplied 575,103 valid cells, including 623 gains and 9,021 losses. This panel measures false positives on stable surfaces well within these scenes, but only one region contributes measured recall. Across regions, no lower confidence bound for an F1 gain exceeds zero. The candidate models also fail the one-point directional recall gate. Differences below the previously measured 1.63-point F1 seed range are treated as indistinguishable. [Independent-region counts, provenance and intervals](vegetation-regional-metrics.json)

## Six-band water experiment

IBM/NASA Prithvi-EO-2.0-300M was selected for calibrated optical data. Its downloaded checkpoint is 1,326,658,396 bytes under Apache-2.0. TerraTorch supplied the encoder. We verified the checkpoint digest and loaded all encoder parameters, with positional encoding adapted for one frame. Each observed date was encoded separately. Six bands were arranged as blue, green, red, narrow NIR, SWIR1, SWIR2. The inputs are 224 Ã— 224 windows on a 30 m grid. HLS S30 bands or same-day Sentinel-2 L2A reflectance were mapped to the six channels, scaled to reflectance Ã— 10,000 and standardized using the published band means and standard deviations. Source L2A pixels were averaged and categorical layers resampled by nearest neighbor. Per-date and paired linear heads used the same event split and three seeds. One training event and a 16-pixel encoder patch limit the conclusions about narrow shorelines. [Model card](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M) Â· [Model configuration](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M/blob/main/config.json)

One event provided validation. Two test windows had joint valid pixels, 981 in EMSR427 and 13,918 in EMSR446. Zomba had zero usable overlap and remains in the record. The two scored windows contained **no labeled gain or loss** after the validity masks. A zero denominator makes both recall values unmeasurable. Across the two measured regions and three seeds, false flags on stable dry ground were 5.59% (95% geographic interval 4.81â€“11.76%) for the per-date head and 9.35% (0â€“10.53%) for the paired head. Stable-water false-flag rates were 13.37% and 12.77%, respectively. Both dry-ground point estimates exceed the 1.22% release limit. Class-level precision, F1, IoU, denominators and undefined intervals are preserved in the [water report](prithvi-regional-metrics.json) and [per-event counts](prithvi-floods.json). WorldFloods v2 carries CC BY-NC 4.0. These are local research results. [Source and license](https://huggingface.co/datasets/isp-uv-es/WorldFloodsv2)

The [supplementary shoreline study](shoreline.md) scored 881 real reference transitions in disjoint windows of the same regions. All heads missed every labeled loss. It supports the decision to keep water inconclusive.

The previously scored Xinjiang RGB pairs do not supply these six calibrated bands. The five flood events lack vegetation annotations. The 27-city RGB folds therefore cannot supply a fair Prithvi training or evaluation panel. The earlier zero directed RGB water hits in Xinjiang still stand. There is no matched multispectral head-to-head claim for those folds. A useful next water test needs independently dated shoreline transitions across several regions plus labeled stable shadows, roofs, asphalt and burn scars. Freeze its geographic split and coverage requirements before predictions.

No candidate reached the scientific promotion gates, so there is no exported candidate ONNX, CPU latency ratio or release claim. The shipped v2 ONNX is 11,579,027 bytes. The larger source checkpoint sizes are not ONNX deployment measurements. For consolidation, retain one website default and test the registration layer independently of its weights. Retiring v3 or v3.1 would require a separate decision after a representative, acquisition-date holdout supports that change.

## Reproduction

Keep imagery, source weights and local arrays outside Git. LOCAL is a fresh evidence directory. TERRAIN and FLOODS are raw window caches, PANELS holds intermediate RGB tiles, and WEIGHTS is the path to the pinned Prithvi checkpoint. The RGB city scripts also use the [December 5 location registry and caches](../2026-12-05/city-round-report.md). Place the checksum-verified Satlas checkpoint under the project output cache as sentinel2_resnet50_si_rgb.pth. Python dependencies for acquisition include rasterio, pyproj, pandas, NumPy and requests. Inference and training also use OpenCV, Pillow, ONNX Runtime, scikit-learn, PyTorch, torchvision, timm and TerraTorch. Resource selection protocols and input hashes accompany the metric JSON files.

    python scripts/acquire_vegetation_regions.py TERRAIN
    python scripts/evaluate_satlas_city_heads.py LOCAL/satlas-city.json
    python scripts/evaluate_vegetation_regions.py geometry TERRAIN PANELS LOCAL/vegetation-geometry.json
    python scripts/evaluate_vegetation_regions.py trees TERRAIN PANELS LOCAL/vegetation-trees.json
    python scripts/evaluate_vegetation_regions.py satlas TERRAIN PANELS LOCAL/vegetation-satlas.json
    python scripts/summarize_vegetation_regions.py LOCAL TERRAIN
    python scripts/acquire_calibrated_flood_pairs.py FLOODS
    python scripts/evaluate_prithvi_floods.py FLOODS WEIGHTS LOCAL/prithvi-floods.json
    python scripts/summarize_flood_transfer.py LOCAL/prithvi-floods.json FLOODS LOCAL/prithvi-regional-metrics.json
