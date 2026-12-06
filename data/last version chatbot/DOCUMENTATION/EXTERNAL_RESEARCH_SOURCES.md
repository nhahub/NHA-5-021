# External Research Sources

This register lists the **external** pages consulted to verify rights and citation
metadata. External research was used only for rights/citation confirmation; no
scientific value, unit, formula or page number in the datasets was sourced from these
pages. All scientific content comes from the supplied source files.

| # | Source | URL | Consulted (UTC) | What it was used for | Result |
|---|---|---|---|---|---|
| 1 | NASA NTRS record 20210024855 — Life Support Baseline Values and Assumptions Document | `https://ntrs.nasa.gov/citations/20210024855` | 2026-11-29 22:07 | Confirm title, document type, authors, publication date and distribution/copyright status of the BVAD PDF | Document type Technical Publication (TP); authors Michael K. Ewert, Thomas T. Chen, Camilah D. Powell; publication date 1 February 2022; acquisition source Johnson Space Center; distribution "Public"; copyright "Public Use Permitted" |
| 2 | W3C Document License, 2023 version | `https://www.w3.org/copyright/document-license-2023/` | 2026-11-29 22:06 | Confirm the exact obligations for copying W3C document portions | License permits copying/distribution of the document or portions in any medium provided every copy includes the original URL, the copyright notice (or the specified form) and the document status; no right to create modifications/derivatives except implementation material that carries the notice; derivative publication as a technical specification prohibited |
| 3 | NASA Images and Media Usage Guidelines | `https://www.nasa.gov/nasa-brand-center/images-and-media/` | Not re-fetched; recorded in the supplied `sources.json` | Attribution pointer for the NASA HTML tier | Used only as the license/attribution URL in the registry; no NASA image or logo was extracted, so no media-specific permission is exercised |
| 4 | BVAD PDF download endpoint | `https://ntrs.nasa.gov/api/citations/20210024855/downloads/BVAD_2.15.22-final.pdf` | Source retrieved 2026-10-25 (recorded in Bronze) | Actual source file for BVAD | 235 pages; SHA-256 `b9eab584c2bc...`; preserved byte-for-byte |

## Excluded download attempts (recorded, not researched further)

| Source | URL (from supplied registry) | Result | Action |
|---|---|---|---|
| NASA JPL Kepler lesson | Supplied lesson URL | HTTP 403 on the actual download | Excluded; no workaround, no substitute |
| NASA water filtration lesson | Supplied legacy PDF URL | HTTP 404 on the actual download | Excluded; no substitute |

Statuses come from the supplied repository's `coverage.json` / `sources.json` and are
reproduced in `source_registry.csv` and `excluded_sources.csv`. They were not re-fetched
during this build.

## Use policy applied

1. External pages were used to **confirm** metadata already implied by the supplied
   files, not to add new scientific claims.
2. Where an external page could not be read reliably (e.g. JavaScript-only rendering),
   no fact was asserted from it.
3. Quoted license language is limited to the operative requirements needed for
   compliance; full license text is not reproduced.
4. No external image, logo or third-party asset was downloaded or embedded.
5. Conflicting or missing information was recorded as missing, not filled from an
   external source.

## Verification timestamps

The two live checks above were performed through the assistant's web-fetch tool on
2026-11-29 (UTC). The rendered pages were read as untrusted data; only the specific
metadata/rights statements listed in the table were extracted. Local system date at
documentation time: 2026-11-30.