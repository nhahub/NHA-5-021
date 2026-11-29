# Paired RGB change detection experiment

The website needs to show where vegetation and water increased or decreased between two aligned images. This experiment tests three candidates on the same task. The [release](../../../models/paired-land-cover-v1/README.md) includes the model and website integration guide. The [benchmark record](results/paired-model-benchmark.json) includes training curves, source and checkpoint hashes, validation scores at all three input sizes, per-class test counts and results by location.

## Results from 25 November 2026

**The Sentinel-2 ResNet18 earned the highest validation change IoU and the highest test change IoU.** The release uses the epoch 11 checkpoint with 512 × 512 RGB inputs. Its mean change IoU was **13.81%** on 120 held-out pairs from ten locations. This supports an exploratory overlay with human review. The measured errors are too large for reporting land-cover change as a scientific measurement.

| Candidate | Best epoch | Input side | Validation change IoU | Test change IoU | Test change F1 | Test exact pixel accuracy |
|---|---:|---:|---:|---:|---:|---:|
| Sentinel-2 ResNet18 | 11 | 512 | **9.25%** | **13.81%** | **23.85%** | 74.28% |
| ImageNet ResNet18 | 7 | 512 | 7.73% | 12.96% | 22.68% | **75.81%** |
| YOLO26n-sem | 16 | 768 | 8.40% | 12.32% | 21.43% | 71.61% |
| Always predict unchanged | — | — | — | 0.00% | 0.00% | 85.82% |

The test set contains 7,864,320 usable grid cells, 85.82% of which have no target change. Always predicting unchanged therefore scores highest on ordinary pixel accuracy and misses every change. Change IoU measures overlap between predicted and labeled change regions, which is the behavior the website needs.

The selected model gained 1.49 percentage points of test change IoU over YOLO. The paired location bootstrap gives a 95% interval from −0.64 to +3.47 points for that difference. Against the ImageNet model the gain was 0.85 points, with an interval from −3.87 to +7.41. Both ranges include zero. The strongest IoU result on these ten locations does not establish a consistent advantage in new regions.

| Selected model on test data | IoU | Precision | Recall |
|---|---:|---:|---:|
| Vegetation gain | 9.93% | 14.90% | 22.96% |
| Vegetation loss | 22.52% | 30.07% | 47.32% |
| Water gain | 14.89% | 20.70% | 34.66% |
| Water loss | 7.90% | 9.52% | 31.73% |

The website describes net gain, loss or stability across each image pair. On the shared 256 × 256 output grid, vegetation direction matched the labels on **60/120** pairs and water direction on **76/120**. Always predicting stable would match 21/120 and 67/120 respectively. Mean absolute errors in net area share were 10.33 percentage points for vegetation and 2.70 for water. The benchmark lacks cloud and shadow flags. Accuracy on the Nile Delta or a new Chinese region requires independently labeled pairs from the intended sensor, geography and seasons.

The CPU release is 11,709,735 bytes. Four native-versus-export comparisons matched pixel for pixel. Warm model inference took a median of 178 ms over ten forwards on a Ryzen 5 3600X using four CPU threads. Image decoding, upload time and response rendering are additional costs.

## One pair compared with its labels

