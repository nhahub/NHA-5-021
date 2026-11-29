# [F3, F4, F5] HG-01 — Prove a comparable NASA image pair

**Owner / branch:** Hassan Gebril / `hassan-gebril`  
**Scope:** H1 source investigation; defer frontend, change model and storage design.  
**Input sources:** [Hassan plan](../research/hassan-gebril/Hassan.md), [pipeline](../pipeline.md),
[original features](../references/Nasa%20Features.md),
[proposal](../references/NASA%20Visual%20Intelligence%20Platform%20Proposal.pdf), and
official NASA archives identified during research.

## Acceptance criteria

- Test three representative real records from one viable source, including two
  observations of a proven common footprint/target at different capture times.
- Preserve IDs, URLs, mission, instrument, capture/retrieval dates, CRS/target,
  format, dimensions, checksums, processing level and original metadata.
- Demonstrate overlap and alignment feasibility; disclose missing metadata,
  resolution, clouds, illumination and processing differences.
- Document terms and bounded download instructions, a dictionary and suitability
  decision. Do not treat visual similarity as overlap evidence.

## Test plan

Check content decoding/type, missing metadata, invalid/unavailable records,
corruption and incompatible pairs. Record actual source IDs and failed cases.
No large downloads before access and storage estimates are reviewed.

## Outputs and review

`docs/research/hassan-gebril/imagery-source.md`, a small manifest and dictionary using
the [source template](../templates/source-investigation.md). Ask Fares Hesham to
review metadata compatibility and Shahd/Antigravity to review provenance and
comparison warnings; human acceptance precedes H2–H4.
