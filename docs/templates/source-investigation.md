# Source investigation — TITLE

Status: NOT TESTED / UNDER REVIEW / ACCEPTED / REJECTED  
Owner / assigned branch:  
Issue / feature IDs:  
Investigation date / reviewer:

## 1. Source and authority

Provider, exact archive/catalog/collection ID, release/version, authoritative
description URL, retrieval endpoint, access/license/attribution terms, credentials
required (never include credentials), and known restrictions.

## 2. Actual retrieval evidence

UTC access timestamp, reproducible command/script and environment, request/filter
parameters, response status, failures, rate limits, retry/timeout policy, measured
duration and bytes. Separate observation/capture time from retrieval time.

| Source record ID | Observation time + time system | Format / shape / size | Original headers / metadata | URL / checksum |
|---|---|---|---|---|
| Fill after actual retrieval | | | | |

Retrieve at least three representative records or justify a small-source exception.
Keep raw assets outside Git; commit a manifest and bounded retrieval instructions.
Label every artificial fixture `SYNTHETIC TEST FIXTURE`.

## 3. Data dictionary and quality

| Source field | Meaning | Type / unit / time reference / CRS | Missing / sentinel / quality flags | Proposed platform field |
|---|---|---|---|---|
| Fill from actual records | | | | |

Include record count/shape, duplicate keys, null fractions, validity checks,
processing level, uncertainty and source selection limits. Unknown is not zero.

## 4. Keys, joins and lineage

Stable source IDs and candidate/star/target mapping; one-to-many cases; real
matching samples; ambiguous/missing joins; Bronze parents; transformation version;
Silver/Gold outputs; downstream owner acknowledgement.

## 5. Domain-specific hard gate

- Imagery: two dated real observations; common footprint/target evidence, CRS,
  overlap, scale and registration feasibility; illumination/cloud/sensor caveats.
- Candidates/light curves: mission-specific IDs, time reference, flux definition,
  quality masks, disposition/label source and meaning; class balance and proposed
  leakage-safe star/time/mission splits; actual join evidence.
- Knowledge/simulator: cited passages and authority; access terms; units/ranges;
  separate published reference values from educational assumptions.

Mark non-applicable gates explicitly and explain why.

## 6. Suitability, limitations and costs

Features enabled and unsupported; sample representativeness; storage/runtime/API
cost (measured or estimated); uncertainty and access limitations; alternatives.
Candidate confidence and follow-up priority remain separate. No confirmation or
habitability claim follows from a score.

## 7. Test plan and observed results

Commands and results for missing records, duplicates, malformed data, unexpected
units, corrupt downloads, timeouts/rate limits and ambiguous joins. Record tests
not run and the reason. Documentation validation is not scientific validation.

## 8. Decision and review

Proposed status, evidence supporting it, unresolved blockers, owner and next step.
Record human reviewer and acceptance date only after actual review.