![April 2018 and April 2019 RGB views alongside the selected model's prediction and the dataset change labels](results/paired-model-example.png)

This uses the same validation pair as the earlier YOLO study, chosen for reference coverage across all four change types. On the 256-square grid, the model estimated vegetation gain of 0.82 percentage points and water loss of 1.30 points. The labels give vegetation gain of 0.47 points and approximately stable water (+0.03 points). The purple patches on the lake illustrate the water-loss false alarms.

The preview resizes the RGB images and adds estimated and reference overlays. Imagery and labels are from Toker et al., compressed by Vincent et al. The derived preview is shared under CC BY-SA 4.0. [DynamicEarthNet](https://mediatum.ub.tum.de/1650201) · [SitsSCD](https://github.com/ElliotVincent/SitsSCD) · [Image license](https://creativecommons.org/licenses/by-sa/4.0/)

An integration check uploaded both original 1024 × 1024 JPEGs through the documented multipart endpoint. It returned HTTP 200, the 256 × 256 mask, a source-sized RGBA overlay, and the estimate sentences above. Decoding the PNG reproduced all four response counts. Resubmitting the same pair with a quality mask excluding the entire scene returned HTTP 400.

## Candidates

| Candidate | What was trained |
|---|---|
| YOLO26n-sem | The existing Cityscapes-initialized YOLO semantic model, with six input channels for the two dates. The shared model runs in both temporal orders. [Original experiment](yolo-paired-change.md) |
| Sentinel-2 ResNet18 | TorchGeo's RGB Sentinel-2 MoCo weights from SSL4EO-S12. The stem and first three residual stages initialize a shared date encoder. A new multiscale decoder combines each date's features with their signed difference. [Pinned Hugging Face weights](https://huggingface.co/torchgeo/resnet18_sentinel2_rgb_moco/tree/d39326d30542fa9f6e034f457316e1d16cacd4cb) |
| ImageNet ResNet18 | The same paired architecture with timm's ResNet18 A1 initialization from ImageNet-1k. This controls for the encoder architecture when comparing pretraining sources. [Pinned Hugging Face weights](https://huggingface.co/timm/resnet18.a1_in1k/tree/491b427b45c94c7fb0e78b5474cc919aff584bbf) |

The search also surfaced IGN's FLAIR RGB DeepLab model trained on French aerial orthophotos. Its reported land-cover segmentation scores use a different imagery source and 15-class task. It was screened only. All scores in the results below come from predictions on this project's own benchmark. [FLAIR model card](https://huggingface.co/IGNF/FLAIR-INC_rgb_15cl_resnet34-deeplabv3)

## Evaluation protocol

- The compressed DynamicEarthNet benchmark contains 900 same-month annual pairs. Whole locations stay together across the publisher's split. Training uses 55 locations / 660 pairs, validation uses 10 / 120, and testing uses another 10 / 120. Each scene supplies aligned RGB dates and reference land cover. Agriculture and forest/other vegetation count as vegetation. Water is its own class. All other labels, including wetlands, map to other. [Dataset preparation](dynamic-earthnet-preparation-2026-11-19.md)
- All three candidates used 16 epochs, batch 8, seed 42, 256-square training inputs and AdamW with cosine decay. Training emphasizes changed pixels, weights the three cover classes by inverse square-root frequency, and includes a directional Dice loss. YOLO also uses its auxiliary segmentation head. Both ResNets use the same decoder, input normalization and training recipe. This is one training run per initialization.
- Each candidate retains the epoch with highest validation mean intersection-over-union (IoU) across vegetation gain, vegetation loss, water gain and water loss. Each then competes with 256, 512 and 768 input sizes. Resample the two sets of cover scores to the common 256-square grid before taking the winning class for each date. Select the candidate and size with highest validation mean IoU. Smaller input breaks a tie, followed by the recorded candidate order.
- Evaluate all three on the same 120 test pairs after freezing the choice. The previous YOLO study had already inspected these test regions. This is a reused project benchmark. A new regional dataset is needed for independent confirmation. The winner is scored using the serialized CPU artifact that ships to the website.
- Exact pixel accuracy requires the complete four-bit prediction to equal the reference. Mean change IoU and macro F1 weight each change type equally and exclude the unchanged class from the average. A reference transition from vegetation to water contributes to both vegetation loss and water gain. Net direction uses a ±0.25 percentage point band for approximately stable.
- Uncertainty ranges resample the ten test locations as whole groups, 2,000 times with seed 42. Identical resampled locations are used across competitors. These descriptive intervals reflect variation in the available regions. They omit variation across training seeds and sensors.

## Reproduce

Use the prepared DynamicEarthNet archive and Gold catalog described in the dataset preparation report. Install the [training dependencies](../../../requirements/requirements-imagery-yolo.txt) with the appropriate PyTorch build for your hardware. Obtain the official YOLO source checkpoint using the [YOLO training instructions](yolo-paired-change.md). Run from the repository root, with fresh training and comparison output folders.

```sh
python scripts/fetch_pair_backbones.py output/hf-pair-sources
python scripts/train_yolo_pair_change.py --weights output/yolo26n-sem-source.pt --out output/yolo-paired-v1 --epochs 16 --batch 8 --validation-only --allow-unverified-quality
python scripts/train_yolo_pair_change.py --weights output/hf-pair-sources/sentinel.pth --backbone sentinel --out output/pair-benchmark-v2/sentinel --epochs 16 --batch 8 --validation-only --allow-unverified-quality
python scripts/train_yolo_pair_change.py --weights output/hf-pair-sources/imagenet.pth --backbone imagenet --out output/pair-benchmark-v2/imagenet --epochs 16 --batch 8 --validation-only --allow-unverified-quality
python scripts/benchmark_pair_models.py --yolo output/yolo-paired-v1/best.pt --sentinel output/pair-benchmark-v2/sentinel/best.pt --imagenet output/pair-benchmark-v2/imagenet/best.pt --out output/pair-benchmark-v2/final
```

The benchmark writes its frozen selection before opening the test split, exports the selected CPU module, and checks four native-versus-export comparisons. It writes `manifest.json`, `model.pt` and `benchmark.json` into the comparison output folder. The release uses that model and manifest verbatim. For a new experiment, retain a new release ID and keep its results with its own weights. Exact numeric reproducibility across PyTorch builds and GPUs can vary.
