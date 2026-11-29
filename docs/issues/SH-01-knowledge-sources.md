# [F9–F13] SH-01 — Verify knowledge sources and learning assumptions

**Owner / branch:** Shahd Usama / `shahd-usama`  
**Scope:** evidence registry, guided learning and accessibility requirements;
simulator values require sources, otherwise defer the simulator.  
**Input sources:** [owner contract](../research/shahd-usama/Shahd.md), [pipeline](../pipeline.md),
[NASA Science](https://science.nasa.gov/) and archive-authored educational material.

## Acceptance criteria

- Test access to representative authoritative pages/documents and record title,
  agency, version, URL, access date, rights and exact cited passages.
- Map four bounded assistant questions to required real platform outputs and
  specify insufficient-evidence behavior; preserve confidence/priority distinction.
- Define keyboard flow, labels, chart alternatives and visible focus requirements.
- For the proposed four-person, 30-day lunar exercise, document cited resource
  units/ranges separately from teaching assumptions, or mark it deferred.

## Test plan

Check citation support, inaccessible/missing pages and unsupported questions.
Review keyboard/error-state requirements against proposed flows; do not claim
implemented accessibility compliance. Record missing evidence and access limits.

## Outputs and review

`docs/research/shahd-usama/knowledge-and-simulator-sources.md`, bibliography and assumption
register using the [source template](../templates/source-investigation.md). Review
required API outputs with all four science/data owners before implementation.
