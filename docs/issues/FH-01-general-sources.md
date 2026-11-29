# [F1, F2] FH-01 — Verify general NASA sources and profile inputs

**Owner / branch:** Fares Hesham / `fares-hesham`  
**Scope:** source selection, actual samples and metadata proposal.  
**Input sources:** [owner contract](../research/fares-hesham/Fareshesham.md), [pipeline](../pipeline.md),
[NASA Open Data](https://data.nasa.gov/), [Earthdata](https://www.earthdata.nasa.gov/)
and official mission catalogs. Exact endpoints require investigation.

## Acceptance criteria

- Evaluate at least two diverse sources; retrieve three representative records
  from at least one structured CSV/JSON/API source, or justify an exception.
- Record access/version, units, shape, nulls, duplicate keys and update/capture/
  retrieval dates. Distinguish catalog entries, granules and image pixels.
- Propose shared registry fields and explicit profile/quality component meanings;
  unavailable metrics remain null. Map domain-specific fields with the owners.

## Test plan

Repeat a bounded sample request; check malformed rows, duplicate IDs, missing
units, date parsing, pagination and errors/rate limits. Report actual outcomes,
sample size and measured or estimated cost separately.

## Outputs and review

`docs/research/fares-hesham/general-dataset-<name>.md` reports, a dictionary and proposed
registry using the [source template](../templates/source-investigation.md). Review
shared fields with Hassan, Fares Ahmed and Zeina before schema implementation.
