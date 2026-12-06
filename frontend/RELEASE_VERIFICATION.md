# NVIP backend integration and release verification

## Local startup

From the repository root, create an isolated environment with Python 3.12, the version used for the Azure package.

```powershell
$runtime = Join-Path ([IO.Path]::GetTempPath()) 'nvip-task10-runtime'
py -3.12 -m venv $runtime
$python = Join-Path $runtime 'Scripts/python.exe'
& $python -m pip install -r AI/runtime-requirements.txt
$env:OPENBLAS_NUM_THREADS = '1'
$env:NVIP_ENABLE_SATELLITE_CHANGE = '1'
& $python -m AI.app
```

To restrict workstation testing to loopback, replace the launch command with the same server and model loader bound to `127.0.0.1`.

```powershell
& $python -c "from AI.app import DemoServer, load_satellite_model; DemoServer(('127.0.0.1', 8000), load_satellite_model()).serve_forever()"
```

From a second shell, check `Invoke-RestMethod http://127.0.0.1:8000/api/health`. Verify `satellite_change` is true and the default is `change-sentinel-v2`. From `frontend/` run the following.

```powershell
npm.cmd ci
npx.cmd playwright install chromium
npm.cmd run test:e2e:live
```

Use `npm.cmd run dev` for interactive development. Vite proxies `/api` to localhost port 8000. The live suite manages its own Vite instance and accepts `NVIP_LIVE_BACKEND` for another `http://127.0.0.1:<port>` origin. Use `npm.cmd run test:e2e:live -- --grep satellite` for the satellite checks. Run one satellite comparison at a time.

## Test layers

| Layer | Scope |
| --- | --- |
| Frontend unit, mocked browser and axe | See the [testing guide](TESTING.md). The regular Playwright suite supplies deterministic API fixtures. Axe reports findings and manual review items for the scanned states. |
| Local Python | Run `python -B -m unittest discover -s tests -p test_exoplanet_demo.py` and repeat with `test_satellite_demo.py` and `test_change_release.py`. Some legacy checks require optional PyTorch. The production satellite path uses ONNX Runtime. |
| Live integration | Loopback HTTP contracts and Chromium through Vite against Python. Two browser cases interrupt the first attempt, then verify recovery against the actual service. Light Curve Lab exercises the browser-only CSV path. |
| Hosted Azure | Pending a verified deployment URL and SHA. The local checkout and the deployed release have separate identities. |

## Existing HTTP contracts

| Route | Input and behavior |
| --- | --- |
| `GET /api/health` | Version, classifier names, deployment commit if stamped, satellite availability, release options, default and upload policy. |
| `GET /api/metrics` | Versioned held-out metrics with separate tabular and visual cohorts. |
| `GET /api/catalog` | Optional `q`, `mission` and `priority` with up to 40 matches. A valid search with no match returns an empty array. Candidate Observatory resolves exact mission plus identifier. |
| `POST /api/classify/tabular` | JSON `mission`, `period_days`, `duration_hr` and `depth_ppm`. Returns an RBF SVM classification and uncalibrated margin. |
| `POST /api/classify/image` | JSON `image` containing a base64 canonical PNG light-curve plot. Returns a separate RBF SVM classification and uncalibrated margin. |
| `POST /api/priority` | JSON `mission` with optional `planet_radius`, `insolation`, `depth_ppm` and `magnitude`. Returns a versioned follow-up score with coverage, components and an insufficient-evidence state. |
| `POST /api/v1/images/predict-change` | Multipart `before`, `after` and optional binary grayscale PNG `valid_mask`. Optional query `model` and `previews=1`. Returns release and artifact hashes, geometry, grid counts, transition percentages, signed net changes, a PNG bit mask and overlay, and optional JPEG previews. |

Error responses include 400 for invalid or missing fields, 415 for unsupported request types and 413 for invalid request sizes. Satellite can return 503 when disabled or when selected weights cannot load, 429 during another comparison and 408 on upload timeout. Classifier margins, catalog dispositions and rubric scores describe different scientific quantities. The rubric ranks follow-up evidence. Satellite outputs estimate transitions in an analysis grid. Raster resizing does not establish geographic registration. Geographic area requires georeferencing. The React lab accepts still JPEG, PNG and WebP. The Python decoder supports additional formats. The synthetic mask fixture excludes the left quarter of the existing 1024 × 1024 DynamicEarthNet sample pair.

### Task 10.1.1 satellite upload hotfix

