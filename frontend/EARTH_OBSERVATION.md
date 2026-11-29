# Earth Observation

The three routes share the protected workspace layout and contextual navigation. Discovery uses the credited Landsat 7 Yukon Delta educational image. Satellite Gallery contains one analysis-ready example from the project demo, the compressed RGB DynamicEarthNet pair dated April 1, 2018 and April 1, 2019. The frontend copies the original model inputs byte for byte and does not attach a mask. The demo files do not establish an exact product ID, site name, or sensor for this pair. See [asset credits](ASSET_ATTRIBUTION.md).

## Local preview

In a PowerShell terminal at the repository root with the project Python environment and dependencies installed:

```powershell
python -m pip install -r AI/runtime-requirements.txt
$env:NVIP_ENABLE_SATELLITE_CHANGE = '1'
$env:PORT = '8000'
python -m AI.app
```

If the scientific service is already running with satellite enabled, reuse it. In another terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Choose either development preview at /login. Open Earth Observation from the Hub, then Satellite Gallery or Change Detection Lab. The direct example route is /earth/change-detection?pair=dynamic-earthnet-april-2018-2019.

## Existing service contract

- GET `/api/health` returns `satellite_models` (ordered IDs and display names) and `satellite_default_model` alongside availability and upload policy. Set `NVIP_ENABLE_SATELLITE_CHANGE=1` to load the recommended CPU model. The service verifies each selected ONNX release and retains the most recently used session.
- The model field appears in both the example and upload forms. An explicit choice adds `&model=<id>` to the comparison URL. Omitting it selects the recommended model. Unknown, empty and repeated IDs return HTTP 400. Switching models clears the previous result and preserves both inputs and the quality mask.
- POST /api/v1/images/predict-change?previews=1 takes multipart before and after files, in chronological order, and optional valid_mask. Dates remain in frontend metadata because the service has no date fields. The frontend sends original bytes and leaves boundary generation to the browser. The service caps the whole request at 16 MiB, including framing, and each decoded side at 4,096 px. The frontend accepts browser-decodable still JPEG, PNG and WebP and reserves 8 KiB of the budget for framing. Other backend-supported raster formats are outside the frontend preview contract.
- The server applies orientation metadata, converts inputs to RGB, excludes nonopaque and exact-black gaps, and resizes the earlier raster to the later raster size with Lanczos when needed. Each release specifies its own square input size. All use a 256 × 256 output grid. Users verify footprint, orientation and alignment before interpreting an upload.
- valid_mask is an opaque grayscale black-and-white PNG on either original grid. White 255 includes jointly usable coverage. Black 0 excludes cells from both dates. Resampling uses nearest neighbor if required. Masking excludes display and statistical cells without guaranteeing that masked surroundings have no effect on nearby predictions.
- The result identifies the exact model and runtime artifact, its measured benchmark, source dimensions, valid cells, per-direction counts, net change, mask, overlay, and input geometry. The `previews=1` option includes prepared JPEGs. Each benchmark includes per-direction IoU, water-change precision, recall, and the fraction of dry land mistakenly flagged. Absolute cover and georeferenced area require additional ground evidence.
- The API returns 400 for invalid pairs or jointly empty coverage, 408 for upload timeout, 413 for size, 415 for content type, 429 when the single comparison slot is busy, and 503 when disabled. The frontend has a 90-second request deadline, cancellation and stale-response guards. Canceling a browser request does not necessarily cancel an in-flight inference on the server.

## Interpretation and outputs

The evaluation panel reports the selected CPU release's measurements on 120 DynamicEarthNet pairs across ten test locations. These are repeated annual observations. The project's earlier experiments used the same test locations. Scores for a particular upload require independent labels. See the [model comparison and regional check](../docs/research/hassan-gebril/water-change-benchmark.md).

One cell can be in multiple directional classes. Percentages use jointly valid analysis cells, and net change is gain percentage minus loss percentage in points. Excluded cells are the full grid minus comparable cells. No calculation converts cells to geographic area. The returned overlay uses green vegetation gain, orange vegetation loss, blue water gain, purple water loss, and gray excluded cells. Overlaps are striped and cells with no predicted transition are transparent. The returned grid PNG encodes bits 1, 2, 4, 8 respectively, 0 for no predicted transition, and 255 for excluded. Display uses the later prepared JPEG preview with adjustable opacity. Separate original rasters and prepared previews remain selectable.

The JSON export includes source and runtime hashes, submitted metadata, units, estimates and limitations, with no image bytes. CSV is a numerical summary with denominators. Model overlay and raw bitmask PNGs download separately. The immutable reference files load only in Earth routes. No additional charting dependency is required.
