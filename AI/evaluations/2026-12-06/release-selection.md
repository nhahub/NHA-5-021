# Vegetation release selection · 6 December 2026

**Integration candidate:** Sentinel-2 ResNet18 with image registration and an abstention gate. Water remains inconclusive. The classifier weights were reused without training or downloading observations.

### What changed on the measured cases

The candidate answered all 20 city pairs. Its localization recall was 26.72% against 27.36% for the incumbent, a loss of 0.64 percentage points. On 24 Rennes tiles it answered only three. Ten of the twelve tiles with annotated change were withheld. A withheld pair contributes zero detections to the all-pairs result. The 40.57% answered-only F1 describes those three tiles.

| Configuration | Rennes answered | Rennes directional F1, all / answered | Rennes stable false flags | City localization recall | Shadow-only false cells | Shifted false cells, full / interior |
|---|---:|---:|---:|---:|---:|---:|
| incumbent weights with gate | 3/24 | 18.30% / 40.31% | 2.59% | 27.36% | 3,717 | 580,009 / 500,861 |
| incumbent weights without gate | 24/24 | 19.44% / 19.44% | 35.51% | 27.36% | 56,363 | 580,009 / 500,861 |
| registered incumbent weights with gate | 3/24 | 18.21% / 40.57% | 2.44% | 26.72% | 3,717 | 0 / 0 |
| registered incumbent weights without gate | 24/24 | 19.41% / 19.41% | 35.36% | 26.72% | 56,363 | 0 / 0 |
| alignment-trained with gate | 3/24 | 13.67% / 33.95% | 1.51% | 22.15% | 48,357 | 21,331 / 17,845 |
| alignment-trained without gate | 24/24 | 17.27% / 17.27% | 17.14% | 22.15% | 48,357 | 31,955 / 24,786 |
| alignment-trained + translation with gate | 3/24 | 13.67% / 33.95% | 1.51% | 22.15% | 3,288 | 0 / 0 |
| alignment-trained + translation without gate | 24/24 | 17.27% / 17.27% | 17.14% | 22.15% | 48,357 | 0 / 0 |

The top eligible Rennes F1 was 19.44%. The selected configuration scored 18.21%, within the specified 1.63-point tie range, and had the lowest stable-ground false-flag rate among eligible measured configurations. The alignment-trained weights fell below the city recall floor of 25.73%. The selected configuration still produced 3,717 false shadow flags. Shadow-only cases have no true vegetation change.

**Per-date classifier.** Earlier out-of-fold city localization recall was 52.64%. Archived Rennes all-pairs F1 was 15.86% with the original gate and 15.37% with the revised gate. Answered-only F1 was 35.37% on 3/24 tiles and 26.73% on 5/24 tiles, respectively. The experiment retained scores but we could not locate its final fitted RGB head in the checkout or local experiment caches. There is no measured gate-free score, artifact latency or complete control replay for this candidate. The saved gated scores fall outside the tie range. The available evidence does not establish it as the best configuration, so the training exception was not used. Selection applies to the replayed configurations.

**Transfer and interpretation.** Rennes is one previously examined French region. The model found roughly one in four annotated city changes. On Rennes it frequently declined to answer. Neither result establishes performance in a new region. The localized-edit control measures whether the pipeline gives an answer. It lacks directional ground truth for the pasted patch.

### CPU, memory and model integrity

| Configuration | First result from fresh process | Warm median | Warm p95 | Peak process memory |
|---|---:|---:|---:|---:|
| Incumbent | 1.31 s | 215 ms | 257 ms | 251.7 MiB |
| Selected vegetation model | 1.08 s | 266 ms | 293 ms | 255.1 MiB |

Each row uses the same local CPU and gallery JPEG pair, with one fresh process and 15 warm comparisons including preview encoding. Model loading is lazy. These timings exclude Azure startup and network transfer. The selected median was 1.24 times the incumbent's. The isolated process was below the assumed 1 GiB budget. Concurrent traffic and full-service peak memory on Azure remain unmeasured.

The exported ONNX graph exposes vegetation gain and loss only. It reads the encoder tensors from the existing checksum-pinned blob; Git can reuse that blob. Compared with the original graph's vegetation bits, the export differed in zero of 21,233,664 analysis cells across 324 input pairs. All gate and image panels, including their answered-only scores and false-flag counts, are in [the release measurements](release-replay.json).

### Reproduction

Use Python with the repository's CPU inference dependencies and the existing local image cache. An extracted checkout of the published archive tag supplies the retired weights. The comparison checks input hashes for the Rennes tiles. It performs inference only.

```shell
python scripts/compare_release_vegetation.py CACHE_DIR replay.json --archive-root ARCHIVE_CHECKOUT
python scripts/export_vegetation_weights.py AI/models/vegetation-change/encoder.bin AI/models/vegetation-change
python -m unittest discover -s tests
```

The export reuses the archived encoder bytes. Inspect the model card, graph and encoder digests in [the runtime directory](../../models/vegetation-change/manifest.json). The [frontend handoff](../../../frontend.md) covers API compatibility, browser checks and deployment verification.
