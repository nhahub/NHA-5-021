# Bilingual research evidence retrieval

Keep the original E5 ranking as the Arabic default. On 14 frozen answerable questions, the pilot found the target document in its first three results for one additional question, but found the specified supporting excerpt for one fewer question. Both Arabic configurations returned candidates on all six unsupported controls. The native research assistant labels these responses as sources.

## Frozen results

Each row scores the same 14 answerable questions and six unsupported controls in the indicated language. An excerpt hit requires both the annotated Gold passage ID and a quotation containing the annotated phrase, ignoring case. A document hit only requires the source document. Other excerpts may answer a question, so the excerpt score measures coverage of the frozen annotations. The report includes ranks, passage IDs and quotation hashes for every case. [Frozen questions](frozen-questions.json) · [Results](results.json)

| Language and retriever | Document at 1 | Document in top 3 | Excerpt at 1 | Excerpt in top 3 | Unsupported with candidates | Median warm retrieval |
|---|---:|---:|---:|---:|---:|---:|
| English, native hybrid | 14/14 | 14/14 | 11/14 | 13/14 | 0/6 | 638 ms |
| English, E5 comparison | 13/14 | 13/14 | 6/14 | 11/14 | 6/6 | 11 ms |
| Arabic, default E5 | 11/14 | 12/14 | 5/14 | 7/14 | 6/6 | 11 ms |
| Arabic, pilot | 12/14 | 13/14 | 6/14 | 6/14 | 6/6 | 11 ms |

The pilot gained the annotated excerpt on the Kepler reaction-wheel question and lost it on two questions about the W3C document license and HTML form labels. The Modern Standard Arabic subset moved from 5/8 to 3/8 excerpt hits. The Egyptian Arabic subset moved from 2/6 to 3/6. These small subsets use locally authored, aligned questions on 14 target documents. They do not provide an independent assessment of dialect coverage. Warm timings measure a single local CPU run on answerable questions and exclude model loading, network access and generation.

## Development and provenance

The December 7 panel has 12 answerable and four unsupported questions per language. The earlier E5 document rankings reproduced on all 32 question-language pairs. The English native document rankings reproduced on all 16 English cases. The development panel informed ranking choices. The locally frozen panel has separate prompts, and its newline-normalized SHA-256 is `302d6a30b673620f92acc7dc829b536982df4fdd5c0d47b6e3f839dcf7ab1ddc`. The December 12 replay kept the candidate's ranking parameters fixed. [Development questions](../../2026-12-07/bilingual-questions.json) · [Earlier E5 evaluation](../../2026-12-07/retrieval.json) · [Earlier English serving evaluation](../../2026-12-07/serving-retrieval.json)

| Arabic development configuration | Document at 1 | Document in top 3 |
|---|---:|---:|
| Original E5 | 4/12 | 7/12 |
| Best E5 window per distinct document | 4/12 | 8/12 |
| Remove the common corpus direction, then take distinct documents | 6/12 | 8/12 |
| Also weight title similarity and adjust for window count | 6/12 | 9/12 |
| Also normalize common Egyptian forms (full pilot) | 8/12 | 11/12 |

The pilot uses the existing E5 vectors. It removes the common direction from English window and title vectors, keeps one window per document, adds 0.5 times the title score and subtracts 0.006 times the natural log of the document's window count. On development questions the 2022 NASA handbook appeared in the first three results for 10/12 answerable Arabic queries under E5 and 0/12 under the pilot. Its 1,127 windows account for 69% of the 1,640-window corpus. The frozen panel has no question targeting that handbook, which leaves the risk of suppressing a relevant handbook passage unmeasured.

The evaluator reconstructed the index from the Gold documents, passages and retrieval allowlist, matching all 567 passages and 1,640 windows across 23 documents. It verified every indexed quotation and its attribution against Gold. It verified source, locator, rights notice and license for every returned native citation, plus institution for Arabic. Checksums cover the model, tokenizer, vectors, Gold inputs, English model manifest and evaluated code. Identifiers and quoted evidence remain traceable through the report. [Evaluator](evaluate.py) · [Results and checksums](results.json)

## Reproduction and scope

With the installed English runtime and models, use the existing checksum-verified E5 cache. From the project root run the following command, replacing the two paths with the cache location and desired output file.

```sh
python AI/evaluations/2026-12-11/research-retrieval/evaluate.py /path/to/e5-cache /path/to/replay.json
```

For a local native pilot, set `NVIP_MULTILINGUAL_INDEX` to the verified cache and `NVIP_ARABIC_RETRIEVAL_PILOT=1`. All other switch values select the original E5 ranking. The evaluator exercises both settings and checks that the default reproduces the original excerpts and ranking on every Arabic question. Both native Arabic paths include the source institution, notice and license metadata. The historical fixed-evidence export keeps its existing shape.

The direct native researcher endpoint returned only candidate sources on all six frozen unsupported Arabic controls under each setting. Hosted answer generation, semantic citation support, abstention and fabricated references require separate blinded grading. The project's per-language release thresholds are at least 95% supported cited claims, at least 90% appropriate abstention, and zero fabricated references. This retrieval evaluation provides no basis for enabling hosted Arabic generation. [Assistant release gates](../../2026-12-07/gates.json)