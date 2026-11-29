# NVIP AI Analysis Lab

In development, choose either preview role at /login and open Exoplanet Explorer → AI Analysis Lab. Candidate Observatory links carry a validated id and mission. The Lab uses the bounded catalog query and requires an exact match. Missing values stay blank. Catalog edits are labeled and can be restored. Each prediction is tied to the submitted input snapshot, and changing inputs clears it. Both roles use the same models and endpoints.

## Verified service contracts

The Vite proxy forwards these routes to the configured scientific service.

| Route | Contract |
| --- | --- |
| GET /api/health | Service status, release version and loaded model names. |
| GET /api/metrics | Release manifest, model methods, held-out metrics, per-mission results, and example provenance. Loaded on demand. |
| GET /api/catalog | Identifier substring query with exact mission filter. The client then checks exact identity. The endpoint is capped at 40 rows. |
| POST /api/classify/tabular | JSON mission, period_days, duration_hr, depth_ppm. Returns classification, decision_score, model and score_type. |
| POST /api/classify/image | JSON image containing raw Base64 of the original PNG, without a data URL prefix. Returns the same classifier fields. |
| POST /api/priority | JSON mission, planet_radius, insolation, depth_ppm, magnitude. Optional numeric values can be null. Returns method, score, priority, evidence_coverage, components and interpretation. |

The live nvip-exoplanet-demo-v1 manifest matched the checked-in manifest. Both classifiers returned rbf_svm. The tabular server derives log10(period in days), log10(duration in hours), log10(depth in ppm), log10(duration in days divided by period), then the TESS indicator. The UI sends original quantities and does not duplicate feature extraction. The frontend additionally requires duration shorter than the orbital period and rejects depth above one million ppm for both applicable modes. The current backend does not enforce the duration-to-period relation in tabular inference or the depth ceiling in the priority rubric. The priority-rubric-v1 response uses a score and components on 0–100 and fractional evidence coverage on 0–1. Zero and negative finite magnitude are valid. The returned category is authoritative, including where the score rounds to a threshold.

Model methods are reported as returned. POST responses do not carry per-request release IDs. Release labels and held-out metrics are obtained from the live manifest, with a health/manifest version mismatch suppressed. Estimates describe the released test sets. Margins remain uncalibrated decision values and catalog dispositions remain separate. No prospective accuracy or validated follow-up benefit has been established.

## Visual reference provenance

The frontend copies the three small demo PNGs byte for byte from AI/static/examples. They are kept with the route and retain their original representation. The release manifest identifies the references. The existing AI README documents examples A and B as the first held-out Kepler examples per label, and C as an illustrative correctly classified negative. The selector includes B despite its observed disagreement.

| Example | Signal | Reference | File SHA-256 |
| --- | --- | --- | --- |
| Planet A | Kepler:K00752.01 | planet | 3b1f68574a4f6726f97e1caa099fc3adbb885c4089f63d1186b8d1bbc16f1a81 |
| False positive B | Kepler:K01173.01 | not_planet | 2636a970e6d8e6f8d738980c9224d08fae1a5f1d5d48d393581396f5aae77a92 |
| False positive C | Kepler:K01171.01 | not_planet | 7221303aa0d82f44f05f7f86fc024e3425ac0b054f5097563bdc344a3ddee99c |

Uploads must decode as static, opaque 8-bit grayscale PNGs, 96 × 64, at most 1,000,000 bytes. The server JSON limit is 1,500,000 bytes. Previews stay local. A user upload requires canonical-renderer confirmation, and an explicit Analyze action sends the original bytes to the configured service. JSON result export keeps a timestamp, inputs, units, provenance, outputs and limitations, with image metadata in place of the image bytes.

## Proposed renderer integration

The canonical renderer in AI/transit.py uses verified finite time and flux, quality zero, explicit segment identity, per-segment positive-median normalization, and period and compatible epoch in days. It centers phase using the ephemeris, scales the horizontal coordinate by transit duration, restricts it to ±3 durations, bins medians, checks data and transit-bin coverage, and scales trace position from percentile bounds. Gaps over three bins are left unconnected. The generated 96 × 64 image is grayscale with a sparse black trace on white. The classifier uses inverted occupancy after resizing to 48 × 32 and enforces sparse dark-trace limits. Pixel position matters. Ordinary Plotly PNGs and synthetic curves are outside this contract.

There is no frontend-compatible renderer service. A proposed operation would accept a verified observation ID, candidate and mission linkage, time-scale/offset-compatible period and epoch, duration, and model release. It would return the existing renderer's unmodified grayscale PNG with renderer/model versions and observation and ephemeris provenance, or a structured coverage/validation error. It would expose no internal paths. See [Light Curve Lab](LIGHT_CURVE_LAB.md) for the proposed observation adapter.
