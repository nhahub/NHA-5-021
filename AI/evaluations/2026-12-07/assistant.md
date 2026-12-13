# English and Arabic assistant evaluation

The signed-in guide offers students navigation, learning cards and the lunar resource calculator. Researchers can navigate, look up publications, inspect candidate follow-up criteria and ask questions against cited passages. The server checks the account role. The Arabic card text is curated, and numerical mission answers call the same calculator as the simulator.

## Retrieval

We evaluated a TF-IDF lexical baseline and a quantized multilingual E5 encoder against the same 567 passages and 1,640 indexed windows. Twelve answerable questions have aligned English and Arabic forms. Four more questions per language test unsupported requests. A hit means that the expected document appeared among the first three results. It does not establish that the excerpt answers every claim.

| Language | Serving hybrid top three | TF-IDF top three | Multilingual E5 top three |
|---|---:|---:|---:|
| English | 12 / 12 | 12 / 12 | 10 / 12 |
| Arabic | 0 / 12 | 1 / 12 | 7 / 12 |

The serving English endpoint uses hybrid ranking and reranking. The Arabic retrieval pilot uses E5 when the native index is installed. Five of the twelve answerable Arabic questions still missed the expected document. These small sets do not establish broad dialect or research-topic coverage. [Questions](bilingual-questions.json) · [Ranks, corpus hash and encoder revision](retrieval.json)

The shipping search endpoint was replayed using its own filters and reranker on the same questions. The 14 navigation examples in each language cover 12 destinations and two role denials. All passed after revising the routing rules. They are functional regressions and include prompts used during development. [Serving search](serving-retrieval.json) · [Navigation cases](navigation.json)

```sh
python scripts/evaluate_guide.py navigation navigation.json
python scripts/evaluate_guide.py retrieval serving-retrieval.json
```

## Generation

Gemma, Qwen and GPT-OSS each have 32 scheduled question-language cases with identical evidence, 96 comparisons in total. The evidence SHA-256 is `4abb6b16a283a12a3063f6d006ca82dd258f00c40204a98a0336504ac0a1a233`. Hosted generation, latency, quota use and human citation grading await a Cloudflare account. The existing generator previously fully answered 17 of 37 answerable English questions. A change in retrieval performance cannot establish a change in generator quality. [Baseline assessment](../../models/research-rag-v1/README.md)

The blinded review counts supported claims and fabricated references and grades unsupported questions in each language. Release requires at least 95% supported cited claims, at least 90% appropriate abstention on unsupported questions, and zero fabricated references. The runner retains raw and displayed answers for review. A filtered-out invalid answer remains visible to the evaluator. [Frozen gates](gates.json) · [Benchmark status](generators.json) · [Runner](../../../pilot/benchmark-generators.mjs)

Prepare the retrieval evidence with the pinned model and tokenizer in the machine-readable report. Pass the resulting local metadata file to the generator task. Use a private output directory and put the human grades in its `human-audit.json` before scoring.

```sh
python scripts/evaluate_bilingual_retrieval.py /path/to/e5-cache AI/evaluations/2026-12-07/bilingual-questions.json /path/to/retrieval.json /path/to/fixed-evidence.json --build
node pilot/benchmark-generators.mjs prepare /path/to/fixed-evidence.json /path/to/review
node pilot/benchmark-generators.mjs run /path/to/fixed-evidence.json /path/to/review
node pilot/benchmark-generators.mjs score /path/to/fixed-evidence.json /path/to/review
```
