# Fares Ahmed — Exoplanet Candidates & Research Priority

**Owner:** Fares Ahmed Lotfy Salem  
**Branch:** `fares-ahmed` (**only this engineer writes to this branch**)  
**Features:** **6 — Exoplanet Candidate Explorer; 8 — Research Priority Scoring**  
**Source validation deadline:** **22 Oct 2026 (proposed)**  
**Dependencies:** Fares Hesham (shared data catalog) and Zeina Emad (Feature 7 confidence output).  
**Core references:** *Nasa Features.md*, Features 6 and 8; proposal PDF pp. 3–4, 7, 10 (candidate explorer, two scores, MVP).

## Your mission

**Integration update — 20 November 2026:** `notebooks/exoplanet/Kepler.ipynb`, `notebooks/exoplanet/Tess.ipynb` and
the exports under `data/Exoplanet_Data/Cleaned/` are included. Cleaned tables
contain 7,397 Kepler and 6,893 TESS rows. Missing-uncertainty imputation,
TESS error/limit-field removal and selection effects need scientific review
before modelling; see the [integration review](../team-integration-2026-11-20.md).

**Collection update — 25 October 2026:** catalog inputs and historical profiles
are in [data/Exoplanet_Data](../../../data/Exoplanet_Data/README.md). Profiling scripts now
use repository-relative defaults. Next: complete source/units/rights review and
test mission-specific candidate/star joins against Zeina's shared sample. Keep
catalog disposition, future model confidence and research priority distinct.
See the [collection audit](../team-data-audit-2026-10-25.md).

Research and implement a **searchable Kepler/TESS candidate catalog** and a **transparent follow-up research-priority ranking**. The platform must allow researchers to choose a candidate, inspect its host-star and planet-like attributes, see where values came from, compare candidates, and understand why one candidate deserves further investigation.

**Critical scientific distinction:** a candidate's confidence in being planet-like (owned by Zeina's ML lane) **is not** the same as research priority. Ranking must never be presented as planet confirmation or proven habitability.

## W1 — Data-source research (hard gate)

