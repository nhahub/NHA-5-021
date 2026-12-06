# Ask NVIP research assistant

Ask NVIP accepts a free-form English question about Shahd's space science, mission systems, Earth imagery and web accessibility references. It retrieves supporting passages and returns a cited answer or an explicit evidence limit. Each request stands alone. The service runs locally on CPU and sends no questions to an external provider.

## Start the backend

From the repository root, use Python 3.12. The installer downloads about 145 MB of version-pinned public model files on first use, verifies every SHA-256 and reuses verified local files. The fitted index and ranker are already included in this folder.

```sh
python -m pip install -r AI/runtime-requirements.txt
python -m AI.rag.assets
python -m AI.app
```

The demo server listens on port 8000 by default. The Azure package step installs the same assets before deployment. The checkout contains everything needed for offline inference after the one-time installation.

## Frontend contract

Send one JSON object with the header `Content-Type: application/json` to `POST /api/research/ask`. The allowed input is a string from 1 to 2,000 characters after trimming. Use POST for questions and keep queries out of URLs.

```js
const response = await fetch("/api/research/ask", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ question: "Why does a star look dimmer when a planet crosses in front?" }),
  signal,
})
if (!response.ok) throw new Error("Research service returned " + response.status)
const result = await response.json()
```

| Field | Meaning |
|---|---|
| `status` | `answered` or `insufficient_evidence`. Both return HTTP 200. |
| `model`, `answer` | Release ID and display text. An evidence limit explains why a specific answer is unavailable. |
| `answer_mode`, `focus` | Present for answers. A complete generated sentence verified against the source is labeled `verified_generation`. Otherwise the service returns a contiguous `source_excerpt`. The focus is the selected source sentence. |
| `citations[]` | Each answer includes a passage ID, document ID, institution, title, locator, original source URL, license URL, required notice and verbatim quote. An abstention has an empty list. |

Render the answer, excerpt and attribution as text, including for sources about HTML. Link the source and license URL beside the required notice. The demo supports public references and has one inference slot. A busy request returns 429. Missing or damaged model files return 503. Invalid JSON or invalid fields return 400, oversized bodies return 413, and unsupported content types return 415. Keep the editable prompt when a request fails. See the [Ask NVIP frontend handoff](../../../frontend/ASK_NVIP.md).

## What was trained

The December 2, 2026 input audit passed all 16 of Shahd's package checks. All 72 Bronze files matched the original repository copies and all 727 Silver passage hashes matched. From 669 Gold research passages, 567 qualify for the text retrieval bundle. Four older tutor evidence links pointed to removed page navigation and were dropped during Shahd's remapping. The packaged model uses the surviving eligible passages and carries their original locators.

The build uses the Gold research retrieval list as its allowlist. It checks the passage text against its recorded hash, checks document lineage and carries the citation and rights notice into the model. The training input consists of **567 passages from 23 documents**. Training splits them into **1,640 short windows**, fits term frequencies across those windows and computes semantic vectors. FLAN-T5 generates a search question per passage. Those offline questions contribute vectors to retrieval only. A ranker learns four feature weights from 23 source-labeled queries and hard negatives. The pretrained neural networks retain their original weights.

At inference, the fitted index finds 24 candidate windows. A cross-encoder scores each question and candidate together. FLAN-T5 reads up to three shortlisted windows, and a final evidence check selects a supporting span or abstains. Each release records the Gold input checksum, fitted weights and model artifact hashes in [the manifest](manifest.json). The tutor questions, reference answers, student cards and worked simulator examples are outside the training input. The [development questions](../../rag/dev_cases.json) exercise retrieval and abstention during development.

