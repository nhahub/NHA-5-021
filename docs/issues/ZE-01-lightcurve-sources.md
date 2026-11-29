# [F7] ZE-01 — Verify light curves, labels and candidate joins

**Owner / branch:** Zeina Emad / `zeina-emad`  
**Scope:** source and label feasibility; no classifier training or probability claims.  
**Input sources:** [owner contract](../research/zeina-emad/Zeina.md), [pipeline](../pipeline.md),
[MAST](https://archive.stsci.edu/) and
[NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/).

## Acceptance criteria

- Retrieve real Kepler/TESS light curves with three representative IDs where
  feasible; document mission coverage and any justified sample exception.
- Preserve time system/reference/units, flux definition, quality masks, cadence,
  sector/quarter, headers, source version and retrieval date.
- Demonstrate candidate and false-positive disposition availability and exact
  label semantics; verify real candidate/star joins with Fares Ahmed.
- Identify repeat-target leakage and selection/class imbalance risks; propose
  target-disjoint validation. Lack of trustworthy labels blocks supervised claims.

## Test plan

Check missing/flagged flux, time offsets, repeated targets, ambiguous joins,
unavailable downloads and mismatched labels. Record bounded commands and actual
results. Future modeling must report PR-AUC/class metrics and calibration evidence.

## Outputs and review

`docs/research/zeina-emad/kepler-tess-lightcurves.md`, dictionary and join evidence using
the [source template](../templates/source-investigation.md). Review with Fares Ahmed
and Fares Hesham; human source acceptance precedes model work.