Find and test at least one appropriate official NASA/MAST-related **candidate catalog**, ideally including evidence for both Kepler and TESS. Suggested *starting points to investigate*, **not assumed to be ready-to-use datasets**: [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/), [MAST](https://archive.stsci.edu/), and links provided by the [Space Apps exoplanet challenge](https://www.spaceappschallenge.org/2025/challenges/a-world-away-hunting-for-exoplanets-with-ai/).

1. Locate the exact catalog / endpoint, description, access/licensing notes, update timestamp, identifiers and release/version.
2. **Actually retrieve** at least 3 representative records; include one Kepler-origin and one TESS-origin sample if available. If a source does not provide both, propose a validated second source.
3. Record catalog candidate ID, **mission-specific** ID, star ID, candidate status/disposition, orbital period, candidate radius and stellar data *with units and meanings*.
4. Check optional useful factors: estimated irradiation, stellar luminosity/temperature, SNR, number of transits, catalog confidence/disposition flags, follow-up availability and missing data. Never claim these columns exist without finding them.
5. Establish joins to Zeina's light curves using **real matching IDs** and explain one-to-many cases; coordinate mapping explicitly with Zeina.
6. Test paging/filters, null values, duplicate identifiers, alternate units, status semantics and access failure.
7. Write your result using [`docs/templates/source-investigation.md`](../../templates/source-investigation.md) as `docs/research/fares-ahmed/candidate-catalog.md`.

**Deliver by Thu 22 Oct:** official links, working retrieval command/sample IDs, field dictionary, catalog differences, join key proposal, suitability result and missingness summary. Share the join proposal with Zeina before designing ranking.

## W2–W4 — Feature 6: Candidate Explorer

**Build outputs:**

- A standardized `transit_candidates` dataset in Silver with documented source versions/IDs, units, correct nulls and star relationships.
- An analysis-ready Gold candidate table with a stable platform `candidate_id`, retained original KOI/TOI identifiers, `mission`, `star_id`, scientific attributes, disposition and provenance.
- Search/filter/sort contract for mission, candidate status, orbital period, candidate radius and *available* star properties.
- Candidate detail record with visible units, source, source date/version, uncertainties and unknown fields.
- At least 3 real sample candidate records and one missing-data case for the consumer/UI.

**Proposed fields** (confirm using real data):

```text
candidate_id, source_catalog, source_record_id, mission, star_id,
orbital_period_days, candidate_radius_earth, stellar_teff_k,
stellar_radius_solar, candidate_disposition,
source_version, retrieved_at_utc, attributes_json, missing_fields
```

Store scientific uncertainty/error columns when actually provided. **Never map “unknown” to zero** or mix catalog “candidate” and “confirmed” dispositions.

## W4–W7 — Feature 8: Explainable Research Priority

1. Define intended audience: which candidates deserve human follow-up, **not** which planet is “most habitable.”
2. Propose a score **0–100** with versioned, interpretable components. The proposal mentions: candidate evidence, potential-habitability *proxies*, observation quality, novelty/scientific interest, and follow-up value. Weights are **not preapproved** and require written justification and sensitivity analysis.
3. Avoid using unavailable metrics as made-up values. Define missingness penalty/coverage reporting, conditions for “insufficient evidence,” score confidence/quality and normalization per mission.
4. Integrate Zeina's **actual** model result only after she has delivered score version, evaluation metrics, candidate ID joins and calibration status. Until then, show priority computed on known catalog properties with an explicit **catalog-only / provisional** label.
5. For each ranked candidate, expose score, component weights, top positive/negative reasons, missing evidence and recommended scientific next steps.
6. Test score repeatability, rank sensitivity to weights, edge cases and rank consistency across Kepler/TESS distributions; obtain feedback from a domain reviewer when possible.
7. Work with Shahd on explanations and with Fares Hesham on SQL-ready Gold tables.

**Minimum integration payload** (illustrative; freeze via interface PR):

```json
{
  "candidate_id": "source-qualified-id",
  "source_catalog": "verified catalog name",
  "research_priority": {
    "score_0_to_100": null,
    "status": "insufficient-evidence",
    "method_version": "priority-v0.1",
    "components": [],
    "missing_evidence": ["actual missing field names"],
    "explanation": "Explain measured facts and unknowns."
  },
  "candidate_confidence": null,
  "source_record_ids": [],
  "limitations": ["Not a planet confirmation or habitability proof"]
}
```

All values above are *interface placeholders*, not scientific predictions. `null` means no calculated score.

## Acceptance criteria

- [ ] At least one **tested** source report, including Kepler + TESS coverage plan and sample IDs.
- [ ] Each displayed physical quantity has a unit, source, target join key and missing-data semantics.
- [ ] Search/filter returns real candidate records; no fake NASA “confirmed” field.
- [ ] Zeina join/prediction contract documented and tested on matching record IDs (when available).
- [ ] Priority components, weights, method version, evidence and sensitivity recorded; different from ML confidence.
- [ ] Missing data causes visibly conditional/insufficient ranking, not fabricated certainty.
- [ ] No implication that “high priority” = confirmed or habitable.
- [ ] Tests cover duplicates, unusual radii/periods, mixed units, missing target matches and null labels.
- [ ] PR from `fares-ahmed` → `main`; **admin** alone merges.

## Recommended issue sequence

`FA-01` Source inventory → `FA-02` Catalog & join dictionary → `FA-03` Silver/Gold candidates → `FA-04` Candidate Explorer payload → `FA-05` Priority rubric/sensitivity → `FA-06` Confidence integration → `FA-07` Scientific review/demo.

## Codex / Antigravity split

**Codex:** source retrieval scripts, catalog ETL, schema validation, scoring algorithm/weights tests, APIs.  
**Antigravity:** search/detail UX review, clarity of science explanations, missing-evidence behavior, candidate comparisons, accessibility.  
**Human Fares Ahmed:** validate real records and ranking criteria, own branch/PR, cross-lane approvals.

See [`github.md`](../../github.md) for repository policy and [research handoffs](../README.md).
