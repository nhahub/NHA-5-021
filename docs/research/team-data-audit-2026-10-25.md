# Team collection audit — 25 October 2026

**Result:** every lane has an initial available dataset. Scientific source
acceptance and full feature implementation remain incomplete. This review read
the fetched branch files and decoded the uploaded tables; it did not execute
download notebooks, train models or provision cloud resources.

| Branch | Actual initial evidence | Remaining work |
|---|---|---|
| `fares-ahmed` | Kepler 9,564 rows / 153 columns; TESS 8,148 / 91; profiling code/reports already on main | Complete source dates/rights/units review, join contract and priority methodology |
| `fares-hesham` | Separate Kepler/TESS exports, DONKI 10 rows / 15 columns, NeoWs 10 / 3 and supplied archive already on main | Source investigation/dictionary, nested NeoWs structure, archive inspection and reproducible preparation |
| `hassan-gebril` | Three real 1200 × 900 Nile Delta GIBS browse images; original cache and metadata now shared under Imagery_Data | Calibrated observations, reviewed benchmark, scientific acceptance and shared integration |
| `shahd-usama` | 23 downloaded NASA/W3C references, 711 knowledge records, student cards, simulator assumptions and 28 authored evaluation cases | Human content review, grounded assistant, deterministic calculator and application evaluation |
| `zeina-emad` | 200 Kepler files, 12,080,728 total rows, 255,210,821 curve bytes, three source catalogs and three metadata/label tables | TESS files not shared, source FITS/header lineage, label-policy/join review and leakage-safe model work |

Zeina's latest fetched head `13b6abb` includes the actual files. An older local
checkout had only her notebook and source report; that stale view has been
superseded by the fresh all-branch checkout. The administrator asked to wait for
actual data before integration. The uploaded Kepler sample satisfies that initial
delivery condition; the six TESS curves mentioned in notebook outputs are not
counted as shared files.

## Integrity and limitations

- All 206 Zeina Parquet files decoded successfully. The 200 KIC IDs match the
  coverage manifest and occur in the signal table. Coverage checks compare row
  count, good cadences, quarters and time span to the actual files.
- KIC 3832474, 5897826 and 10662202 retain their mixed-label flags. Labels belong
  to signals; the star-level convenience label is not safe for these stars.
- Shahd's 79 integrity checks passed. They test source hashes, passages, units,
  source spans and arithmetic, not LLM quality or complete mission planning.
- The imagery originals match their recorded hashes. They are rendered browse
  products, with exact capture times unavailable. No physical-change accuracy
  or calibrated imagery collection is claimed.
- Supplied catalogs and archive bytes are preserved. Distinct catalog snapshots
  have not been collapsed merely because row counts match. Original retrieval
  times and source acceptance remain unverified where metadata is absent.

## Organization and continuation

Verification on the organized tree: 305 inventoried file hashes, 200 full Kepler
tables and three imagery originals passed; Shahd's 79 integrity checks passed;
both catalog profiling scripts ran using their new default inputs; 112 Python
tests (including five Edge browser checks) and two JavaScript tests passed.
The browser checks now verify that relocated images actually load at 1200 × 900.
Notebook code cells compile; collection notebooks were not executed. Documentation
links and patch whitespace also passed. Linux CI skips the Edge-specific tests.

The [data index](../../data/README.md) is the current path map.
[registry.json](../../data/registry.json) records exact bytes, previous paths and all
six fetched branch revisions. Original project snapshots and historical profile
outputs retain their source/run context. Local databases, future bulk downloads,
generated output and private assistant prompts are excluded.

Next: source/dictionary review, common identifiers and joins, deterministic
preparation with before/after profiles and provenance, then domain baselines and
consumer integration. Collection does not close the scientific gate in
[pipeline.md](../pipeline.md). Owner-specific continuation notes identify these
remaining tasks.
