# Vegetation and water change model

This release compares an earlier and a later RGB view of the same footprint. It returns a directional change mask, an overlay aligned with the later image, and estimated vegetation and water gains and losses. Use the output as an exploratory layer for a researcher to review. The [experiment report](../../docs/research/hassan-gebril/paired-model-comparison.md) gives the measured accuracy and limitations. The [manifest](manifest.json) identifies the selected model and artifact checksum.

## Backend integration

The selected model is a Sentinel-2-initialized ResNet18 fine-tuned on 660 DynamicEarthNet date pairs. It scored **13.81% mean change IoU** on 120 test pairs. Net vegetation direction was correct for 60/120 and net water direction for 76/120. Surface these limitations with the estimates. The package contains [the exported weights](model.pt) for 512 × 512 inputs and a 256 × 256 prediction grid.

The [Azure demo](../../AI/README.md) uses the [ONNX export](model.onnx) of the
same weights. Its [export manifest](onnx-manifest.json) records the source and
runtime artifact hashes. [The export script](../../scripts/export_change_onnx.py)
checks the dated example, reversed order, identical dates, and a synthetic pair
against the TorchScript model pixel for pixel. A Windows CPU parity check on
all 120 held-out pairs found eight differing cells across 7,864,320 cells
before QA masking. The published accuracy benchmark uses TorchScript.
To regenerate this export, use Python 3.12 with PyTorch 2.7.1, ONNX 1.19.0,
ONNX Runtime 1.23.2, NumPy and Pillow, then run
`python scripts/export_change_onnx.py --output output/change-onnx-export` from
the repository root. Add `--benchmark-root <checkout>` to compare the full test
split when the local DynamicEarthNet RGB files are available.

From the repository root, use Python 3.12 and install the [inference dependencies](../../requirements/requirements-change-inference.txt). The service loads the TorchScript artifact once on the CPU. It works offline after installation. The local reference server validates both uploads before inference.

```sh
python -m pip install -r requirements/requirements-change-inference.txt
python scripts/serve_change_model.py --port 8766
curl -F "before=@earlier.png" -F "after=@later.png" http://127.0.0.1:8766/api/v1/images/predict-change
```

For the website backend, expose the same multipart route through your existing application. Load one `ChangePredictor` per worker at startup. Put the repository's `src` directory on the Python module search path. Decode the uploads with the restrictions below and call this adapter with PIL images. A reference implementation is in [the HTTP handler](../../scripts/serve_change_model.py) and [the prediction adapter](../../src/nvip_imagery/change_prediction.py).

```python
from nvip_imagery.change_prediction import ChangePredictor

predictor = ChangePredictor()
# Inside the request handler, after decoding and validating uploads:
response = predictor.predict(before=earlier_rgb, after=later_rgb, valid_mask=joint_quality_mask)
```

- Submit an earlier and a later rendered raster on the same map footprint and in date order. The HTTP adapter accepts JPEG, PNG, WebP, TIFF, GIF, BMP, AVIF, HEIC/HEIF, JPEG 2000, ICO, Netpbm, TGA and PCX when their decoders are installed. It converts to RGB, applies image orientation metadata, selects one still from multi-frame input, and excludes non-opaque pixels. Maximum 4096 pixels per side and 16 MiB per multipart request. If sizes differ, the adapter resamples the earlier raster to the later dimensions and reports original sizes in `input_geometry`. It does not align imagery geographically or recover differences in crop, rotation or perspective.
- Accept an optional `valid_mask`, a black-and-white grayscale PNG matching either source image. Supply 255 for jointly usable areas, 0 to exclude cloud, shadow, sensor gaps or other pixels. Any required mask resizing uses nearest-neighbor sampling. The adapter also excludes exact-black gaps and square padding. QA masking excludes output cells from display and statistics. Masked surroundings can still affect nearby predictions.
- Raw scientific rasters require upstream registration, quality handling and a consistent full-color RGB render. A grayscale render can be accepted for exploratory use, with weaker interpretation for color-based vegetation and water estimates. Compare the same season where possible. The benchmark contains compressed RGB and uses no atmospheric QA mask.
- Return JSON with HTTP 200. Input failures return 400, oversized or missing-length requests 413, and unsupported request content types 415. Read the JSON `error` field for these responses. The included loopback service is for integration testing. Route production requests through the site's existing authorization, upload limits and worker management.

