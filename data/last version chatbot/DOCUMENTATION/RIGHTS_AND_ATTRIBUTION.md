# Rights and Attribution

## 1. Policy

The pipeline does not claim ownership of any source text. It records, per document and
per passage, the rights basis that was actually available in the supplied material, and
it gates retrieval on that basis. Nothing here is legal advice; the status
`machine_validated_scientific_review_pending` applies to the whole package.

## 2. Rights tiers used

| Tier | Documents | Retrieval | Obligation |
|---|---|---|---|
| `public_use_permitted_attribution` | 1 (NASA BVAD, NTRS 20210024855) | Allowed | Preserve authors, title, report number, revision/date, NTRS record, and the fact that third-party material keeps its own rights |
| `us_government_work_attribution` | 17 NASA HTML pages | Allowed | Attribution to NASA and source URL; third-party material, logos and images retain their own restrictions; no endorsement implied |
| `license_attribution_required_no_modification` | 5 W3C pages | Allowed with notice | Original URL + copyright notice + status; no modification/derivative publication as a standard |
| `internal_verification_only` | 5 page renders | **Not allowed** | Kept only as evidence that table cells were transcribed correctly; never redistributed or retrieved |
| `not_applicable_access_failed` | 2 excluded lessons | None | No content downloaded; no substitute invented |

Registry: `SILVER/rights/rights_registry.csv` (25 rows: 23 prepared + 2 excluded).
Every passage repeats its tier, status, attribution and a self-contained
`required_notice`.

## 3. NASA sources

- **BVAD (Life Support Baseline Values and Assumptions Document, Rev 2, February
  2022):** NTRS record 20210024855, document type Technical Publication, distribution
  "Public", copyright statement "Public Use Permitted" (record verified 2026-11-29).
  Authors: Michael K. Ewert (Johnson Space Center), Thomas T. Chen and Camilah D. Powell
  (Jacobs). Required notice used in the data:
  `Ewert, M.K., Chen, T.T., and Powell, C.D. Life Support Baseline Values and
  Assumptions Document, NASA/TP-2015-218570, Revision 2, February 2022. NASA NTRS
  record 20210024855, public use permitted; third-party material retains its own rights.`
- **NASA HTML pages:** NASA-authored editorial text, attributed with the source URL and
  the note that NASA content generally is not subject to copyright in the United
  States, while third-party material and NASA identifiers keep their own restrictions.
  No NASA logo, image, video or embedded third-party asset was extracted; only article
  text is used.
- Images referenced inside NASA pages were **not** copied. The only PNGs in the package
  are the five internal verification renders, which are not redistributed.

## 4. W3C sources

- License: **W3C Document License, 2023 version**
  (`https://www.w3.org/copyright/document-license-2023/`, in effect since 1 January
  2023; read 2026-11-29).
- Permissions: copy and distribute the document or portions in any medium, for any
  purpose, without fee, **provided that all copies include**: (a) a link/URL to the
  original W3C document, (b) the pre-existing copyright notice or the specified form
  "Copyright © [date] World Wide Web Consortium ... https://www.w3.org/copyright/document-license-2023/",
  and (c) the document STATUS if it exists.
- Restriction: no right to create modifications or derivatives, except derivative works
  inside software/supporting documentation that carry the required notice; publishing a
  derivative as a technical specification is prohibited.
- Compliance in this package:
  - W3C passages are stored as verbatim portions; the only change is whitespace and
    site-chrome removal during extraction, disclosed in every W3C record.
  - Each of the 48 W3C passages carries `license_url`, the source URL and a
    `required_notice` containing the copyright notice (48/48 verified).
  - Notice text used: `Copyright © 2026 World Wide Web Consortium. W3C® liability,
    trademark and permissive license rules apply unless otherwise noted. Original
    notices are retained in raw HTML; extraction changes formatting.` plus the source
    URL and license URL.
  - No W3C text is presented as a W3C standard or as a modified specification.
- The five W3C documents are: Introduction to Web Accessibility, Understanding
  Keyboard (WCAG 2.2 SC 2.1.1), Labeling Controls, Page Structure Tutorial, and the
  Document License page itself.

## 5. Project-authored content

Cards, curated student readings, navigation guides, glossary entries and QA cases are
project-authored educational material. Their `content_origin` is explicit
(`project_authored_source_grounded_summary`, `authored_evaluation_case_not_a_measured_observation`).
They are not attributed to NASA/W3C, and terms suggested by the project but absent from
the supplied corpus are listed in `card_vocabulary_not_in_source` rather than presented
as source vocabulary.

## 6. Excluded sources

| Document | Reason |
|---|---|
| `NASA_JPL_KEPLER_LESSON` | Actual download returned HTTP 403; no workaround or substitute |
| `NASA_WATER_FILTRATION_LESSON` | Legacy PDF download returned HTTP 404; no substitute |

They are recorded with `not_applicable_access_failed` and no content.

## 7. Redistribution guidance

- Safe to redistribute: Bronze copies of public NASA/W3C text, Processed text, Silver
  passages, and Gold datasets, **provided the bundled `required_notice`, source URL and
  license URL travel with the records**.
- Do not redistribute: the five verification PNGs (`bvad-072`, `bvad-073`, `bvad-086`,
  `bvad-123`, `water-04`). They are marked internal and excluded from retrieval; they
  remain only in the preserved input/Bronze for audit.
- Do not strip `attribution`/`required_notice` fields when exporting passages.
- Third-party figures, logos and embedded media were never extracted, so no separate
  third-party image licence is triggered by this package.

## 8. Verification

- Rights registry covers all 23 prepared documents; 23 `retrieval_eligible=True`,
  2 excluded `False`.
- W3C notice + URL coverage: 48/48 passages.
- Internal renders: 5/5 marked not for redistribution and excluded from the 567-item
  retrieval bundle.
- `run_checks.py` re-tests rights coverage, W3C notices and image handling on every run.

Legal review and any reuse beyond research/education remain the user's responsibility.