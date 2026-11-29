# Kepler / TESS Light Curves: Source, Schema and Label Notes

**Owner:** Zeina Emad
**Branch:** `zeina-emad`
**Feature:** 7 (Light Curve Analysis & Candidate Confidence Score), W1 data feasibility and label integrity
**Last updated:** 20 Nov 2026 (integration inventory update)
**Scope:** extraction only (Bronze layer). No cleaning, detrending or modelling is done here.

Items marked **TODO** were not verified yet. Everything else comes from outputs of `notebooks/lightExtract.ipynb`.

---

## 1. Sources used

| Source | What it provides | Access method | Used for |
|---|---|---|---|
| NASA Exoplanet Archive (KOI `cumulative`) | One row per Kepler signal, with a disposition label and signal features | TAP API, read with pandas | Kepler labels |
| NASA Exoplanet Archive (`q1_q17_dr25_tce`) | Kepler DR25 automatic detections, with `av_training_set` (PC / AFP / NTP / UNK) | TAP API | Downloaded and saved, **not used for labels yet** |
| NASA Exoplanet Archive (`toi`) | One row per TESS signal, with `tfopwg_disp` | TAP API | TESS labels |
| MAST (via Lightkurve) | The light curves (time, flux, quality) | `lightkurve.search_lightcurve(...).download_all()` | Raw light curves |
| ExoFOP-TESS TOI list | TOI follow-up dispositions, sectors observed and astronomer comments | CSV download | Cross-check of TESS labels (section 4). 8,151 rows, 63 columns |

Portals: <https://archive.stsci.edu/>, <https://exoplanetarchive.ipac.caltech.edu/>, <https://exofop.ipac.caltech.edu/tess/>

### Other sources considered, not used

- **Google Astronet / `exoplanet-ml` repo and Kaggle exoplanet datasets.** They are pre-processed by third parties, so the time basis, flux type and label provenance cannot be verified against the official archives. The DR25 TCE labels the Astronet repo relies on are already available directly from the Archive (`q1_q17_dr25_tce`). May be read later as a methodology reference only.

---

## 2. How to reproduce

Environment as run: Python 3.13.9, Lightkurve 2.6.0. Exact package versions are pinned in `requirements.txt`.

```bash
pip install lightkurve pyarrow
```

**Catalog tables (TAP):**

```python
import pandas as pd
from urllib.parse import quote

TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
def tap(query):
    return pd.read_csv(f"{TAP}?query={quote(query)}&format=csv")

KOI = tap("""SELECT kepid, kepoi_name, koi_disposition, koi_pdisposition, koi_score,
             koi_period, koi_duration, koi_depth, koi_model_snr,
             koi_fpflag_nt, koi_fpflag_ss, koi_fpflag_co, koi_fpflag_ec
             FROM cumulative""")
TCE = tap("""SELECT kepid, tce_plnt_num, tce_period, tce_time0bk, tce_duration,
             tce_depth, tce_model_snr, av_training_set FROM q1_q17_dr25_tce""")
TOI = tap("""SELECT toi, tid, tfopwg_disp, pl_orbper, pl_trandurh, pl_trandep, st_tmag
             FROM toi""")
```

Column and table names can change. If a query fails, run `select * from <table> where 1=0` to see the current columns.

**Kepler light curve (raw, no stitching, no normalization):**

```python
import lightkurve as lk

def get_lc_raw(star_id):
    res = lk.search_lightcurve(f"KIC {star_id}", author="Kepler", exptime=1800)
    if len(res) == 0:
        return None
    frames = []
    for lc in res.download_all():
        frames.append(pd.DataFrame({
            "time": lc.time.value, "flux": lc.flux.value, "flux_err": lc.flux_err.value,
            "quality": lc.quality, "quarter": lc.meta.get("QUARTER"),
        }))
    return pd.concat(frames, ignore_index=True)
```

**TESS light curve:**

```python
def get_tess_raw(tic):
    res = lk.search_lightcurve(f"TIC {tic}", author="SPOC", exptime=120)
    if len(res) == 0:
        return None
    frames = []
    for lc in res.download_all():
        frames.append(pd.DataFrame({
            "time": lc.time.value, "flux": lc.flux.value, "flux_err": lc.flux_err.value,
            "quality": lc.quality, "sector": lc.meta.get("SECTOR"),
        }))
    return pd.concat(frames, ignore_index=True)
```

Files are saved one per star as `data/Light_Curve_Data/kepler/Kepler_<KIC>.parquet`. The loop skips stars that already exist and, on a failed read, clears that star's Lightkurve cache folder and retries (see section 8).

---

## 3. Data dictionary (light curve files)

Kepler file columns (as confirmed on KIC 11446443):

