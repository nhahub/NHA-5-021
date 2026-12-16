# Frontend handoff · 6 December 2026

## What is live

The public host is https://ai-in-space.azurewebsites.net. Check the running commit through health and discover the available model by its task label.

| Operation | Request | What the UI should read |
|---|---|---|
| Service status | GET `/api/health` | `deployment_commit`, `models`, `satellite_change`, `satellite_models` (objects containing `id` and `label`), `satellite_default_model`, `urban_vegetation` when supplied |
| Catalog | GET `/api/catalog?mission=Kepler&limit=1&offset=0` | `results`, `source`, `limit`, `offset`, `next_offset`. A production database read has `source: "azure-sql"`. Optional filters include `q`, `mission` and `priority`. |
| Compare | POST `/api/v1/images/predict-change?previews=1` | Send multipart file parts `before` and `after`, plus optional `valid_mask`. A binary grayscale PNG uses 255 for comparable cells. The complete multipart body is limited to 16 MiB. The optional `model` query accepts a backend identifier. |
| Tabular light curve | POST `/api/classify/tabular` | JSON input sample and measured reply below. `decision_score` is an uncalibrated margin. |
| Plotted light curve | POST `/api/classify/image` | JSON object with `image` containing a base64-encoded standardized PNG plot. |
| Research assistant | POST `/api/research/ask` | JSON such as `{"question":"What is a planetary transit?"}`. Read the answer status and citations. The live probe returned an answered result with one citation. |

### Request and response examples

```sh
curl -F "before=@earlier.jpg" -F "after=@later.jpg" \
  "https://ai-in-space.azurewebsites.net/api/v1/images/predict-change?previews=1"
```

The deployed service returned these fields for the repository's two gallery images (excerpt).

```json
{"grid_size":256,"valid_pixels":65536,"source_dimensions":[1024,1024]}
```

Keep the full response for display and export. Read `changes.vegetation_gain` and `changes.vegetation_loss` (pixels and percent), `net.vegetation`, `description`, `input_geometry`, `mask_png`, `overlay_png`, `previews.before` and `previews.after`. The structural difference overlay includes differences caused by lighting. The model and runtime hashes identify the actual inference artifacts. In the gallery client, arbitrary additional fields are ignored, but the requested and returned model IDs must match. The registered-response validator accepts zero comparable pixels only for its recognized identifiers. The owner approved a compatibility ID in responses.

```json
{"mission":"Kepler","period_days":12,"duration_hr":4,"depth_ppm":500}
```

Observed tabular response:

```json
{"classification":"planet-like transit","decision_score":1.2077,"model":"rbf_svm","score_type":"uncalibrated decision margin"}
```

### Messages and recovery

| State or reason | Suggested message |
|---|---|
| Answered (`inconclusive_reason` absent or null on supported releases) | Show the vegetation overlay, comparable area and the two observations. |
| `global_color_transform`, `smooth_exposure`, `spatial_lighting` | Lighting or color can explain the difference. Vegetation change is inconclusive. |
| `grid_translation`, `local_warp_and_lighting` | A shift or local distortion can explain the difference. |
| `insufficient_alignment_evidence`, `unreliable_alignment`, `translation_below_confidence` | The observations could not be aligned confidently. |
| Water assessment is inconclusive | These RGB observations cannot establish water gain or loss. A count of zero does not establish stable water. |
| 400 or 415 | Check file decoding, mask and the pair’s comparable coverage. |
| 408 or 413 | Retry with a smaller pair. |
| 429 | A comparison is already running. Keep the selected pair available for retry. |
| 500 or 503 | Report the unavailable operation. Keep the previous result tied to its original images. |

Errors use an object such as `{"error":"The catalog database is unavailable."}`. In the integration backend, transient catalog login failures receive bounded retries. An unavailable database still returns 503. Connection diagnostics expose only the error class and SQL state to server logs.

### Priorities for the next frontend pass

1. Give inconclusive results a distinct heading. Show the backend reason and keep water inconclusive wherever the backend says so. Avoid presenting zero comparable cells as zero change.
2. Place alignment details behind a disclosure. Shift is the later observation’s displacement on the 256-cell grid in x and y. Residual measures mismatch in grid pixels. An unavailable estimate is null.
3. In “About these models”, report the number of image pairs, conditional coverage and all-pairs scores. The 24 Rennes tiles come from one previously examined region. They do not establish worldwide accuracy.
4. Keep the input pair intact across loading, timeout and retry. Announce completion and errors to assistive technology. Test toggle, download and slider with the keyboard. Check the mobile viewport for overflow.

### Verification and smoke checklist

Zeina’s latest frontend passed all 112 unit tests, ESLint, and the production build. The backend ran 264 tests with 13 skipped. All three browser tests for role dialogs, account controls and companion defaults passed using account fixtures.

- Verify the homepage and primary navigation at desktop and mobile widths.
- Confirm health shows the intended commit and model, then request Kepler and TESS records and check `source`.
- Sign in, open the Earth gallery and run the built-in pair. Exercise an inconclusive pair, mask, upload error and download. Compare a legacy request against the same deployed weights.
- Submit one exoplanet example and a cited research question. Verify water interpretation and focus after inference.

### Integration measurements

The selected model found 26.72% of annotated changes on the 20 city pairs. It answered 3 of the 24 Rennes tiles and scored 18.21% directional F1 over all 24. Measured on the local CPU, the first result took 1.08 s, warm median 266 ms and p95 293 ms. Peak process memory was 255.1 MiB. Azure cold-start and network time require a live release measurement. [Evaluation and limits](AI/evaluations/2026-12-06/release-selection.md)

The integration response includes `status` (answered or inconclusive) and `inconclusive_reason` (a reason code or null). With a test identity and real local inference the frozen gallery offered one model and rendered the result at widths of 1366 and 390 pixels. Both runs returned water inconclusive and had zero page errors or horizontal overflow. The signed-out public browser reached sign-in. The production prediction API was tested separately.

### Frontend and account integration

Zeina’s commit `977c91e` supplies the website frontend, including landing, role permissions, account settings and companion audio. The satellite browser tests follow the released one-model inventory. The analytics snapshot records the merged backend documentation checksum. The companion requests WAV audio from `POST /api/research/speak` and supports browser speech fallback.

The account screen uses PATCH `/api/web/auth/profile` and POST `/api/web/auth/password`. Requests use the existing account session. Password changes require the current password. The SQL update needs a separate DBA rollout. See the [administrator handoff](docs/setup/account-management.md).

The header toggles music independently of interaction tones. Music starts enabled and waits for a user gesture. Master sound and Reduce motion are browser-local settings. Brave desktop and mobile checks confirmed playback and the site motion override. [Audio behavior](frontend/AUDIO_SYSTEM.md) · [Accessibility](frontend/ACCESSIBILITY.md)