| Base component | Role and source |
|---|---|
| MiniLM-L6-v2 | Semantic retrieval through [sentence-transformers](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and its [quantized ONNX export](https://huggingface.co/Xenova/all-MiniLM-L6-v2). |
| MS MARCO MiniLM-L6 | Passage relevance from the [cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) and [ONNX export](https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2). |
| FLAN-T5-small | Conditional question and answer generation using [Google's model](https://huggingface.co/google/flan-t5-small) and [ONNX export](https://huggingface.co/Xenova/flan-t5-small). |

The [asset installer](../../rag/assets.py) pins upstream revisions and checksums. The base models use the [Apache 2.0 license](LICENSE-Apache-2.0.txt). Each document retains its own attribution and rights. The model excludes the internal verification images and the flagged flattened tables.

## Verify and reproduce

Run from the repository root. The first command compares Shahd's Bronze copy with the original repository inputs. The argument avoids dependence on her personal downloads folder. Write the validation report to a local path of your choice.

```sh
python "data/last version chatbot/PIPELINE/tests/run_checks.py" --source data/AI_Data --report validation-local.json
python -m AI.rag.train
python -m AI.rag.evaluate
python -m unittest discover -s tests -p test_research_rag.py -v
```

[The evaluation report](evaluation.json) stores individual questions, returned answers, citations and failures. A paraphrase passes the automated check when it cites an allowed document, its quotation matches that document and the answer contains the case's required concepts. This is a small English benchmark. Phrase matches and source fidelity cannot establish scientific correctness. The separate tutor evaluation measures exact reference passage matches and behavior on questions that should receive an evidence limit. Its six simulator cases require a deterministic calculation with explicit inputs. A prose answer is outside their scope.

The corpus is uneven. One life-support handbook accounts for 343 of the 567 passages. Current events, private measurements, actual launch quantities and unrestricted conversational follow-ups need other evidence or tools. Human scientific review is pending.

## Measured results

| Check | Result |
|---|---|
| Fresh questions written for the final version | 6 of 10 in-scope paraphrases passed the source-and-content rubric. All 5 unsupported questions received an evidence limit. |
| Earlier diagnostic questions replayed on the final version | 7 of 15 in-scope paraphrases passed. All 8 unsupported questions received an evidence limit. The first version also scored 7 of 15 on this set. |
| Citation fidelity across those two panels | All 21 answers contained a quotation found verbatim in the cited Gold passage. None of the 38 question strings appeared verbatim in the research corpus. |
| Shahd's 12 factual tutor questions | 11 received an answer, 6 cited a reference passage listed for that question, and 9 retrieved a reference passage among the first three windows. |
| Shahd's scope and simulator cases | All 10 scope-limit cases received an evidence limit. All 6 calculation cases were deferred. Resource calculation is a separate simulator task. |

The transit example explained the observed dip in brightness, and the water-recovery example identified dehumidifiers that capture moisture from crew breath. A spot check also found two ways the automated rubric can mislead. The false-color answer passed its keyword check while explaining RGB composition and missing the scientific purpose of false color. The habitable-zone answer gave the definition from NASA's exoplanet overview, but the rubric required the dedicated habitable-zone source. Treat the release as an integration prototype and review scientific answers before using them for decisions.

## Generation evaluation, 3 December 2026

We ran the pinned FLAN-T5-small reader on 50 English questions. The 37 answerable questions comprise 25 existing paraphrases and 12 additional questions selected from the corpus. The other 13 ask for information the corpus cannot support. For each answerable question, we ran the normal assistant and a diagnostic run with one preselected passage containing the answer. The model weights, index and decoding settings were identical.

| Answerable questions | Fully correct | Partial | Wrong or off topic | No answer or draft |
|---|---:|---:|---:|---:|
| First draft from normal retrieval | 10 | 5 | 17 | 5 |
| Raw draft with a reference passage supplied | 17 | 7 | 13 | 0 |
| Final response from the normal assistant | 17 | 9 | 6 | 5 |
| Final response with a reference passage supplied | 22 | 2 | 0 | 13 |

One review scored whether the text delivered the requested fact, entity, relationship or quantity. Partial credit denotes relevant information with a required element missing. Only fully correct answers count toward accuracy. For the reference-passage diagnostic we forced one passage past the numerical retrieval thresholds. That setting measures the reader and answer selection under controlled conditions. The 50 questions form a small purposive sample and overlap earlier evaluations.

The normal assistant returned cited excerpts for all 32 answers it gave. It declined the other five answerable questions and all 13 unsupported questions. When we forced the raw reader to answer the 13 unsupported questions using related text, it gave a draft every time and never explicitly declined. A citation confirms the passage exists. It can still describe the wrong mission or the wrong spacecraft control.

With the correct passage supplied, the reader confused TESS with Webb and answered a planet-and-year question with “6,000 more”. It correctly identified Orion’s translational hand controller in the same diagnostic, while the normal response described the rotational controller. These cases support testing both passage selection and the accuracy of each generated claim. Keep the evidence checks enabled when comparing a replacement reader.
