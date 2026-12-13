# Kepler and TESS processed light curves

This Gold snapshot contains 2,208 phase-folded signals from 2,021 mission/star IDs. Kepler contributes 1,441 signals and TESS contributes 767. The processing pipeline evaluated 2,221 signals. Eight missed the minimum local transit coverage and five missed the global coverage threshold.

Open `signals.parquet` first. Its `array` column locates a signal's NPZ file and `array_sha256` identifies its bytes. The arrays include processed views and their bin-coverage masks. Each star directory has a `signals.json` with contributing MAST product IDs and hashes. `outcomes.parquet` records accepted and dropped signals. `validation.json` reports mission, class and coverage counts and library versions. `scalers.json` records scalers fitted on 955 eligible training signals.

For supervised learning use resolved labels, exclude `split_conflict` rows, and keep the supplied split and `physical_group` together. Six signals were quarantined for split conflicts. Unresolved targets have the label `to_score`. Sampling and product-family differences are substantial, particularly for TESS. This release supports experimentation and carries no independent performance claim.

These derived views use observations collected by NASA's Kepler and TESS missions and served by the Mikulski Archive for Space Telescopes at STScI. Data products include the TESS Science Processing Operations Center products and the MIT TESS Science Office's Quick-Look Pipeline products. NVIP performed quality filtering, normalization, transit-preserving detrending and binning. Credit the source teams in downstream work. [MAST data-use policy](https://archive.stsci.edu/publishing/data-use) · [Mission acknowledgements](https://archive.stsci.edu/publishing/mission-acknowledgements) · [QLP](https://archive.stsci.edu/hlsp/qlp) · [TESS-SPOC](https://archive.stsci.edu/hlsp/tess-spoc)

Verify the downloaded ZIP with its adjacent SHA-256 file. After extracting it, verify individual files with `sha256sum -c SHA256SUMS`. The repository contains the processing pipeline in `scripts/build_restored_lightcurves.py` and the packager in `scripts/package_lightcurve_gold.py`.
