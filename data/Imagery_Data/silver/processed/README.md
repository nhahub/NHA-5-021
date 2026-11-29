# Prepared imagery

Versioned derived tensors, masks and reference-review tasks live here locally.
Bulk outputs are ignored. Original bytes remain under `../../bronze/raw/`.

`landsat-c2-inputs-v1/` contains six-band float32 reflectance and boolean validity
in NPZ files, plus four joint validity PNGs. Invalid tensor pixels are NaN. Use
the band order, grid and checksum in the Gold input-readiness report. These
unlabelled application-domain examples are not ready for supervised training.

Run `python scripts/prepare_imagery_inputs.py` from the repository root to rebuild
the versioned preparation and verify all local benchmark input formats.
