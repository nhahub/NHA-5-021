# Satellite change detection and water false alarms

**28 November 2026.** The website offers **Sentinel-2 ResNet18, ImageNet ResNet18, YOLO26n-sem**, in order of validation score. Sentinel-2 ResNet18 is the default. Compared with the previous site model, the default changed the share of dry land incorrectly marked as water change from 3.25% to 1.22%. Directional water recall changed from 33.72% to 18.28%. [Release and API](../../../models/rgb-change-v2/README.md) · [Full experiment record](results/water-change-benchmark.json)

## Same-pair comparison

Every model sees the earlier and later RGB images in the same order. Precision counts correctly localized gain or loss cells among water flags. Recall counts correctly located and directed flags among all labeled water changes. Dry-ground false alarms divide water flags on cells labeled dry on **both** dates by the number of such cells. Mean change IoU averages vegetation gain/loss and water gain/loss equally. A water-to-vegetation cell contributes to both relevant directions.

| Model | Water decision threshold | Validation selection score | Test mean change IoU | Test water precision | Test water recall | Test dry-ground false alarms |
|---|---:|---:|---:|---:|---:|---:|
| Sentinel-2 ResNet18 | 0.70 | 12.31% | 13.08% | 21.03% | 18.28% | 1.22% |
| ImageNet ResNet18 | 0.55 | 11.92% | 14.17% | 21.67% | 27.42% | 1.88% |
| YOLO26n-sem | 0.85 | 11.65% | 9.72% | 10.09% | 5.22% | 0.43% |
| FLAIR DeepLabV3, original segmenter | 0.70 | 8.91% | 5.16% | 3.56% | 7.36% | 4.19% |
| FLAIR ResNet34, paired fine-tune | 0.00 | 6.72% | 12.43% | 12.47% | 26.42% | 3.16% |
| EfficientNet-B0, frozen encoder | 0.00 | 3.59% | 9.65% | 8.14% | 9.77% | 0.40% |
| MobileNetV3, frozen encoder | 0.00 | 3.35% | 10.46% | 9.81% | 14.50% | 0.76% |
| FLAIR ResNet34, frozen encoder | 0.00 | 2.84% | 10.35% | 11.46% | 14.47% | 0.55% |
| Original site model | Ungated | — | 13.81% | 15.29% | 33.72% | 3.25% |

| Finalist | Water gain precision / recall | Water loss precision / recall | Correct net vegetation direction | Correct net water direction |
|---|---:|---:|---:|---:|
| Sentinel-2 ResNet18 | 28.92% / 21.21% | 10.43% / 12.07% | 60/120 | 86/120 |
| ImageNet ResNet18 | 20.44% / 24.29% | 23.83% / 34.05% | 53/120 | 79/120 |
| YOLO26n-sem | 15.27% / 1.66% | 9.22% / 12.77% | 55/120 | 78/120 |

