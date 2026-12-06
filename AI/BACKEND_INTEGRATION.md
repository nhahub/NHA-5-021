# AI backend integration

Use the same origin as the web application. The [December evaluation](evaluations/2026-12-05/README.md) records which answers and predictions are reliable enough for each use.

## Start locally

Run from the repository root with Python 3.12. Install the runtime, fetch the pinned Explorer model files, then enable satellite inference. The assets command verifies the downloads. The student assistant reads its bundled evidence from `AI/data`.

```powershell
python -m pip install -r AI/runtime-requirements.txt
python -m AI.rag.assets
$env:NVIP_ENABLE_SATELLITE_CHANGE = '1'
python -m AI.app
```

The default address is `http://localhost:8000`. Use `GET /api/health` for the available satellite model IDs. To regenerate the student evidence after editing the Gold sources, run `python scripts/build_student_bundle.py`. Keep the generated files and manifest together. See the [research model card](models/research-rag-v1/README.md) and [satellite model card](../models/rgb-change-v2/README.md) for the underlying artifacts.

## Student learning and simulation

`GET /api/student/overview` returns the cards, glossary, guides, scenarios, supply choices and unresolved inputs. The following examples use the browser console on the application's origin.

```js
async function post(path, data) {
  const response = await fetch(path, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  });
  const value = await response.json();
  if (!response.ok) throw new Error(value.error);
  return value;
}

const lesson = await post('/api/student/chat', {question: 'Why would a star briefly dim when a planet crosses in front of it?'});
console.log(lesson.learning_cards[0].card_id, lesson.citations); // student_transit

const question = 'How much oxygen for three astronauts for seven days with a 25% reserve?';
const initial = await post('/api/student/chat', {question});
const next = await post('/api/student/chat', {question: 'Make that nine days instead.', history: [question]});
console.log(next.simulation.inputs.duration_days); // 9

const simulation = await post('/api/student/simulate', {crewmembers: 3, duration_days: 7, reserve_fraction: 0.25});
const oxygen = simulation.calculations.find(row => row.parameter_id === 'iva_oxygen_consumed');
console.log(oxygen.baseline_amount, oxygen.total_with_reserve, oxygen.unit); // 18.795, 23.4938, kg
```

Display effective inputs, units, the selected profile and exclusions with the quantities. A reserve fraction of 0.25 adds 25%. Use the calculator results for educational scenarios. Unsupported questions can return HTTP 200 with `status: "insufficient_evidence"`.

## Explorer and scientific papers

```js
const research = await post('/api/research/ask', {question: 'What is a transit?'});
console.log(research.status, research.citations[0]?.passage_id, research.citations[0]?.quote);
const followUp = await post('/api/research/conversations', {question: 'How does it work?', history: ['What is a transit?']});
const hits = await (await fetch('/api/research/knowledge?q=transit')).json();
const reference = await (await fetch('/api/research/knowledge?id=' + encodeURIComponent(hits.results[0].passageId))).json();
const search = await (await fetch('/api/research/papers?q=exoplanet&limit=1')).json();
const paper = await (await fetch('/api/research/papers?id=10.1051%2Fepjconf%2F20111101001')).json();
console.log(reference.record.title, search.results[0].url, paper.record.title);
```

Knowledge results are corpus passages. Paper results are Crossref bibliographic records with DOI links. Render exact quotes with their source and attribution. Show the abstention message when evidence is insufficient. A retrieved document can be relevant while the returned passage fails to answer the question.

## Satellite comparison

```sh
curl -f 'http://localhost:8000/api/v1/images/predict-change?model=change-sentinel-v2' \
  -F 'before=@AI/static/examples/satellite-2018.jpg' \
  -F 'after=@AI/static/examples/satellite-2019.jpg'
```

Accept two dates covering the same location. The API fits different input sizes onto the later grid. Registration can correct small shifts. Different map footprints still require alignment by the caller. Uploads support JPEG, PNG, WebP and TIFF among the Pillow-supported formats, with HEIF support supplied by the runtime dependency. The multipart limit is 16 MiB. Optional `valid_mask` is a binary grayscale PNG matching either image, with 255 for usable pixels and 0 for exclusions. Model IDs are `change-sentinel-v2`, `change-imagenet-v2` and `change-yolo-v2`.

Read `input_geometry` for the registration and resizing applied. Default to `structural_overlay_png` and `structural_change.percent` for visible differences. Shadows, exposure and registration influence this measurement. The legacy `overlay_png`, `changes` and `net` fields contain experimental model flags. Display the explicit `water_assessment: "inconclusive"` beside them. These fields cannot confirm water presence or absence.

When `GET /api/health` advertises `urban_vegetation`, callers with aligned urban Sentinel-2 RGB observations can add `&urban_vegetation=1`. The branch serves `urban-vegetation-v3` for this option. On the held-out 20-city TERRA-CD comparison its directional vegetation precision was 70.17% and recall was 54.16%. The optional `urban_vegetation` object contains a separate trained model ID, checksum, overlay, and counts of comparable, gain and loss cells. Divide by its own `valid_pixels` to compute shares. Version 3 returns an additional `assessment` field. An `evaluated` pair has a vegetation estimate. A `global_color_transform`, `grid_translation` or `insufficient_coverage` result has zero evaluated pixels and no vegetation estimate. The optional model excludes neighborhoods touching masked data. Its urban evaluation and directions are documented in the [targeted error tests](evaluations/2026-12-05/README.md#targeted-error-fixes).

## Light-curve classifiers

```js
const tabular = await post('/api/classify/tabular', {mission: 'TESS', period_days: 2, duration_hr: 1.5, depth_ppm: 500});
console.log(tabular.classification, tabular.decision_score); // planet-like transit, 0.1939
// plotFile is a File from the user's file picker.
async function classifyPlot(plotFile) {
  const bytes = new Uint8Array(await plotFile.arrayBuffer());
  const image = btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''));
  return post('/api/classify/image', {image});
}
```

Numeric inputs are positive finite values. Supply `Kepler` or `TESS`, period in days, duration in hours and depth in parts per million. The visual endpoint accepts a base64-encoded 96 × 64 PNG transit curve on a light background. Use `AI.transit.transit_image` to fold flux observations with known period, epoch and duration. Axes, legends, arbitrary screenshots and sky photographs have no established accuracy. The image endpoint can return `classification: "inconclusive"` plus `review_reason` when a positive model margin lacks a resolved central dip. Preserve this third outcome in the interface and exports. A numeric transit duration must be shorter than its period. Decision margins are uncalibrated.

## Handling errors

Read the JSON `error` field. Malformed requests or invalid physical values can return 400, oversized requests 413, and unsupported HTTP content types 415. Missing models, missing student evidence, or a temporarily unavailable paper provider can yield 503. Preserve the submitted inputs so the user can retry.
