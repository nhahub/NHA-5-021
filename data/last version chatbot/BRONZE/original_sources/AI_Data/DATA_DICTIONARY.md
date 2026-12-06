# AI_Data field dictionary

## Reference manifest

`source_manifest.json` contains one record per source candidate.

| Field | Meaning |
|---|---|
| `document_id` | Stable collection identifier; not a fabricated NASA catalog ID |
| `status` | `prepared` or `excluded`; failures are never silently accepted |
| `requested_url`, `final_url` | Requested and returned official endpoints |
| `retrieved_at_utc` | Actual retrieval timestamp; separate from publication date |
| `raw_path`, `bytes`, `raw_sha256` | Exact downloaded representation and integrity evidence |
| `response_headers` | Content type, date, ETag and last-modified when provided |
| `word_count`, `passage_count` | Derived text counts for prepared records |
| `error`, `exclusion_reason` | Actual failed access and why a candidate was excluded |

An unknown publication date remains null. A retrieval timestamp is not a publication
date, an observation time or a guarantee of current source content.

## Knowledge JSONL

Each line of `processed/knowledge.jsonl` is one JSON object. It combines three
content origins. External passages have direct URL/hash/locator metadata. Project
documentation has repository revision and path metadata. Authored student material
links to its supporting passages through `evidence_passage_ids`.

| Field | Meaning |
|---|---|
| `passage_id` | Unique citation key; external keys include raw hash, PDF page and chunk |
| `document_id`, `title` | Parent source identity and readable title |
| `text`, `text_sha256` | Extracted/authored text and its checksum |
| `source_url`, `citation_url` | Evidence URL; use citation URL when supplied |
| `institution`, `source_version`, `publication_date` | Provider, known edition or snapshot, known date |
| `locator`, `pdf_page_1based` | HTML main content or the actual one-based PDF page |
| `word_start`, `word_end` | Source segment word offsets; end is exclusive |
| `raw_sha256`, `retrieved_at_utc` | Parent bytes and snapshot date |
| `content_origin` | External reference, project documentation or project-authored content |
| `evidence_passage_ids` | Supporting records for authored content; all must resolve |
| `repository_revision`, `repository_path` | Exact project snapshot for local documentation |
| `snapshot_path` | Byte-preserved local project snapshot, stored with a `.txt` suffix |
| `topics`, `features`, `audience`, `language` | Retrieval filters where applicable |
| `availability` | Implemented prototype or explicitly planned feature, for UI guidance |
| `rights`, `copyright_notice`, `license_url` | Attribution and reuse context for external text |
| `review_status`, `limitations` | Evidence limits; extraction is not full factual acceptance |

The 300-word external chunks overlap by up to 40 words. PDF chunks never cross
pages. Keep full-page/source text available when a chunk touches a table, equation
or a footnote. Formatting is changed during extraction; the raw file is authoritative.

## Simulator parameters and examples

| Field | Meaning |
|---|---|
| `parameter_id`, `label` | Resource or reference term |
| `value` | A number, a min/max range, or null for unresolved inputs |
| `unit` | Explicit units; crewmember-days, EVA crewmember-hours and system kW differ |
| `status` | Published reference, historical range, system demonstration or design target |
| `profile_id` | Assumptions that must remain together; alternatives are not additive |
| `source_locator`, `pdf_page_1based` | Table/edition/column and actual PDF page |
| `applicability` | Crew, activity, architecture and omissions attached to the value |
| `evidence_passage_ids`, `raw_sha256` | Traceability to the original source |
| `use_as_flight_requirement` | Always false in this educational dataset |

`worked_examples.json` records the inputs, expression, result, unit and exclusions.
They are derived educational examples. They are not downloaded observations,
trained-model predictions or real mission allocations. No density conversion
between litres and kilograms is silently applied.

## Student content and evaluation

Learning cards contain a question, plain-language explanation, source passages and
draft review state. Navigation guides contain steps, availability, control evidence
and the UI template hash. A guide that mentions an unbuilt shared screen says so.

Evaluation cases specify expected behavior, cited evidence, and optional reference
answers/arithmetic. Unsupported questions request the missing data or explain the
limit. Passing file-integrity checks is separate from running these cases against
an actual LLM; no LLM evaluation has been performed.
