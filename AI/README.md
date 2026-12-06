# NVIP AI services

The website runs two transit classifiers, one vegetation-change model, research question answering, companion speech and a student learning service. Priority and lunar resources use explicit rules. Run from the repository root with Python 3.12.

```sh
python -m pip install -r AI/runtime-requirements.txt
python -m AI.app
```

Open http://localhost:8000. The same application serves the frontend and API. The Azure workflow packages the built frontend, AI runtime, model weights and imagery inference modules. Large training inputs and the full light-curve archive require separate acquisition. Artifacts in [models/](models) contain the serialized numerical parameters, research-priority policy, searchable catalog and measured evaluation results.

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

The tabular training input is the original Bronze catalog, with invalid or missing depth/period/duration excluded. The visual input uses the 206 available historical raw curves, joins catalog signals by mission/star, rejects insufficient phase coverage, normalizes flux per quarter or sector, folds by the supplied period/epoch and bins the local transit. The model sees only the resulting line plot. TESS has two positive and zero negative samples in the visual test; its visual accuracy has no reliable estimate. The shared sample is much smaller than the 940 planned successful recent downloads. A separate [partial Gold build](evaluations/2026-12-06/partial-gold-validation.json) accepted 732 signals from 645 stars. The [learning-curve study](evaluations/2026-12-06/transit-learning-curve.md) reports exploratory comparisons. The released classifiers still use the cohorts above. Arbitrary telescope or satellite photos are outside the image contract.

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

## Vegetation change detection

The website serves one vegetation-change model through `POST /api/v1/images/predict-change`. Upload two RGB observations of the same footprint and an optional binary quality mask. The backend returns the vegetation overlay, usable coverage, shift, residual and any reason for withholding an estimate. Water remains inconclusive.

Install `AI/runtime-requirements.txt`, set `NVIP_ENABLE_SATELLITE_CHANGE=1` and run `python -m AI.app`. The model loads on the first request. Health advertises one gallery option. The [evaluation](evaluations/2026-12-06/release-selection.md) records the selection and its geographic limits. The [frontend handoff](../frontend.md) gives examples, compatibility behavior and measurements. Account editing uses the [database administrator migration](../docs/setup/account-management.md).

On 20 city pairs the model found 26.72% of annotated vegetation changes. It answered 3 of 24 Rennes tiles. Directional F1 was 18.21% across all tiles and 40.57% on answered tiles alone. Withheld changes count as misses. The model produced zero false flags in 80 shifted-unchanged controls and 3,717 false cells on shadow controls. These are model selection results. The visible difference layer also includes lighting and texture changes.

## Research and student services

| Operation | Implementation and limits |
| --- | --- |
| POST `/api/research/ask` or `/api/research/conversations` | Lexical search and MiniLM embeddings retrieve evidence. A fitted ranker and cross-encoder reorder passages. FLAN-T5-small drafts an answer. Evidence checks can select an excerpt or decline. |
| GET `/api/research/knowledge` and `/api/research/papers` | Search curated sources and Crossref publication metadata. Paper search requires a Researcher session. |
| POST `/api/research/speak` | Local speech synthesis returns a WAV. The browser supports a voice fallback. |
| GET `/api/student/overview` and POST `/api/student/chat` | Search 12 cited learning cards, 57 glossary terms and eight guides. |
| POST `/api/student/simulate` | Calculate supplies from crew, duration, resource profiles and 15 reference parameters. Overlapping profiles stay separate. Unknown engineering quantities remain unresolved. |

The research index contains 567 eligible passages in 1,640 windows. In a 12-question tutor check, retrieval placed a reference in the first three windows for 9 questions. The final answer cited a reference for 6. In a separate 50-question evaluation, 17 of 37 answerable questions were fully correct, 9 partial, 6 wrong and 5 declined. All 13 unsupported questions were declined. Citation presence alone does not establish factual correctness. [Method and generation evaluation](models/research-rag-v1/README.md) · [Retrieval evidence](models/research-rag-v1/evaluation.json) · [Student implementation](studentchatbot)

The image classifier, priority calculation, signal metadata, research paper search and private workspaces enforce Researcher access. The gallery and standard catalog are available to both website roles. [Permission checks](permissions.py) · [Engineering reference](../docs/nvip-engineering-reference.md)
