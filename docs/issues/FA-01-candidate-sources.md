# [F6, F8] FA-01 — Verify candidate catalogs and join keys

**Owner / branch:** Fares Ahmed / `fares-ahmed`  
**Scope:** source feasibility only; no model confidence or priority score yet.  
**Input sources:** [owner contract](../research/fares-ahmed/FaresAhmed.md),
[pipeline](../pipeline.md), [original features](../references/Nasa%20Features.md),
[NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/) and
[MAST](https://archive.stsci.edu/). These portals are unverified starting points.

## Acceptance criteria

- Identify exact catalogs/endpoints and their terms/version; retrieve at least
  three actual candidate records and document Kepler/TESS coverage or gaps.
- Preserve catalog/mission candidate IDs, star IDs, status semantics, period/radius
  units, uncertainty, nulls and source metadata in a dictionary.
- Demonstrate candidate-to-star/light-curve mapping with Zeina on real shared IDs.
- List available priority inputs without inventing values or merging confidence
  and research priority.

## Test plan

Record reproducible bounded retrieval, IDs and UTC access date. Check duplicate
IDs, missing physical quantities, mixed units, missing/ambiguous joins and access
failure. Record unavailable tests explicitly.

## Outputs and review

`docs/research/fares-ahmed/candidate-catalog.md` plus a small manifest/dictionary in that
directory; no unapproved raw downloads. Review with Zeina and Fares Hesham, then
request human source acceptance. Use the [source template](../templates/source-investigation.md).
