# Frontend testing

Run the following from `frontend/` in PowerShell. Install the pinned development dependencies and the Chromium version that Playwright expects.

```powershell
npm.cmd ci
npx.cmd playwright install chromium
npm.cmd test
npm.cmd run lint
```

## Browser commands

| Command | Use |
| --- | --- |
| `npm.cmd run test:e2e` | Run all Chromium functional, smoke, and accessibility tests. |
| `npm.cmd run test:e2e -- dashboard-filters` | Select a file by name. |
| `npm.cmd run test:e2e -- --grep "06 PNG"` | Select tests by title. |
| `npm.cmd run test:e2e:headed` | Watch Chromium execute the tests. |
| `npm.cmd run test:e2e:ui` | Explore, filter, and rerun tests in Playwright UI. |
| `npm.cmd run test:a11y` | Run the axe accessibility baseline separately. |
| `npm.cmd run test:e2e:live` | Run loopback API contracts and Chromium against the actual Python backend. |
| `npm.cmd run test:e2e:report` | Open the most recent HTML report. |

Playwright starts a dedicated Vite development server at `http://127.0.0.1:4183` and closes it at teardown. The server uses a separate Vite cache and a strict port, so it can run alongside the ordinary development server. Each test gets a fresh browser context. The suite runs with at most two workers and no automatic retries. It uses separate `e2e/*.spec.js` files, so `npm.cmd test` continues to discover the Node tests. Failure screenshots and traces, downloaded fixtures, and evidence attachments go into `test-results/`. The HTML report is in `playwright-report/`. A subsequent run replaces these artifacts. Open one trace with `npx.cmd playwright show-trace <path-to-trace.zip>`.

If port 4183 is occupied, check the owning process before stopping anything. A test interrupted before Playwright can clean up may leave its Vite server running.

The live suite uses Vite port 4186, a separate cache, and its own `test-results-live/` and `playwright-report-live/` directories. See the [Task 10.1 integration guide](RELEASE_VERIFICATION.md) for Python startup and live test commands.

For Ask NVIP, install the pinned research assets described in the [assistant guide](ASK_NVIP.md) before running `npm.cmd run test:e2e:live -- research-assistant.spec.js`. The live test compares the visible answer and evidence against the actual local HTTP response. `npm.cmd run test:e2e -- ask-nvip.spec.js` exercises controlled 503, retry, duplicate submissions, cancellation, and malformed content separately.

## Coverage and service boundaries

- The Dashboard Builder tests use the real browser, the real CSV worker, Plotly rendering, and actual downloads. Synthetic CSV inputs live under `e2e/fixtures/`. The stale-response test uses the real worker and holds one completed message at the browser boundary to deliver it after dataset replacement.
- Browser tests enter via the existing development preview role buttons. A public-demo build explicitly enables previews with `VITE_ENABLE_PUBLIC_DEMO=1`. The standard production build leaves them disabled. The app currently shows sign-in and registration as unavailable, and the suite uses no credentials.
- Unmatched `/api/` requests receive a deterministic 503. The catalog and candidate states use a synthetic catalog response. AI and Earth checks cover visible frontend states. Live scientific services, model inference, and real authentication are outside this suite.
- The privacy check observes requests during import, profiling, filtering, generation, and export. It permits same-origin resource GETs, checks for request bodies, API calls, the synthetic marker, and new outgoing WebSocket frames, and compares local storage, session storage, cookies, IndexedDB database names, and Cache Storage caches. Service workers are blocked in test contexts. This check covers the exercised browser flow.
- Native oscillator starts and mute state are observable. Sound quality and physical audio output require listening. PNG checks decode the image and verify that its bytes change with the rendered cohort. Check legibility, cropping, and layout visually.
- Run `npm.cmd run test:e2e -- scientific-analytics.spec.js` for the Scientific Analytics role, cohort, and responsive checks. The empty and unevaluated states use a modified snapshot response in a separate browser context. The other checks use the checked-in repository snapshot. See [snapshot reproduction and source verification](ANALYTICS_SNAPSHOT.md).
- Run `npm.cmd run test:e2e -- methodology.spec.js` for Behind the Science navigation, architecture, pipeline, catalog, role, and narrow-screen keyboard checks. The page uses repository evidence and the checked-in Scientific Analytics snapshot. See the [workspace evidence contract](BEHIND_THE_SCIENCE.md).

## Accessibility and changes to the suite