## Frontend integration

Send the two original files to the backend. Let the browser set the multipart boundary. Present the dates next to each other and place `overlay_png` over the later image in the same positioned container. Use the same aspect ratio and fit for both layers. Expose an opacity control so a researcher can inspect the source below each prediction.

```js
const form = new FormData();
form.append("before", earlierFile);
form.append("after", laterFile);
if (jointQualityMask) form.append("valid_mask", jointQualityMask);
const res = await fetch("/api/v1/images/predict-change", { method: "POST", body: form });
const result = await res.json();
if (!res.ok) throw new Error(result.error || "Comparison failed");
overlayImage.src = result.overlay_png;
summaryElement.textContent = result.description.join(" ");
```

| Response field | How to use it |
|---|---|
| `model_id`, `model_sha256`, `runtime_artifact_sha256` | Identify the released model and the exact weights used to serve the comparison. |
| `benchmark` | Display measured accuracy on the benchmark's test regions. This is a release-level statistic. An individual upload has no measured accuracy without independent labels. |
| `source_dimensions`, `grid_size`, `valid_pixels` | Source width/height, output grid side, and denominator for area shares. |
| `quality_mask_applied` | Show whether the caller supplied a joint QA mask. |
| `changes` | Four keys, `vegetation_gain`, `vegetation_loss`, `water_gain`, `water_loss`. Each has `pixels` and `percent` of the jointly valid grid. |
| `net`, `description` | Signed `percentage_points` and `direction` for vegetation and water, plus two display-ready estimate sentences. Within ±0.25 points is `stable`. |
| `overlay_png` | RGBA PNG data URL at source dimensions. Unchanged is transparent and excluded coverage is gray. Display at reduced opacity. |
| `mask_png` | Grayscale PNG data URL on the 256 × 256 letterboxed grid. Values are directional bits. 0 is unchanged and 255 is invalid. Check invalid before decoding bits. |

| Change | Bit | Overlay color |
|---|---:|---|
| Vegetation gain | 1 | Green `#3bd46d` |
| Vegetation loss | 2 | Orange `#ef9c42` |
| Water gain | 4 | Blue `#28b8ff` |
| Water loss | 8 | Purple `#cc66ff` |

A pixel changing from vegetation to water has value 6. The reverse transition has value 9. The overlay stripes these pixels. Several percentages can count the same cell. Label the result **Estimated change**. Percentages describe shares of usable image area. Computing hectares requires a georeferenced area calculation upstream.

## Sources and attribution

Yi Wang, Nassim Ait Ali Braham, Zhitong Xiong, Chenying Liu, Conrad M. Albrecht and Xiao Xiang Zhu released the SSL4EO-S12 pretrained weights under CC BY 4.0. TorchGeo adapted the weights for loading with timm. For this release NVIP retained the first three residual stages and stem, added a shared two-date decoder, fine-tuned the weights on DynamicEarthNet, and exported the model to TorchScript. Retain the attribution and upstream license with redistributions. [SSL4EO-S12](https://github.com/zhu-xlab/SSL4EO-S12) · [TorchGeo checkpoint](https://huggingface.co/torchgeo/resnet18_sentinel2_rgb_moco/tree/d39326d30542fa9f6e034f457316e1d16cacd4cb) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Torchvision BSD notice](LICENSE-torchvision.txt)

Training used the DynamicEarthNet imagery and labels by Toker et al., in the compressed RGB distribution prepared by the SitsSCD team. The release's linked benchmark illustration is distributed under the dataset's CC BY-SA 4.0 terms. [DynamicEarthNet](https://mediatum.ub.tum.de/1650201) · [SitsSCD](https://github.com/ElliotVincent/SitsSCD) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