| Column | Type | Meaning |
|---|---|---|
| `time` | float64 | Time in **BKJD** (Barycentric Kepler Julian Date = BJD - 2454833), time scale **TDB** |
| `flux` | float32 | **PDCSAP** flux (Kepler's cleaned flux), unit **electron / s**. Not normalized (values around 4e5 for the example star) |
| `flux_err` | float32 | Uncertainty on `flux`, same unit |
| `quality` | int32 | Kepler quality bit flags. 0 means no flag set |
| `quarter` | int64 | Kepler observing quarter (0 to 17) |

TESS file columns are the same, with `sector` instead of `quarter`.

- **TODO:** confirm TESS time system (expected BTJD = BJD - 2457000) and flux type (expected PDCSAP) by printing `lc.time.format`, `lc.time.scale`, `lc.meta.get("FLUX_ORIGIN")` on one TESS file. It was not checked in the notebook.
- **NaNs are kept.** The example star has 225 NaN flux values.
- Kepler mission: long-cadence data only (30 min, `exptime=1800`). TESS: 2-minute SPOC data (`exptime=120`).

### Quality mask caveat

Light curves were downloaded with Lightkurve's **default quality mask**, which drops some flagged cadences at read time. Lightkurve itself warns about this for TESS, for example "30% (5873/19412) of the cadences will be ignored due to the quality mask (quality_bitmask=17087)". The `quality` column is kept, but the most severely flagged cadences are not in the files, so the data is **raw but not every cadence is present**.

- **TODO (team decision):** keep as is, or re-download with `quality_bitmask="none"` to keep every cadence. Record the decision here.

---

## 4. Label sources and meaning

**Kepler (KOI `cumulative`, column `koi_disposition`):**

| Disposition | Meaning | Label used |
|---|---|---|
| CONFIRMED | Verified planet | 1 |
| CANDIDATE | Planet-like and passed vetting, **not confirmed** | 1 |
| FALSE POSITIVE | Ruled out as a planet (eclipsing binary, contamination, artifact, etc.) | 0 |

The `koi_fpflag_nt / ss / co / ec` columns give the reason for a false positive (not transit-like, stellar eclipse, centroid offset, ephemeris match).

**TESS (TOI, column `tfopwg_disp`):**

| Disposition | Label used |
|---|---|
| CP (confirmed planet), KP (known planet) | 1 |
| FP (false positive), FA (false alarm) | 0 |
| PC (planet candidate), APC | **excluded** (unconfirmed) |

### Label cross-checks

- **TESS: cross-checked against ExoFOP.** The Archive's `tfopwg_disp` was compared with ExoFOP's `TFOPWG Disposition`, joined on the TOI number (rounded to 2 decimals). All **8,151 of 8,151** TOIs matched, and **8,143 (99.9%)** have the same value. The 8 differences are all rows that are **not** in the label table: Archive PC vs ExoFOP APC (2), CP (2), FP (1), and Archive empty vs ExoFOP PC (3). **No label used in `labels.parquet` (CP, KP, FP, FA) conflicts with ExoFOP.** ExoFOP is slightly more recent (last modified 2 Oct 2026).
- **ExoFOP has a second column, `TESS Disposition`,** with values PC 6,354, EB 699, KP 596, CP 412, O 46, IS 23, V 20, FP 1. It looks like a separate classification (possibly the reason category, e.g. EB = eclipsing binary), but its meaning was **not verified**. It was not used.
- **Kepler: no independent cross-check.** Kepler labels come from the KOI `cumulative` table only.

**Convention note:** Kepler counts CANDIDATE as a positive but TESS excludes PC, so the two missions are handled differently. Pick one convention before modelling and state it in the model report.

A label does **not** mean "confirmed planet". CANDIDATE is unconfirmed, and a light-curve dip alone never proves a planet.

### Label counts (signal level, `labels.parquet`)

| Mission | Label 0 | Label 1 |
|---|---|---|
| Kepler | 4,839 | 4,725 |
| TESS | 1,415 | 1,421 |

Class balance is close to even in the catalogs. The 200-star Kepler sample was **deliberately balanced** (100 / 100), so it does not reflect real prevalence.

---

## 5. Sample IDs

| Role | Star | Signal | Label | Notes |
|---|---|---|---|---|
| Confirmed planet | KIC 10797460 | K00752.01 | CONFIRMED (1) | Downloaded, in the 200 sample |
| False positive | KIC 10848459 | K00754.01 | FALSE POSITIVE (0) | Downloaded. Its first download was corrupted and fixed by clearing the cache (section 8) |
| Partial coverage | KIC 9171801 | not selected | 0 | Only 7 quarters, 27,298 points, 25,890 good points |

Example used for the schema check: KIC 11446443 (15 quarters present: 0 to 7, 9 to 11, 13 to 15, 17).

---

## 6. Coverage of the 200 Kepler stars

Source: `data/Light_Curve_Data/metadata/lightcurves_raw_manifest.parquet`. "Good" = `quality == 0` and flux not NaN.

| Metric | Value |
|---|---|
| Stars downloaded | 200, 0 failed |
| Points per star | mean 60,404 (min 27,298, max 65,504) |
| Good points per star | mean 54,175 (min 25,890, max 61,181) |
| Quarters per star | mean 15.9 (min 7, max 18) |
| Time span per star | mean 1,454 days (min 1,388, max 1,470) |

About 10% of points per star are flagged or NaN on average.

---

## 7. TESS test (6 stars, labels from the TOI table)

| TIC | Label | Result |
|---|---|---|
| 182943944 | 0 | 31,522 points, 2 sectors |
| 291555748 | 0 | 48,973 points, 3 sectors |
| 140706664 | 0 | 14,146 points, 1 sector |
| 149603524 | 1 | 714,615 points, 38 sectors |
| 336732616 | 1 | 36,304 points, 2 sectors |
| 231670397 | 1 | 137,949 points, 8 sectors |

No failures and no "no data" cases in this small test. File size varies widely (about 14k to 715k points), so size and download time must be planned before scaling TESS up. One star showed the quality-mask warning (30% of cadences ignored).

---

## 8. Failed and ambiguous cases

**Truncated downloads (fixed).** On the first 200-star attempt, two Kepler stars (KIC 10848459 and KIC 10419211) failed with "Error in reading Data product". Lightkurve had cached a partially downloaded FITS file (one file reported as 458,752 bytes instead of 4,000,320). Fix: delete that star's folder under `~/.lightkurve/cache/mastDownload/Kepler/` and retry. The loop now does this automatically (up to 3 tries). If it keeps happening, the connection is cutting downloads off.

**Ambiguous labels (not fixed, must be handled downstream).** A star can have several signals with different labels. Across all Kepler stars with a disposition, **110 of 8,214 (about 1.3%)** have conflicting labels. Three are in the 200-star sample and are flagged `mixed_labels = True` in the manifest:

| Star | Signals |
|---|---|
| KIC 3832474 | K00806.01, .02, .03 CONFIRMED; .04, .05 FALSE POSITIVE |
| KIC 5897826 | K00126.01 FALSE POSITIVE; K00126.02 CANDIDATE |
| KIC 10662202 | K00750.01 CONFIRMED; .02, .03 CANDIDATE; .04 FALSE POSITIVE |

The light-curve files are per star, but labels belong to individual signals. A single star-level label for these stars would be wrong for part of the signals. The 200-star sample table kept only one label per star (first row), so **do not trust the star-level label for flagged stars**.

**Stars with no data.** None occurred in the 200 Kepler stars or the 6 TESS stars tested. Expect some at larger scale and log them as `"no data"` separately from download errors.

**TIC 140706664:** first save failed with a byte-order error (Byte-swapped arrays not supported). The download was fine. Fixed by converting columns to native byte order before saving.

---

## 9. Join keys (proposal, not yet agreed)

To be agreed with Fares Ahmed:

- **Kepler:** `kepoi_name` (signal, for example `K00806.04`) plus `kepid` (star). Join light curves on `kepid`, labels on `kepoi_name`.
- **TESS:** `toi` (signal) plus `tid` (TIC, star).
- Always keep `mission` next to the ID, because KIC and TIC numbers are different ID systems.

Signal-level labels are saved in `data/Light_Curve_Data/metadata/koi_signals.parquet` (`kepid`, `kepoi_name`, `koi_disposition`, `koi_pdisposition`, `koi_period`, `koi_depth`, `koi_duration`, `label`).

- **TODO:** test one real shared ID with Fares and record the result. Ambiguous joins must fail loudly, not silently pick one.

---

## 10. Licensing and size

- NASA archive data is public. **TODO:** copy the exact acknowledgement text required by MAST and the NASA Exoplanet Archive into the project docs. The wording was not checked here.
- The 200 Kepler files total **255,210,821 bytes**. A linear extrapolation is about 1.28 GB per 1,000 stars; this is an estimate and varies with observation coverage.
- The branch now includes **200 Kepler Parquet files (255,210,821 bytes)**,
  the coverage manifest, signal/label tables and three source catalog tables.
  This is a bounded initial sample. Six TESS examples now have shared files in
  `data/Light_Curve_Data/tess/` (983,509 rows; 16,450,790 bytes), checked during
  the [20 November integration](../team-integration-2026-11-20.md). Original MAST FITS files and
  their headers/checksums are not included; these Parquet files are extracted
  representations with Lightkurve's default quality filtering.

---

## 11. Files produced

Repository files: `notebooks/lightExtract.ipynb` (extraction notebook), `requirements.txt`,
`.gitignore`, this file, and the initial Kepler dataset below. Generic future
Parquet/FITS downloads remain ignored; the reviewed sample has narrow exceptions.

```
data/Light_Curve_Data/
  catalogs/koi.parquet, tce.parquet, toi.parquet
  metadata/labels.parquet                    # signal-level rows
  metadata/koi_signals.parquet               # keyed by kepoi_name + kepid
  metadata/lightcurves_raw_manifest.parquet  # per-star coverage + mixed_labels
  kepler/Kepler_<KIC>.parquet
  tess/TESS_<TIC>.parquet
```

## 12. Open items

- [ ] Decide quality mask (default vs `"none"`) and record it (section 3)
- [ ] Verify TESS time system and flux type (section 3)
- [ ] Agree join keys with Fares Ahmed and test a shared ID (section 9)
- [ ] Decide the TESS PC convention vs the Kepler CANDIDATE convention (section 4)
- [ ] Confirm what ExoFOP's `TESS Disposition` values mean (section 4)
- [ ] Add acknowledgement text and measure data size (section 10)
