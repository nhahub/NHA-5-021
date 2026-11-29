# Comparing two satellite images with YOLO

The local comparison page accepts an earlier and a later RGB image on the same grid. It shows both dates, an adjustable overlay, and estimated gains and losses for vegetation and water. For benchmark pairs it also shows the dataset's reference mask. The model is suitable for exploring predictions. Its spatial accuracy and net cover estimates are too weak for reporting measured environmental changes.

## Training and evaluation

The 25 November 2026 run fine-tuned the Ultralytics YOLO26n semantic segmentation architecture on the compressed DynamicEarthNet collection. Each input contains the RGB channels from both dates. The same network processes both temporal orders and predicts cover for the first date in each order. Comparing the two maps preserves direction and permits a pixel to have both vegetation loss and water gain. Agriculture and forest/other vegetation form the vegetation class. Water is separate. Wetlands and the other land-cover types belong to the remaining class.

The publisher split assigns 660 annual pairs from 55 locations to training, 120 from 10 locations to validation, and 120 from 10 further locations to testing. Training used 16 epochs, batch 8, seed 42, 1,328 optimizer steps and 256 × 256 scene inputs. The loss combines cover cross-entropy with a directional change Dice term. Epoch 16 had the highest validation mean change IoU. A subsequent validation-only comparison of input sizes 256, 512 and 768 produced mean IoU of 6.81%, 8.15% and 8.40%. The comparison page uses the selected 768-pixel input. Spatial scores use the same 256-pixel reference grid for all three choices. Both the original checkpoint and the selected configuration were evaluated on the reserved test locations. Future model experiments should treat these test results as known.

| Predicted change | Held-out IoU | Precision | Recall |
|---|---:|---:|---:|
| Vegetation gain | 8.7% | 11.7% | 25.6% |
| Vegetation loss | 23.0% | 29.1% | 52.2% |
| Water gain | 8.7% | 13.2% | 20.1% |
| Water loss | 8.9% | 9.7% | 53.3% |

Mean IoU across these four classes was **12.32%**. The 7,864,320 evaluated grid pixels come from 120 pairs sharing 10 test locations. The source release lacks per-pixel atmospheric quality flags. No accepted Nile Delta labels or cross-country validation were available for this experiment.

The display-grid audit compared net gain, loss or stability per pair. The reporting threshold for stability was ±0.25 percentage points of jointly valid area. Vegetation direction matched in 55/120 pairs, with mean absolute net error of 13.88 percentage points. Water direction matched in 66/120, with mean absolute net error of 5.27 points. Always reporting stable water would also match 66/120. Across one pair from each test location, comparing an image with itself produced zero change pixels. Swapping dates reversed the predicted classes for all 5,898,240 control pixels.

The example uses the first validation pair by ID with more than 2,500 source pixels in each of the four change types. It was chosen using reference coverage before scoring the prediction. For location 4666_2369_13, April 2018 to April 2019, the predicted net changes were −2.90 points vegetation and −1.03 points water. On the same comparison grid the supplied labels give +0.39 and approximately 0.00 points. The reference toggle lets the viewer inspect these errors.

## Run locally

Use Python 3.12 and the packages in `requirements/requirements-imagery-yolo.txt`. The measured configuration used PyTorch 2.7.1+cu118 and torchvision 0.22.1+cu118 on a GTX 1660 SUPER. The prepared dataset paths and source hashes are in the imagery Gold catalog. Source archives, generated examples, and model weights live in the local checkout. All commands below run from the repository root.

To use the trained checkpoint, start the page on loopback and open the address printed by the server.

```text
python scripts/serve_yolo_comparison.py --checkpoint output/yolo-paired-v1/selected.pt --example output/yolo-paired-v1/review/comparison.html
```

To generate a self-contained comparison from two files, supply registered RGB PNGs or JPEGs. The output directory must be new. Percentages use jointly valid pixels on the model grid, with exact black source padding excluded from either date. The files should cover the same footprint with matching pixels. The tool expects the caller to register new inputs before comparison.

```text
python scripts/compare_yolo_pair.py --checkpoint output/yolo-paired-v1/selected.pt --before earlier.png --after later.png --out output/my-comparison
```

To reproduce training, obtain the official initialization linked below and put it in `output/yolo26n-sem-source.pt`. The trainer verifies its SHA-256. Use a new run directory.

```text
python scripts/train_yolo_pair_change.py --weights output/yolo26n-sem-source.pt --out output/yolo-reproduction --epochs 16 --batch 8 --size 256 --allow-unverified-quality
python scripts/select_yolo_pair_grid.py --run output/yolo-reproduction
python scripts/audit_yolo_descriptions.py --checkpoint output/yolo-reproduction/selected.pt --out output/yolo-reproduction/description-audit.json
python scripts/compare_yolo_pair.py --checkpoint output/yolo-reproduction/selected.pt --pair den-4666_2369_13-04-2018-2019 --out output/yolo-reproduction/review
```

The selected checkpoint contains PyTorch state tensors plus the paired model configuration and input size. Use the supplied comparison loader for inference. Predicted mask PNG values use bits 1, 2, 4 and 8 for vegetation gain, vegetation loss, water gain and water loss, respectively. Value 255 denotes excluded pixels and 0 means no predicted change. Net changes are signed percentage points of the valid comparison grid.

The recorded metrics include checkpoint hashes, configuration and per-class counts. [Experiment results](results/yolo-paired-dynamic-earthnet-v1.json). [Ultralytics semantic segmentation](https://docs.ultralytics.com/tasks/semantic/). [Official initialization](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-sem.pt). [DynamicEarthNet](https://mediatum.ub.tum.de/1650201). [SitsSCD compressed release](https://github.com/ElliotVincent/SitsSCD).
