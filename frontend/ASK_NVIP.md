# Ask NVIP

Ask NVIP at `/research/assistant` submits independent English questions to the local NVIP research backend. Research Discovery links to the same assistant and offers example questions as editable drafts. Scientific Literature retains its draft and provenance tools. The assistant endpoint performs corpus question answering. Standalone reference browsing, external publication search, and literature recommendations are unavailable.

## Local startup

From the repository root, use the team runtime requirements and pinned asset installer. Python 3.12 is the documented runtime. Local verification also used Python 3.13.7.

```powershell
python -m pip install -r AI/runtime-requirements.txt
python -m AI.rag.assets
python -m AI.app
```

The installed runtime includes NumPy, ONNX Runtime and Tokenizers. Installation downloads about 145 MB once and verifies the SHA-256 of all seven files under the ignored `AI/models/research-rag-v1/base/` directory. Required files are `embed.onnx`, `rank.onnx`, `encoder.onnx`, `decoder.onnx`, and their three tokenizer JSON files. The tracked fitted assets are `index.json`, `vectors.npy`, `questions.npy`, and the checksums in `manifest.json`. Inference uses CPU and requires no network calls or API credentials after setup. `PORT` defaults to 8000. Vite proxies `/api` to `http://127.0.0.1:8000` unless `API_PROXY_TARGET` is set. The browser's API base defaults to `/api`.

Start the frontend with `npm.cmd ci` and `npm.cmd run dev` from `frontend`. Open `/login`, choose Explorer or Researcher preview, then open Research Center and Ask NVIP. Production retains its existing access guard. Both roles send the same request. Researchers see the model release, document and passage IDs, and the selected sentence where returned. Preview role controls presentation.

## API contract

`POST /api/research/ask` expects `Content-Type: application/json` and a JSON object with only `question`. The server accepts 1–2,000 Unicode characters after trimming, with a 32 KiB request-body cap. The browser sends no history, role, catalog context, uploaded data or credentials. There is one inference slot.

| HTTP | Response |
| --- | --- |
| 200 answered | `model`, `status: "answered"`, `answer`, `answer_mode`, `focus`, and `citations`. |
| 200 insufficient evidence | `model`, `status: "insufficient_evidence"`, explanation in `answer`, and an empty `citations` array. |
| 400 / 413 / 415 | Invalid JSON or question, oversized body, or unsupported content type. |
| 429 | The inference slot is busy. Retry after a moment. |
| 503 | The model failed to initialize or answer. Health can still report `ok` because it does not load the research model. |

`source_excerpt` is a verbatim selected passage. `verified_generation` is a complete generated sentence matched against source wording. `focus` is the selected source sentence. The frontend labels both modes and renders answers, quotes and rights notices as plain text. Citations carry passage and document IDs, title, institution, locator, source URL, license URL, required notice and exact quote. The frontend renders credential-free HTTPS links and shows an error if an answered response has no usable attribution and quote. It does not calculate a confidence score.

The browser has a 45-second deadline and keeps the draft on failure. Retry resends the original question. Cancel, clear and navigation abort the browser request and discard stale responses. An inference operation already running on the server may still hold its slot until it finishes. The display history lives in the current page and does not establish model memory. Starter and handoff links can prefill a draft or provide a navigation reference. Opening a prefilled link performs no inference.

## Corpus and local verification

Shahd’s November Gold snapshot has 23 documents and 669 research passages. The indexed retrieval bundle selects 567 eligible passages and yields 1,640 windows. It combines local semantic and lexical features, a fitted ranker, a cross-encoder and a pinned FLAN-T5-small reader. The reader examines up to three shortlisted windows. Final responses select a source excerpt, match a full generated sentence against source wording, or abstain. The assistant excludes tutor answers, calculation cases and images from inference. See the [Gold package](../data/last%20version%20chatbot/README.md), the [model guide](../AI/models/research-rag-v1/README.md), and the [stored benchmark](../AI/models/research-rag-v1/evaluation.json).

On December 4, 2026, the local endpoint first returned 503 with the base models missing. After installation it returned seven cited answers and two abstentions across nine direct questions. The first successful request took about 6.2 seconds and subsequent in-scope probes took about 1.4–3.8 seconds. The Gold bundle and three fitted artifacts matched the release manifest. Every returned excerpt, notice, locator and URL matched its eligible Gold record.

| Live question | What the service returned |
| --- | --- |
| What does the term exoplanet mean? | Defined an exoplanet as a planet beyond our solar system and cited the [NASA exoplanet overview](https://science.nasa.gov/exoplanets/). |
| What did the Kepler mission look for? | Described Kepler’s search for Earth-sized planets around other stars and cited [Kepler / K2](https://science.nasa.gov/mission/kepler/). |
| What is remote sensing? | Described observing and measuring without direct contact and cited [NASA Earth Observatory](https://science.nasa.gov/earth/earth-observatory/remote-sensing/). |
| How does the International Space Station reclaim water from the cabin air? | Identified dehumidifiers capturing moisture and cited [NASA’s ISS water recovery article](https://www.nasa.gov/missions/station/nasa-achieves-water-recovery-milestone-on-international-space-station/). |
| How does the transit method detect exoplanets? | Returned a [NASA passage about TESS and post-detection calculations](https://science.nasa.gov/exoplanets/how-we-find-and-characterize/) that omitted the dip in observed starlight. |
| What do the different bands in Landsat data measure? | Cited the [NASA false-color guide](https://science.nasa.gov/earth/earth-observatory/how-to-interpret-a-false-color-satellite-image/) with a passage about selecting band combinations. The excerpt left the measured bands unexplained. |
| How do I bake a chocolate birthday cake? | Reported insufficient evidence and returned zero citations. |

Citation fidelity and scientific relevance are separate checks. The release can select an off-topic or incomplete excerpt. The team's stored source-and-content benchmark passed 13 of 25 in-scope paraphrases, and all 13 unsupported controls abstained. Current events, private/uploaded data, multi-turn reasoning and mission-specific calculations are outside the supported workflow.

Use `python -m unittest discover -s tests -p test_research_rag.py -v` from the root. From `frontend`, run `npm.cmd run test:e2e:live -- research-assistant.spec.js` against the actual backend and `npm.cmd run test:e2e -- ask-nvip.spec.js` for controlled failure and cancellation tests. Local direct-response and screenshot evidence is kept in the Git-ignored `frontend/playwright/.cache/task104/` directory.
