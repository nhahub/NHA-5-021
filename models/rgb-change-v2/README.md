# Satellite change models

The Change Detection Lab compares two RGB observations of the same footprint. The model field lists the three finalists in validation order. Every option produces vegetation gain, vegetation loss, water gain, and water loss on the same 256 × 256 grid. The [benchmark report](../../docs/research/hassan-gebril/water-change-benchmark.md) documents the accuracy and water false alarms of each release.

## Website and API

1. Open **Earth Observation → Change Detection Lab**. Choose the example or upload aligned earlier and later views. The optional quality mask uses a white pixel for usable coverage and a black pixel for an excluded area.
2. Select a model and choose **Analyze comparison**. Switching models keeps the inputs and mask. The result and JSON export identify the exact release and artifact hash.
3. Read **Model evaluation and scientific limitations** alongside the overlay. Precision measures the share of water-change flags that matched the labeled direction. Recall measures the fraction of labeled water changes the model found. The dry-ground false-alarm rate uses only cells labeled dry on both dates. A small net value can conceal gains and losses in different locations.

`GET /api/health` returns `satellite_models` and `satellite_default_model`. Submit the ordered files as multipart `before` and `after` fields and optional `valid_mask` to `POST /api/v1/images/predict-change?previews=1&model=<id>`. Omitting the model uses the recommended release. The server returns HTTP 400 for an unknown, empty or repeated ID. The [API and frontend guide](../../frontend/EARTH_OBSERVATION.md) covers file formats, size matching, exclusions, response fields and exports.

The [catalog](catalog.json) ships with one ONNX graph per option. Each release's `manifest.json` records its decision threshold, training source, input size, reference-model checksum, local CPU timing and results measured with the shipped graph. Its `onnx-manifest.json` pins the runtime artifact and export parity results. Serving runs locally or on Azure with the [existing runtime requirements](../../AI/runtime-requirements.txt). Enable it with `NVIP_ENABLE_SATELLITE_CHANGE=1` and launch `python -m AI.app`. The server retains one active model session between comparisons.

## Sources and attribution

The benchmark uses DynamicEarthNet imagery and labels by Toker et al., in the compressed RGB distribution by Vincent et al. NVIP trained paired land-cover decoders, selected water decision thresholds on validation locations, and exported the resulting directional masks. [Dataset paper](https://openaccess.thecvf.com/content/CVPR2022/html/Toker_DynamicEarthNet_Daily_Multi-Spectral_Satellite_Dataset_for_Semantic_Change_Segmentation_CVPR_2022_paper.html) · [SitsSCD distribution](https://github.com/ElliotVincent/SitsSCD) · [Dataset license](https://creativecommons.org/licenses/by-sa/4.0/)

The experiment and model manifests identify each upstream initialization. TorchGeo's Sentinel-2 MoCo weights derive from SSL4EO-S12 by Wang et al. The ImageNet ResNet18, EfficientNet-B0 and MobileNetV3 weights are from Ross Wightman and the timm project. IGN released the FLAIR-INC land-cover checkpoint. Ultralytics released the YOLO26n semantic checkpoint. [TorchGeo, CC BY 4.0](https://huggingface.co/torchgeo/resnet18_sentinel2_rgb_moco) · [timm, Apache 2.0](https://huggingface.co/timm/resnet18.a1_in1k) · [IGN, Etalab 2.0](https://huggingface.co/IGNF/FLAIR-INC_rgb_15cl_resnet34-deeplabv3) · [Ultralytics, AGPL 3.0](https://huggingface.co/Ultralytics/YOLO26)

The public [training script](../../scripts/train_yolo_pair_change.py) and [selection and export script](../../scripts/benchmark_water_change.py) implement the paired models and water decisions. The previous [prototype release](../paired-land-cover-v1/README.md) remains available for reproducing the comparison.
