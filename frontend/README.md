# NVIP frontend

NVIP (NASA Visual Intelligence Platform) is an independent academic data engineering and AI project. This React and Vite application provides the shared interface and preliminary route shells.

## Run locally

From the repository root in PowerShell:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open the Local URL printed by Vite. The default is http://localhost:5173. The page shells render independently of the backend. Run the remaining commands from `frontend/`.

```powershell
npm.cmd run lint
npm.cmd run build
npm.cmd run preview
```

The production build is written to `dist/`. When hosting it, configure history fallback to `index.html` for frontend routes. Route API traffic before applying the fallback.

## Routes

| Access | Route | Page |
| --- | --- | --- |
| Public | `/` | Landing page |
| Public | `/login` | Sign-in shell |
| Public | `/register` | Registration shell |
| Public | `/methodology` | Behind the Science |
| Protected | `/hub` | Exploration Hub |
| Protected | `/exoplanets` | Exoplanet Explorer |
| Protected | `/exoplanets/catalog` | Exoplanet Catalog |
| Protected | `/exoplanets/catalog/:id` | Candidate Observatory |
| Protected | `/exoplanets/light-curves` | Light Curve Lab |
| Protected | `/exoplanets/ai-lab` | AI Analysis Lab |
| Protected | `/earth` | Earth Observation |
| Protected | `/earth/gallery` | Satellite Gallery |
| Protected | `/earth/change-detection` | Change Detection Lab |
| Protected | `/research` | Research Center |
| Protected | `/research/assistant` | Ask NVIP |
| Protected | `/research/literature` | Scientific Literature |
| Protected | `/analytics` | Analytics & Insights |
| Protected | `/account` | Account and Settings |
| Public | Unmatched route | Not Found |

## Code organization

- `src/App.jsx` registers routes and the three layout families. `src/destinations.js` provides destination labels, accents, and tool paths.
- `src/pages/` groups shells by layout and account flow. Destinations share generic shells until their implementations diverge.
- `src/components/` contains branding, navigation, and shared primitives. Reuse `PageShell` for workspace title and breadcrumb, `Button` with `to` for links, and `FormField` with a unique `id` for label and message association. Use `LoadingState`, `EmptyState`, and `ErrorState` for data states.
- `src/styles/tokens.css` defines color, typography, layout, and interaction tokens. Apply `data-destination` to a page or component to inherit its accent. Fontsource packages bundle Inter, Space Grotesk, and IBM Plex Mono locally with system fallbacks. Fonts require no browser requests to an external CDN.
- `public/favicon.svg` supplies the original aperture artwork for both the favicon and the `Logo` component. `Logo` accepts `iconOnly`, `fullName`, and `size`.

The public landing page keeps its composition in src/pages/public/landing.css. Source credits and usage terms for its local WebP imagery are listed in [Asset attribution](ASSET_ATTRIBUTION.md).

## API and account integration

Copy `.env.example` to `.env.local` for local overrides. `API_PROXY_TARGET` defaults to `http://127.0.0.1:8000` and changes the Vite development proxy target. The proxy forwards `/api` with its path intact. `VITE_API_BASE_URL` defaults to `/api` and is public configuration embedded by Vite. Production hosting must route `/api` or supply the intended API base when building.

### Genuine account testing on a local build

The browser account routes use the managed-identity Azure SQL connection. A workstation backend without `NVIP_SQL_SERVER` returns HTTP 503 for sign-in. Both health and a signed-out session lookup can return HTTP 200 without connecting to that database. The legacy bearer-token connection string does not configure the browser account routes.

Use the team-approved Azure App Service HTTPS URL or the HTTPS URL of its designated test slot. The Vite preview proxy inherits the development proxy and keeps the browser's API requests and session on the local origin. Set these variables in PowerShell from the frontend directory.

```powershell
$env:VITE_API_BASE_URL = '/api'
$env:API_PROXY_TARGET = 'https://ai-in-space.azurewebsites.net'
npm.cmd run build
npm.cmd run preview -- --host localhost --port 4175 --strictPort
```

Open `http://localhost:4175/login` in Chromium and sign in using your existing team test account. Use the same hostname throughout the test. Visit a protected page, reload it to verify the session, and sign out when finished. The backend's `__Host-nvip-session` cookie stays Secure, HttpOnly, host-only, and SameSite=Lax. Keep this preview bound to loopback. Enter credentials only in the sign-in form.

If the hosted upstream itself returns HTTP 503 for sign-in, the deployment team should verify the web app's SQL server setting, system-assigned identity, ODBC Driver 18, SQL connectivity, and grants on the web-account procedures. The private account route forwards its authenticated SQL calls through that identity.

Use `apiFetch('/catalog', { signal })` for a future relative endpoint. It sends cookies by default, accepts Fetch options, parses JSON, returns null for empty-response statuses and HEAD requests, and throws `ApiError` for HTTP, network, or invalid JSON failures. Abort errors propagate to the caller. A separate-origin API must configure credentialed CORS and cookie settings when integrated.

At `/login` or `/register`, the Vite development server offers an Explorer or Researcher preview. The Azure demo workflow also enables this option with `VITE_ENABLE_PUBLIC_DEMO=1` at build time. Preview roles are held in memory and reset on refresh or when you select Exit preview. Preview controls presentation only. Builds without the public demo option require a verified session for workspace routes.

Future work includes backend session resolution, sign-in and registration, persistent accounts, backend-enforced permissions, and verified scientific API contracts. Preview roles only control the development interface.

## Exoplanet workspace

The catalog uses GET /api/catalog with the optional q, mission, and priority parameters. A request returns up to 40 rows. Submitted filters are stored in the catalog URL.

Candidate links use /exoplanets/catalog/:id?mission=Kepler or mission=TESS. The Observatory searches the same API and requires an exact identifier and mission match. Links without a mission search both supported missions and can remain ambiguous or unresolved. A bounded search cannot prove a record is absent.

Links from a resolved candidate to Light Curve Lab or AI Analysis Lab include id and mission query parameters for future integration. The laboratory shells do not currently use these parameters to fetch observations or predictions. Complete pagination, stable direct candidate lookup, and verified candidate-to-photometry relationships require backend adapters.

See [Light Curve Lab](LIGHT_CURVE_LAB.md) for CSV limits, scientific methods, tests, and the proposed observation adapter.

See [AI Analysis Lab](AI_ANALYSIS_LAB.md) for the live inference contracts, image provenance, and canonical renderer boundary.

See [Earth Observation](EARTH_OBSERVATION.md) for satellite feature enablement, imagery provenance, upload constraints and model result definitions.

## Research Discovery

Research Discovery at /research shows the October 25, 2026 audited knowledge snapshot. The counts come from [coverage.json](../data/AI_Data/coverage.json), [the stored integrity report](../data/AI_Data/verification/dataset-validation.json), and [Shahd's source investigation](../docs/research/shahd-usama/knowledge-and-simulator-sources.md). They describe prepared references, passages, authored cases, and dataset checks. The frontend does not bundle the corpus or call a research API.

Ask NVIP at `/research/assistant` supports local question drafting while the question-answering service is unavailable. See [Ask NVIP](ASK_NVIP.md) for preview steps and proposed integration requirements.

Scientific Literature at `/research/literature` supports preparing a shared search draft in the NVIP Reference Library and Scientific Paper Search modes. See [Scientific Literature](SCIENTIFIC_LITERATURE.md) for preview steps and proposed retrieval requirements.
