# NVIP engineering reference

[Project README](../README.md) · [Data engineering evidence](nvip-data-engineering.md)

## Local, preview and hosted operation

The [README quick start](../README.md#run-on-windows) runs the local Python service and Vite separately. Match deployment CI with Python 3.12 and Node.js 24. The service defaults to port 8000. With a local build in `frontend/dist`, the backend can serve the app and its same-origin APIs together. The opt-in satellite route uses the checked-in ONNX files. The research assistant requires a first-time download of pinned model assets before CPU inference. Training dependencies and bulk imagery are separate from the runtime. [Runtime requirements](../AI/runtime-requirements.txt) · [RAG asset installer](../AI/rag/assets.py) · [Vegetation release](../AI/evaluations/2026-12-06/release-selection.md)

| Configuration | Purpose |
| --- | --- |
| `PORT` | Python service port. Defaults to 8000. |
| `VITE_API_BASE_URL` | Browser API base. Defaults to relative `/api`. |
| `API_PROXY_TARGET` | Vite proxy upstream. Defaults to the workstation Python service. |
| `NVIP_ENABLE_SATELLITE_CHANGE` | Set to `1` to initialize satellite inference. |
| `NVIP_SQL_SERVER` | Azure SQL logical server DNS name. Browser accounts, relational views and SQL-backed catalog serving require database access. |
| `NVIP_SQL_CONNECTION_STRING` | Private configuration for the legacy integration path. Follow the account API reference. |

Local catalog queries can use the packaged file without Azure SQL. The website requires a real session for protected workspaces. To test the production frontend with genuine accounts from a workstation, use the team's approved upstream and bind the preview to loopback.

```powershell
Set-Location frontend
$env:VITE_API_BASE_URL = '/api'
$env:API_PROXY_TARGET = 'https://ai-in-space.azurewebsites.net'
npm.cmd run build
npm.cmd run preview -- --host localhost --port 4175 --strictPort
```

Use the same hostname throughout account verification. Enter credentials directly in the browser, visit a protected workspace, reload, test access using the appropriate role or membership, and sign out. Anonymous session checks can pass without a SQL lookup. The browser session cookie is Secure, HttpOnly, host-only and SameSite=Lax. [Account setup and grants](setup/research-communication.md) · [Legacy auth contract](api-contracts-auth.md)

## API map

| Area | Routes | Contract |
| --- | --- | --- |
| Service status and model evidence | `GET /api/health`, `GET /api/metrics` | Availability, deployed revision and evaluation manifest |
| Candidate serving | `GET /api/catalog` | Search, mission, priority, optional limit and offset |
| SQL scientific views | `GET /api/science/candidates`, `/candidates/{mission}/{id}`, `/signals`, `/summary` under `/api/science` | Read-only relational data with validated query parameters |
| Exoplanet intelligence | `POST /api/classify/tabular`, `/api/classify/image`, `/api/priority` | Named mission measurements or a base64 plot. See the [input and output contracts](../AI/README.md). |
| Earth change | `POST /api/v1/images/predict-change` | Multipart `before`, `after` and optional `valid_mask`, with optional model ID |
| Research | `POST /api/research/ask`, `/api/research/conversations`; `GET /api/research/knowledge`, `/api/research/papers` | Cited answers or evidence limits, curated passage results and Crossref metadata |
| Web accounts | `GET /api/web/auth/me`; `POST /api/web/auth/register`, `/login`, `/logout` under `/api/web/auth` | Cookie session. JSON writes use `X-NVIP-Request: 1`. |
| Private collaboration | `/api/workspaces`, `/api/workspaces/invites`, `/api/workspaces/join`, `/api/workspaces/{id}/messages` | Authenticated listing, creation, invitations, joins and messages. Read/write permissions depend on the action. |

```powershell
Invoke-RestMethod 'http://localhost:8000/api/health'
Invoke-RestMethod 'http://localhost:8000/api/catalog?mission=TESS&limit=5'
Invoke-RestMethod 'http://localhost:8000/api/classify/tabular' -Method Post -ContentType 'application/json' -Body '{"mission":"Kepler","period_days":10,"duration_hr":3,"depth_ppm":500}'
Invoke-RestMethod 'http://localhost:8000/api/research/ask' -Method Post -ContentType 'application/json' -Body '{"question":"Why does a star dim during a planetary transit?"}'
```

## Testing and reproducibility

From the repository root, install scoped dependencies for the selected checks. Start with the read-only documentation and source checks before running workflows that prepare or write artifacts.

```powershell
python scripts/validate_docs.py
python scripts/validate_project_data.py
python scripts/validate_shahd_ai_data.py --data data/AI_Data
python -m unittest discover -s tests -v
node --test tests/test_imagery_client.cjs
```

From `frontend/`, use `npm.cmd test`, `npm.cmd run lint`, `npm.cmd run build`, `npm.cmd exec playwright install chromium`, `npm.cmd run test:e2e` and `npm.cmd run test:a11y`. Real hosted and authenticated checks are conditional and described in the test docs. [Browser tests and fixtures](../frontend/TESTING.md) · [Release checklist](../frontend/RELEASE_VERIFICATION.md) · [Accessibility baseline](../frontend/ACCESSIBILITY_BASELINE.md)

The [docs CI workflow](../.github/workflows/docs-ci.yml) checks repository documentation, collected data and selected implementation tests. The [deployment workflow](../.github/workflows/deploy-exoplanet-demo.yml) packages the frontend, scientific backend and relevant model assets, deploys to App Service, compares the health revision with the build commit and exercises selected API paths. Provisioning and grants for Azure SQL are covered by [Azure connection setup](setup/azure-connection.md) and [research and accounts setup](setup/research-communication.md). Run reproducibility checks against the declared corpus, checksums, splits and artifact versions. [Catalog and transit reproduction](../AI/README.md) · [RAG reproduction](../AI/models/research-rag-v1/README.md) · [Imagery data](../data/Imagery_Data/README.md)

The Python static handler serves `/audio/narration/` as well as `/audio/music/`. The deployment workflow compares all three packaged narration clips to their source assets, then checks that the deployed URLs return `audio/mpeg` and the same bytes. The final hosted browser pass should exercise playback and captions. [Narration control](../frontend/src/pages/public/VoicesEncounter.jsx) · [Python static routes](../AI/app.py) · [Deployment workflow](../.github/workflows/deploy-exoplanet-demo.yml)

Profile and password editing require the [account migration](setup/account-management.md). The database administrator applies and verifies it separately from the website deployment.