The reproduction uploads `frontend/public/imagery/dynamic-earthnet-2018.jpg` and `dynamic-earthnet-2019.jpg` as `before` and `after` to `/api/v1/images/predict-change?model=unknown`. The two files total 203,181 bytes. The live test sent 203,489 bytes including multipart framing. Before the fix, six direct attempts returned JSON 400 with `{"error":"Unknown satellite model."}`. Four Vite attempts returned the same response and two returned empty 502s with `write ECONNABORTED`. A paced request confirmed that Python sent the response while 202,381 bytes were still unsent. Closing the Python connection during Vite's upstream write caused the error.

The handler validates upload framing and the existing 16 MiB limit before reading the body. When a known-length upload is rejected early, it discards the body in 64 KiB chunks with a five-second total deadline before replying. Rejection takes place before image parsing and model selection. Oversized or ambiguous framing receives an immediate JSON error. The server half-closes its write side and gives in-flight bytes a discard window of at most one second and 16 MiB. A stalled known-length rejection returns 408. Valid requests use the existing image and inference path.

The live regression now sends the original two JPEGs six times per path and requires JSON 400 each time. Local checks also exercised both paths with missing image parts, malformed multipart, unsupported image data, invalid masks, and a body one byte above 16 MiB. Actual inference passed for the default Sentinel release and the selected ImageNet and YOLO releases. A separate disabled-service smoke check returned JSON 503 through both paths. Hosted Azure verification remains pending a verified hostname and a deployment of the corrected revision.

Local regression results were 10 live Playwright passes, 20 Python passes with two optional PyTorch skips, 85 frontend unit passes, and two targeted Chromium passes. ESLint and Git whitespace checks passed.

## Azure release identity

The [deployment workflow](../.github/workflows/deploy-exoplanet-demo.yml) builds the public demo, installs wheel-only Python dependencies, packages the frontend and all three ONNX releases, and stamps `AI/deployment-commit.txt`. Azure sets `NVIP_ENABLE_SATELLITE_CHANGE=1` and `OPENBLAS_NUM_THREADS=1`. The configured smoke checks compare the deployed `deployment_commit` to the workflow SHA and exercise the SPA deep link, same-origin catalog, tabular inference and the satellite releases. A local checkout can return a null commit. The standard production build disables previews. The public-demo flag enables browser-local Explorer and Researcher previews.

## Task 10.1 local evidence

The verification used Windows with Python 3.13.9 and the pinned inference runtime. The live suite passed all nine checks. Both production variants passed same-origin smoke checks, and the built public demo selected and displayed all three real satellite results in Chromium. The disabled Python service returned 503 and the public demo showed the unavailable state. The pre-existing Edge harness lost its DevTools connection before reaching the model selector on both attempts. Hosted smoke tests remain pending a verified Azure hostname.

The sample tabular and visual classifier margins were +1.3039 and +0.5896. The priority rubric returned 85.17 with full evidence coverage. All three satellite releases returned 256 × 256 masks with finite metrics. The masked ImageNet comparison used 49,152 comparable cells. The unmasked Sentinel and YOLO comparisons each used 65,536. These results verify the integration on the exercised inputs.

## Future integration boundaries

| Owners and task | Frontend handoff |
| --- | --- |
| Shahd and Fares Ahmed and Fares Hesham, 10.2 scientific data | Integrate through `services/api.js`, `catalogApi.js`, Candidate Observatory and Scientific Analytics after the backend contracts are available. Scientific Analytics reads a static snapshot. Dashboard Builder and uploaded photometry run in the browser. The backend mediates access to scientific tables in `dbo`. Preserve Bronze and Silver. Curated Azure SQL views in the proposed `reporting` schema are the proposed Gold serving layer. Deployment of the views and a photometry retrieval API are unverified and unimplemented in this frontend. |
| Shahd and both Fareses, 10.3 accounts | Connect `AuthPage.jsx`, `AuthProvider.jsx`, `RequireAccess.jsx` and account settings to `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/user/preferences` and `PATCH /api/user/preferences`. The agreed tables are `auth.Users`, `auth.UserSessions` and `auth.UserPreferences` for audio, accessibility and display settings. Preview roles remain local presentation state. Verified identity and authorization depend on backend sessions. |
| Hassan and Shahd, 10.4 research | Connect `AskNvip.jsx`, `assistantBoundary.js`, `ScientificLiterature.jsx`, `literatureBoundary.js` and the evidence panel once contracts exist for conversations, knowledge retrieval, paper search, citations and Explorer/Researcher permissions. Preserve the current unavailable states. |
| 08G Power BI | Analytics Discovery is the potential entry point once the report, embed authorization and licensing are verified. Browser analytics and the static scientific snapshot remain independently available. |
