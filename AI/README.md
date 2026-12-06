# NVIP Exoplanet Lab

The demo provides two supervised transit-signal classifiers and a separately versioned prioritization rubric. Run from the repository root with Python 3.12.

```sh
python -m pip install -r AI/runtime-requirements.txt
python -m AI.app
```

Open http://localhost:8000. The same application serves the frontend and API. The Azure workflow packages the built frontend, AI runtime, model weights and imagery inference modules. Training datasets stay in the repository. Artifacts in [models/](models) contain the serialized numerical parameters, research-priority policy, searchable catalog and measured evaluation results.

The [research assistant model and frontend integration guide](models/research-rag-v1/README.md) covers Shahd's NASA and W3C corpus, the fitted retrieval model, local setup, evaluation and the question endpoint.

See the [backend integration guide](BACKEND_INTEGRATION.md) for requests, responses and current model limits.

## Scientific target

The binary labels come from Zeina's Bronze catalog. Positive means Kepler CONFIRMED or TESS CP/KP. Negative means Kepler FALSE POSITIVE or TESS FP/FA. Candidate labels (CANDIDATE, PC, APC) are withheld from supervised training. The negative class includes stellar eclipses, variability and instrumental artifacts. The models estimate planet-like transit signatures, not the physical identity of an arbitrary astronomical object. [Kepler disposition definitions](https://exoplanetarchive.ipac.caltech.edu/docs/API_kepcandidate_columns.html) and [TESS TOI columns](https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html).

The split uses mission plus star ID, seed 42, 60% train, 20% validation and 20% held-out test. Both model families compete on validation average precision. No identity or disposition feature is provided to the classifiers. A single fixed partition is used by both models.

| Model | Input | Train | Validation | Held-out | Accuracy | Balanced accuracy | Average precision |
|---|---|---:|---:|---:|---:|---:|---:|
| Tabular RBF SVM | Mission, period, duration, depth, and duration/period | 6,071 | 2,039 | 2,018 | 79.8% | 81.6% | 78.1% |
| Visual RBF SVM | 48 × 32 spatial occupancy of a 96 × 64 phase-folded curve image | 160 | 53 | 40 | 77.5% | 78.1% | 88.2% |

Logistic regression was also evaluated. Detailed validation and held-out results, per-mission metrics and artifact checksums are in [manifest.json](models/manifest.json). Exported scores reproduce the native scikit-learn decision margins on every test input. Scores are uncalibrated margins, not planet probabilities.

The tabular training input is the original Bronze catalog, with invalid or missing depth/period/duration excluded. The visual input uses the 206 available historical raw curves, joins catalog signals by mission/star, rejects insufficient phase coverage, normalizes flux per quarter or sector, folds by the supplied period/epoch and bins the local transit. The model sees only the resulting line plot. TESS has two positive and zero negative samples in the visual test; its visual accuracy has no reliable estimate. The shared sample is much smaller than the 940 planned successful recent downloads. The latter's individual files are still required. Arbitrary telescope or satellite photos are outside the image contract.

The fixed example plots A and B are the first held-out Kepler examples per label.
The model misclassifies B. C is a deliberately selected correct negative to
illustrate the other model output. All test metrics use the full held-out set.

## Research-priority model

The rubric scores small radius (30%), moderate irradiation (35%), transit depth (20%), and host brightness (15%). It uses the original Kepler and TESS catalog measured fields, avoids substituting values for missing observations, and requires radius, irradiation and at least 85% evidence coverage to assign high/low. Score ≥60 is high priority. These are explicit provisional weights and a threshold for the prototype; no ground-truth research-priority or habitability labels exist for supervised validation. The sensitivity at thresholds 50/60/70 is 338/111/18 high-priority entries. The threshold should be reviewed by the project team.

The catalog includes 11,457 confirmed or unresolved candidate entries, 111 high, 10,840 low and 506 insufficient evidence. A case-normalized unique exact-name match adds cleaned confirmed-planet context for 2,697 Kepler entries. Contextual distance and mass are from Fares' cleaned table and may be imputed. They are not score inputs. Hassan's Earth-imagery change dataset and the space-weather/near-Earth-object datasets do not contain exoplanet transit or habitability observations. Their use as features would create spurious associations. Shahd's datasets are excluded.

Priority evaluates plausible follow-up value, not measured habitability. Radius and irradiation are screening proxies, and depth and magnitude are observability proxies. Atmospheric composition, stellar activity at the host, surface conditions and accessibility are missing. Magnitudes belong to different mission passbands. This heuristic does not establish that humans could inhabit a world.

## Reproduce and integrate

Install the training stack used on Windows (Python 3.14, numpy 2.5.4, pandas 3.1.0, scikit-learn 1.9.1, Pillow 13.0.0, PyArrow). From the root run `python scripts/train_exoplanet_demo.py`. The exoplanet tools use NumPy and Pillow. Enabling satellite change additionally requires ONNX Runtime.