The test set contains 7,864,320 comparable cells. Of those, 6,879,614 are dry on both dates. 12 pairs have zero labeled water anywhere in either original reference map. On those pairs alone, the default flagged 75 of 786,432 cells for water change. The previous release flagged 5,908. Months sharing one location are correlated. The June 2022 DynamicEarthNet release provides monthly per-pixel land-cover labels. This project uses its compressed RGB annual pairs and its publisher location partitions. [Dataset paper](https://openaccess.thecvf.com/content/CVPR2022/html/Toker_DynamicEarthNet_Daily_Multi-Spectral_Satellite_Dataset_for_Semantic_Change_Segmentation_CVPR_2022_paper.html) · [RGB release](https://github.com/ElliotVincent/SitsSCD)

## Candidate selection and water decisions

Training used 660 pairs from 55 locations. Validation used 120 pairs from ten other locations. Each candidate competed at water thresholds 0, 0.55, 0.70, 0.85 and 0.95. Its score is the harmonic mean of four-direction mean IoU and pooled directional water F0.5. F0.5 gives precision more weight than recall. This puts a cost on both false water claims and missed changes. Lower dry-ground false-alarm rate breaks score ties. We froze the ordering and thresholds before scoring the final CPU exports on the 120 test pairs from the remaining ten locations. Earlier project experiments had already evaluated these test locations. The three exported models were scored using ONNX Runtime 1.23.2 with one CPU thread. The five other candidates were scored with PyTorch. The original production ONNX graph was rerun under the same masking and grid rules. [Earlier baseline and split](paired-model-comparison.md) · [Metric implementation](../../../scripts/benchmark_water_change.py)

The two previously fine-tuned ResNets and YOLO use their original validation-selected input sizes and paired checkpoints. New experiments use 512-pixel RGB inference. The FLAIR benchmark includes three distinct configurations. One uses the original DeepLabV3 head independently on each date and maps its source classes to other, vegetation and water. A second fine-tunes FLAIR's ResNet34 and a new shared temporal decoder on the same 16-epoch, batch-eight recipe as the earlier paired models. A third fits a small classifier to its frozen multiscale encoder. The EfficientNet-B0 and MobileNetV3 comparisons use the same frozen-feature recipe. Each frozen head received 337,920 paired training samples and 16 fitting epochs. Those experiments measure the specified adaptations, and different training budgets or data could change their ordering. [FLAIR](https://huggingface.co/IGNF/FLAIR-INC_rgb_15cl_resnet34-deeplabv3) · [EfficientNet-B0](https://huggingface.co/timm/efficientnet_b0.ra_in1k) · [MobileNetV3](https://huggingface.co/timm/mobilenetv3_large_100.ra_in1k)

For a water gain, the later date must win the water class and its score must clear the selected threshold. The earlier date must choose a different class and score at or below one minus that threshold for water. Loss reverses the order. The numbers are model scores with no probability calibration for an uploaded scene. Vegetation uses the original directional class decisions. Identical observations returned an empty change mask and temporal reversal swapped gain and loss on the export checks. Masks and statistics exclude invalid pixels. The dataset has no atmospheric QA raster. Screenshots also lack georeferencing. Matching pixel dimensions cannot verify spatial alignment.

## Transfer to Landsat-SCD

A separate regional check used 36 original RGB pairs from Tumushuke, Xinjiang, China. The three models and thresholds were frozen before this check. We deterministically selected 12 pairs from each of three Landsat-SCD validation tile groups by hashing the pair ID. Source file hashes, the joint padding mask and a 32-pixel border exclusion were checked before measurement. The 1,223,076 evaluated cells include 300,762 with a known dry-to-dry transition. The unchanged class has no per-date cover identity, so it cannot establish dry land. The third column of rates below uses only those documented dry-to-dry transitions. This sample covers one region with recurring observation years. [Landsat-SCD source investigation](imagery-training-data-2026-11-19.md) · [Selected IDs, counts and hashes](results/landsat-water-transfer.json)

| Model | Directional water precision | Directional water recall | Known dry transitions flagged |
|---|---:|---:|---:|
| Original site model | 0.87% | 3.58% | 0.42% |
| Sentinel-2 ResNet18 | 0.00% | 0.00% | 0.11% |
| ImageNet ResNet18 | 0.28% | 0.53% | 0.05% |
| YOLO26n-sem | 0.00% | 0.00% | 0.01% |

These results describe exploratory overlays. A blank overlay can mean missed water changes. No reviewed Nile Delta reference masks were available for acceptance testing, and no benchmark here establishes a new upload's accuracy. [Regional reference status](imagery-spatial-experiment-2026-11-19.md)

## Reproduction

Use Python 3.12, the project's [training requirements](../../../requirements/requirements-imagery-yolo.txt), ONNX 1.19.0 and ONNX Runtime 1.23.2. The experiment used PyTorch 2.7.1 with CUDA 11.8 on a GTX 1660 SUPER. First prepare the [DynamicEarthNet archive](dynamic-earthnet-preparation-2026-11-19.md) and the original three checkpoints with the [previous training instructions](paired-model-comparison.md). Record any change of software or training seed in a new output directory.

```sh
python scripts/fetch_pair_backbones.py output/hf-water-sources --transfer
python scripts/train_rgb_change_heads.py --sources output/hf-water-sources --out output/rgb-water-heads-v2 --allow-unverified-quality
python scripts/train_yolo_pair_change.py --weights output/hf-water-sources/flair.pth --backbone flair --out output/flair-r34-matched --epochs 16 --batch 8 --validation-only --allow-unverified-quality
python scripts/benchmark_water_change.py --sources output/hf-water-sources --heads output/rgb-water-heads-v2 --resnets output/pair-benchmark-v2 --yolo output/yolo-paired-v1/best.pt --flair-pair output/flair-r34-matched/best.pt --out output/water-change-final --allow-unverified-quality
python scripts/check_water_transfer.py --releases output/water-change-final/release --out output/landsat-water-transfer.json
```

The training scripts verify the Gold catalog and upstream checkpoint checksums. The comparison retains the frozen validation selection, per-direction counts, source hashes, three CPU exports and their manifests. The masked site response uses those same CPU artifacts. `--resume` continues an interrupted final comparison using its frozen selection and completed candidate scores.
