# From catalog signals to downloadable curves

Audit of the artifacts at 56a92f8, 6 December 2026. A signal is a candidate ephemeris. Several signals can share one stellar time series. Each cell below gives **signals / distinct mission-specific stars**.

| Population | Kepler | TESS | Both |
|---|---:|---:|---:|
| Bronze ephemerides | 9,564 / 8,214 | 8,030 / 7,731 | 17,594 / 15,945 |
| In the seeded download plan | 610 / 500 | 518 / 500 | 1,128 / 1,000 |
| Planned and recovered | 610 / 500 | 458 / 440 | 1,068 / 940 |
| Planned with persistent no-data result | 0 / 0 | 60 / 60 | 60 / 60 |
| Recovered outside the plan | 354 / 277 | 15 / 14 | 369 / 291 |
| Neither planned nor in the download manifest | 8,600 / 7,437 | 7,497 / 7,217 | 16,097 / 14,654 |
| Manifest stars joined to Bronze signals | 964 / 777 | 473 / 454 | 1,437 / 1,231 |
| Silver signal metadata | 964 / 777 | 473 / 454 | 1,437 / 1,231 |

The Bronze notebook removed 116 of 17,710 input rows for missing or invalid timing before producing these counts. Its cell 38 then selected 200 positive, 200 negative and 100 unresolved stars per mission, with seed 42. The failure log has 87 stars. Twelve remote-service errors, ten connection errors, four timeouts and one interrupted transfer subsequently appear in the manifest. The persistent 60 are all recorded as no matching TESS SPOC two-minute product. The archive may have added products since. The files do not establish whether anyone attempted other targets outside the recorded runs.

The Silver notebook marks short baselines and low cadence counts. No Silver record has a skip or processing error. There are 435 positive, 322 negative and 207 unresolved Kepler signals, plus 218 positive, 163 negative and 92 unresolved TESS signals. Thus 1,138 of the 1,437 can be used for supervised evaluation before any new coverage cut. Unresolved signals retain their own status.

The archived extraction notebook at 020e04da:notebooks/lightExtract.ipynb used Lightkurve, long-cadence Kepler and two-minute SPOC TESS, with explicit head limits. The tracked historical sample contains 200 Kepler stellar curves and six TESS stellar curves. These extracted Parquets do not supply original FITS checksums. Counts above come from mission/star joins of targets, download_plan, download_failures and lc_manifest plus signal IDs in silver_signals. The quotas and ephemeris screen come from the saved notebook cells.