| Endpoint | Input | Output |
|---|---|---|
| GET /api/health | — | model availability |
| GET /api/metrics | — | held-out metrics |
| POST /api/classify/tabular | mission, period_days, duration_hr, depth_ppm | class and decision margin |
| POST /api/classify/image | image as base64 PNG (96 × 64 dark-on-white plot) | class and decision margin |
| POST /api/priority | mission, planet_radius (Earth radii), insolation (Earth flux), depth_ppm, magnitude | score, priority, evidence coverage, components |
| GET /api/catalog | optional q, mission, priority | up to 40 matched entries |
| POST /api/auth/register | full_name, email, password | Explorer account |
| POST /api/auth/login | email, password | user, bearer session token, expiry |
| POST /api/auth/logout | bearer session token | revokes the current session |
| GET /api/auth/me | bearer session token | authenticated user |
| GET /api/user/preferences | bearer session token | saved preferences or defaults |
| PATCH /api/user/preferences | bearer session token; one or more preference fields | updated preferences |

Request and response examples, validation rules, authentication, and error
statuses for auth and preferences are in
[the API contracts](../docs/api-contracts-auth.md). The auth endpoint tests use
mocked database calls and can be run from the repository root with
`python -m unittest discover -s tests -p "test_auth_api.py" -v`.
An opt-in SQL integration test exercises registration, duplicate accounts,
login, session revocation and expiry, and preference queries against the
configured local database. Set `NVIP_SQL_CONNECTION_STRING` privately, then
set `NVIP_RUN_SQL_INTEGRATION=1` and run
`python -m unittest discover -s tests -p "test_auth_sql_integration.py" -v`.
It creates one unique temporary account and removes that account and its
sessions/preferences after the test.

The [deployment workflow](../.github/workflows/deploy-exoplanet-demo.yml) runs when a change to the packaged app, satellite model, or deployment workflow reaches `main`. It can also be run manually from `main`. It uses the documented Azure connection, an existing App Service and the `AZURE_EXOPLANET_APP` GitHub Actions variable. The workflow verifies the deployed Git commit through `/api/health` and tests both model families on the live site.

## Satellite change demo

For the production sign-in and workspace configuration, see the [Azure SQL communication setup](../docs/setup/research-communication.md). The bearer-token API and the website share the same registered accounts on Azure.

The same site serves `/satellite-change` and `POST /api/v1/images/predict-change`.
The page accepts aligned raster imagery by drag and drop or the file chooser,
including JPEG, PNG, TIFF, WebP, GIF, BMP, AVIF and HEIC. The earlier image is
resized onto the later image's pixel grid if their sizes differ. The user is
responsible for matching the map footprint and alignment. The page displays
optional date labels, an adjustable change overlay, and estimated net vegetation
and water changes. An optional binary grayscale PNG excludes clouds, shadows and other
invalid pixels. The April 2018–2019 DynamicEarthNet validation example has no
cloud mask. The [model release](../models/rgb-change-v2/README.md) documents
the multipart request, benchmark, limitations and attribution.

The Azure packaging workflow includes the three v2 choices and the optional registered vegetation v3 model. Both web interfaces
read their IDs, display names, and recommended default from `/api/health`.
The optional `model` query parameter selects the checkpoint for a comparison.
Azure enables the route with `NVIP_ENABLE_SATELLITE_CHANGE=1`, uses one CPU
inference at a time and keeps uploads in memory for the request. To run the same
site from the repo root locally, install `AI/runtime-requirements.txt` and set
`NVIP_ENABLE_SATELLITE_CHANGE=1` before `python -m AI.app`. The app reports model
availability at `/api/health` under `satellite_change`.


### Registered vegetation comparison

Select **Registered vegetation · RGB v3** in the Earth gallery or send the same multipart request with `?model=change-registered-v3`. The default remains `change-sentinel-v2`. The registered option reports `alignment.shift_px` as the later observation's displacement from the earlier observation (x right, y down, on a 256-pixel analysis canvas). `alignment.residual_px` is the 65th percentile disagreement among tile or feature displacement estimates. A missing estimate is JSON null. `inconclusive_reason` is null on evaluated pairs. On abstention the overlay marks excluded cells, `valid_pixels` is zero, and the gallery withholds the estimate. Treat zero count fields on an abstention as unavailable. RGB water remains inconclusive.

Run locally with the existing AI requirements and satellite environment setting above. The small trained ONNX is in [models/rgb-change-v3](../models/rgb-change-v3/manifest.json) and uses the existing Sentinel v2 weights as a second input to the decision. The [evaluation and reproduction instructions](evaluations/2026-12-05/README.md#registered-rgb-vegetation-release) describe the eligible result and its limits.

The optional **Registered vegetation · RGB v3.1** choice uses the same upload fields with `?model=change-registered-v3-1`. Read `mode_used` for `registered_predicted`, `predicted_unregistered` or `abstained`. The displacement and residual are in `alignment` and the withholding reason is in `inconclusive_reason`. Small, confidently verified translations can return a measured estimate. See the [evaluation and geographic limitations](evaluations/2026-12-05/followup-report.md).
