# December 15 development verification

The [follow-up experiments](diagnosis.md) cover additional city training pairs, building gain and loss, Arabic excerpt expansion, English generation and the completed Crossref retry.

## Website

The sign-in form preloads the hub module during authentication and keeps the full animation. The account API checks a pooled connection before credential verification, bounds connection retries and returns login_not_started only for failures before database account work. Set NVIP_LOGIN_TIMINGS=1 with INFO logging for aggregate timing collection. Never log the submitted form. Code paths for app startup and credential hashing still need real Azure timings.

A local Chrome run passed 28 browser tests for account errors, safe retry, route transitions, celestial scenes and the bilingual guide. The additional mobile matrix ran 390 by 844 in light and dark modes with system motion reduction enabled. Simulated sign-in through arrival took 4.10–5.74 seconds across eight runs. This includes browser automation and development JavaScript. It does not measure database latency or establish a production percentile. WebKit exercised the transparent fallback. No physical phone was tested. The guide layout check spans widths 320–1920 and includes landscape.

Set NVIP_MATRIX=1 and NVIP_BRAVE_PATH to the installed Brave executable to run the four-browser responsive-release.spec.js suite. Unset those variables for the regular Chromium suite. Optionally supply NVIP_BROWSER_PATH if using locally installed Chromium. Test production performance separately after publication.

## Evidence gates

[Scientific data and models](development-science.md) · [Research feed operation](../../../automation/README.md)

Keep production model weights unchanged. Require independent geographic and stellar cohorts, per-direction controls, and positive paired lower confidence bounds before promotion. For NLP, audit at least 200 independent questions per language with at least 90% supporting passage recall at three, 95% cited claim support, 90% unsupported question abstention, no fabricated references and no withdrawn evidence. The local metadata panel cannot establish these thresholds.

Use the existing candidate prioritization rubric until independent dated nominations are available. The assistant can now compare a stated water quantity in kilograms with the early planetary reference and a stated reserve. Unknown remaining supplies leave overall readiness undetermined. No flight probability is inferred.

## Research retrieval

The [offline replay](paper-ranks.json) checked every archived E5 result against its passage ID and exact quotation hash. BM25 used the 1,640 English windows with k1 of 1.2 and b of 0.75. Reciprocal rank fusion used the first three distinct passages from each list with a rank constant of 60 and E5 first on ties. No translation, generator or new papers were used in this replay.

| Supporting excerpt in first three | English | Arabic |
|---|---:|---:|
| Archived multilingual E5 | 11/14 | 7/14 |
| BM25 | 9/14 | 3/14 |
| Fusion | 11/14 | 7/14 |

Fusion did not improve the archived E5 result. Both returned candidates on all six unsupported questions in each language. Candidates do not establish a supported answer. Keep the existing English hybrid and Arabic retrieval settings. The previously scored panel cannot establish independent generalization. Each output row contains language, question ID, method, matching rank or null, and number of candidates.

Run `python scripts/replay_paper_ranking.py` from the repository root to regenerate the scores. The local feed uses PostgreSQL ranking and live embeddings on a separate collection. Its performance is unmeasured.

## Verification record

The final default Python suite ran 302 tests with 236 passes and 66 skips. The imagery environment separately exercised the two neural transit checks and both vegetation checks. The frontend passed lint, 135 unit tests and the production build. Six local feed tests and three encoder checks passed. Browser coverage above uses a controlled account service. Production login latency, public research freshness and signed-in model quality still need separate measurement.

The private feed now uses password authentication for its limited role on the local Docker storage network. Six n8n workflows were published and appeared in the scheduler after a restart. The team can check actual source freshness with [the read-only report](../../../automation/verify.sql). The installation needs a running computer and Docker. No Azure connection to the laptop is configured.

The December 15 first harvest stored 19 arXiv, two NASA NTRS and two Crossref records for 21 distinct searchable works. Ten eligible abstracts produced 26 unique indexed excerpts. A manual n8n replay indexed zero duplicates. The Crossref daily notice scan advanced two pages on replay and then deferred for provider cooldown. Three other source checkpoints covered the last complete UTC day. The local Python feed client found articles for TESS, lunar and light curves, resolved the records by ID and verified seven quote lookups across English and Arabic queries. These are smoke checks, not an independent quality evaluation.

## Release decision

Keep the branch under review. The existing Azure homepage and health endpoint returned HTTP 200 on commit 6a44d27. The first public catalog request returned HTTP 503. A repeat of /api/catalog?limit=1 returned HTTP 200 with source azure-sql. The original cause remains unconfirmed. Health alone does not establish SQL availability. No Azure settings or production weights changed. To roll back local feed integration, unset the two optional paper service environment variables and restart the backend. Confirm local research sources and researcher access checks still work.