Run `npm.cmd run test:e2e -- inclusive-design.spec.js` for preference contracts, keyboard operation, chart encodings and alternatives, and 320 px reflow with enlarged text. The standalone axe suite includes high-contrast public settings at 200% text. See the [accessibility guide](ACCESSIBILITY.md).

Run `npm.cmd run test:e2e -- landing-motion.spec.js` for the public transit model, keyboard scrubbing, playback and reset, native audio silence, and motion preferences. It also checks a once-only entrance and the fallback when `IntersectionObserver` is unavailable. The standalone axe suite audits the manually controlled demo at 320 px with high contrast, reduced motion, and 200% text. Capture visual evidence in `playwright/.cache/task11b2-visual/` and review the landing, account, and Hub at desktop and mobile widths.

Run `npm.cmd run test:e2e -- ambient-motion.spec.js` for Canvas activation, local persistence, keyboard pause, reduced motion and high contrast, offscreen and document visibility, Cassini image loading, and account navigation. Hidden-document coverage dispatches the browser visibility event with a controlled hidden flag. The standalone axe run includes the active landing pause control and the Saturn registration page with 200% text. For visual review, allow the landing, account, and Hub to sit idle in Chromium, then compare motion, paused, and resumed recordings in `playwright/.cache/task11b3-visual/`.

Axe scans the complete rendered page with the installed WCAG 2.0, 2.1, and 2.2 A/AA tags. Each audit attaches `axe-baseline` JSON with route, state, backend mode, rule, impact, help text, affected selectors and markup, and incomplete rules that need manual review. Findings remain visible even when the audit completes successfully. Automated findings guide remediation and manual testing. See the [initial accessibility baseline](ACCESSIBILITY_BASELINE.md).

Add new browser tests under `e2e/`. Use role, label, or visible text locators, await observable UI state, and keep contexts independent. Prefer a small synthetic fixture and independently calculated expectations. Use explicitly named service doubles where real services would make an interface test nondeterministic. Keep lower-level parsing, statistics, and boundary tests in `tests/`. Never place real user data in fixtures, traces, reports, or downloads.

**Every new functional task must add or update relevant automated tests and run the existing regression suite before acceptance.** Incorporate accessibility by default. Add representative axe and keyboard coverage for changed interactions and check responsive layout.

## Production validation

Use `npm.cmd run test:e2e -- sonification.spec.js methodology.spec.js` for real Chromium audio scheduling, chart-marker alignment, playback lifecycle, and contextual methodology history. `npm.cmd test` verifies the deterministic pitch mapping and scheduler bounds with controlled audio nodes. Capture evidence in `playwright/.cache/task11de-visual/`. Native scheduling and signal measurements verify browser behavior. Listening on physical audio hardware is a separate check.

For music playback, run `node --test tests/audio.test.js tests/sonification.test.js` and the Chromium `sonification.spec.js` and `navigation.spec.js` suites. They cover lazy requests, shared-track continuity, crossfades, loop setup, a failed asset and explicit retry, one shared context, visibility cleanup, muting, effects, and scientific playback. Audit the expanded Music credits in the Account settings axe check. The [asset register](ASSET_ATTRIBUTION.md#instrumental-background-music) links the original recordings. Capture browser listening samples and signal measurements under `playwright/.cache/task11d2-audio/`. Compare routes at the same volume, listen through a route change and a loop boundary, and check that sonification is easy to hear over the ducked music. A waveform or peak level check supplements listening.

For Task 11C, `npm.cmd run test:e2e -- workspace-presentation.spec.js` checks submitted catalog filters, exact candidate navigation, and keyboard workflow links. The scientific analytics and Dashboard Builder suites cover dataset, cohort, chart, and export preservation. The local live suite can be filtered to catalog recovery, catalog-prefilled classification, photometry, and one satellite browser comparison. Save desktop, narrow, and accessibility state evidence in `playwright/.cache/task11c-visual/`. Use the loopback service for real catalog and model outputs, and keep synthetic CSVs and unavailable-service doubles in test contexts.

```powershell
npm.cmd run build
$env:VITE_ENABLE_PUBLIC_DEMO = '1'
try { npm.cmd run build -- --outDir playwright/.cache/builds/demo }
finally { Remove-Item Env:VITE_ENABLE_PUBLIC_DEMO }
git diff --check
```

Preview builds on separate local ports to check that protected routes redirect without access and that both demo roles can enter. The standard production build should show no preview buttons.
