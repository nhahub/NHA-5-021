# ADR 001: organize local collected data by purpose

**Date:** 25 October 2026. **Status:** implemented for the initial shared sample.
**Requested by:** repository administrator HassanG04.

All local dataset files use `data/<domain>/`, including `data/AI_Data` for
Shahd's knowledge. Catalogs, light curves, imagery and general source samples
remain distinct. Source research, code and generated viewer pages retain their
existing locations. This is the local path contract; it does not provision Azure
or change the logical Bronze/Silver/Gold contracts in [pipeline.md](../pipeline.md).

Preserve committed source bytes, source manifests and original snapshot citations.
Different catalog exports remain separate until provenance and identity are
reviewed. Record relocations and hashes in `data/registry.json`. Derived products
must carry parent references and transformation versions and remain separate from
originals. Scripts, notebook inputs, imagery serving paths and continuation docs
must follow this layout. CI verifies source integrity and dataset structure offline.

The administrator requested owner-branch integration after actual data delivery.
Zeina's fetched branch now supplies 200 Kepler files. Her six reported TESS
curves remain unavailable; this limitation is explicit. Collection establishes
an initial shared sample and does not complete the scientific source gate,
classification model, LLM application or deployment.
