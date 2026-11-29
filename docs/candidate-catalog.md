# Source investigation — NASA Exoplanet Archive Kepler KOI and TESS TOI candidate catalogs

Status: UNDER REVIEW (draft; items marked `TODO(Fares)` are still open)  
Owner / assigned branch: Fares Ahmed Lotfy Salem / `fares-ahmed`  
Issue / feature IDs: FA-01, FA-02 (Feature 6 Candidate Explorer, Feature 8 Research Priority)  
Investigation date / reviewer: 2026-10-18 (draft) / `TODO` (record only after an actual review)

> Numbers below come from profiling the two downloaded CSV files (`Kepler.csv`, `Tess.csv`) with `profile_koi.py` and `profile_toi.py`. Units, disposition meanings and table names marked **VERIFY** are not in the CSVs and must be checked against the archive's column definitions before this report is final. Documentation validation is not scientific validation.

## 1. Source and authority

| Item | Kepler | TESS |
|---|---|---|
| Provider | NASA Exoplanet Archive (IPAC/Caltech): https://exoplanetarchive.ipac.caltech.edu/ | same |
| Catalog / table | Kepler Objects of Interest, cumulative list (**VERIFY** name) | TESS Objects of Interest (TOI) table (**VERIFY** name) |
| Release / version | none found in the file; candidates are `koi_delivname`, `koi_vet_date` (**VERIFY** which one identifies the release) | `release_date` = 2026-10-01 20:29:34 (one value for all rows); `rowupdate` varies per row (2021-10-29 12:59:15 to 2026-10-01 12:04:02, 1,113 distinct values); `toi_created` 2018-08-30 14:17:58 to 2026-08-27 20:16:53 (2,008 distinct values) |
| Authoritative description URL | `TODO(Fares)` | `TODO(Fares)` |
| Column-definition URL | `TODO(Fares)` | `TODO(Fares)` |
| Retrieval endpoint | `TODO(Fares)` (see section 2) | `TODO(Fares)` |
| Access / license / attribution | `TODO(Fares)`: copy the archive's citation and acknowledgement text | `TODO(Fares)` |
| Credentials required | `TODO(Fares)` (state "none" only if confirmed; never include credentials) | same |
| Known restrictions | `TODO(Fares)` | `TODO(Fares)` |

Other starting points named in the brief and not used for the data here: MAST https://archive.stsci.edu/ and the Space Apps challenge page https://www.spaceappschallenge.org/2025/challenges/a-world-away-hunting-for-exoplanets-with-ai/. A MAST-side source has **not** been tested.

## 2. Actual retrieval evidence

- UTC access timestamp: `TODO(Fares)` (Kepler), `TODO(Fares)` (TESS)
- Retrieval command / script: `TODO(Fares)`. Paste the exact download URL or query and confirm it re-runs. If the archive's TAP service was used, the form is `.../TAP/sync?query=select+*+from+<table>&format=csv`; the table names are unverified.
- Environment: `TODO(Fares)`. Run `python -c "import sys, pandas; print(sys.version, pandas.__version__)"`.
- Request / filter parameters: `TODO(Fares)` (full table, no filters, if that is what was downloaded)
- Response status, failures, rate limits, retry/timeout policy, duration, bytes: `TODO(Fares)` (not measured yet)
- Files as read by the profiling scripts: `pd.read_csv(path, comment="#", low_memory=False)`; for TOI `dtype={"toi": str}` so IDs stay strings.
- Checksums: run `Get-FileHash .\data\Kepler.csv -Algorithm SHA256` and the same for `Tess.csv`; paste results below.
- Observation time versus retrieval time: the catalog rows carry transit epochs (Kepler `koi_time0bk`, TESS `pl_tranmid`), which are **not** download times. Their time systems must be confirmed from the column definitions (**VERIFY**).
- Raw assets stay out of Git. Commit this report, the scripts and a manifest (file name, row count, column count, SHA-256, retrieval time) only.

| Source record ID | Observation time + time system | Format / shape / size | Original headers / metadata | URL / checksum |
|---|---|---|---|---|
| K00752.01 (KIC 10797460) | epoch `koi_time0bk`, `TODO` time system | CSV, 9,564 rows × 153 columns, `TODO` bytes | KOI cumulative columns (`koi_*`); `#` comment header lines skipped | `TODO` |
| K00753.01 (KIC 10811496) | same | same | same | `TODO` |
| K00754.01 (KIC 10848459) | same | same | same | `TODO` |
| K01046.01 (KIC 6209637) missing-data case | same | same | same | `TODO` |
| TOI 1062.01 (TIC 299799658) | epoch `pl_tranmid`, `TODO` time system | CSV, 8,148 rows × 91 columns, `TODO` bytes | TOI columns (`pl_*`, `st_*`) | `TODO` |
| TOI 1063.01 (TIC 406976746) | same | same | same | `TODO` |
| TOI 1070.01 (TIC 31858844) | same | same | same | `TODO` |
| TOI 1009.01 (TIC 107782586) missing-data case | same | same | same | `TODO` |

Retrieved sample values (Kepler):

| `kepoi_name` | `kepid` | `koi_disposition` | `koi_period` (days) | `koi_prad` (Earth radii) | `koi_steff` (K) | `koi_srad` (Solar radii) |
|---|---|---|---|---|---|---|
| K00752.01 | 10797460 | CONFIRMED | 9.48804 | 2.26 | 5455 | 0.927 |
| K00753.01 | 10811496 | CANDIDATE | 19.8991 | 14.6 | 5853 | 0.868 |
| K00754.01 | 10848459 | FALSE POSITIVE | 1.73695 | 33.46 | 5805 | 0.791 |

K01046.01: FALSE POSITIVE, period 0.734525 days, radius, stellar temperature and stellar radius all null. K01174.01: CANDIDATE with `koi_insol` = 0.0 and `koi_teq` = 25 (anomaly; units **VERIFY**).

Retrieved sample values (TESS):

| `toi` | `tid` | `tfopwg_disp` | `pl_orbper` (days) | `pl_rade` (Earth radii) | `st_teff` (K) | `st_rad` (Solar radii) |
|---|---|---|---|---|---|---|
| 1062.01 | 299799658 | CP | 4.1150527 | 2.2374095 | 5394.0 | 0.89 |
| 1063.01 | 406976746 | PC | 10.0665517 | 2.1804375 | 5552.0 | 0.791742 |
| 1070.01 | 31858844 | FP | 2.9776152 | 26.88423 | 5740.0 | 1.28 |

Missing-data cases: TOI 1009.01 (TIC 107782586, PC, period 1.9600277, `st_teff` 8868.7, radius and stellar radius null); TOI 1003.01 (TIC 106997505, FP, period 2.74323, `st_teff` 5388.5, radius and stellar radius null).

Null-label cases (no disposition in the source): TOI 7711.01 (TIC 1309019, period 3.2425265, radius 12.0388513, `st_teff` 5749.0) and TOI 7713.01 (TIC 77287067, period 4.0764373, radius 15.0649068, `st_teff` 6287.0).

Other disposition samples: APC TOI 1012.01 (TIC 427508467, period 0.884182, radius 24.8132, `st_teff` 8928.0, `st_rad` 2.72); KP TOI 1065.01 (TIC 7088246); FA TOI 1022.01 (TIC 47384844).

No synthetic fixtures are used in this report. (The scripts were smoke-tested on tiny `SYNTHETIC TEST FIXTURE` files that are not part of the evidence.)

## 3. Data dictionary and quality

Units are expected values; all marked **VERIFY** until checked against the archive definitions.

| Source field | Meaning | Type / unit / time reference / CRS | Missing / sentinel / quality flags | Proposed platform field |
|---|---|---|---|---|
| `kepoi_name` / `toi` | candidate ID within the mission | string (TOI kept as string, never float) | 0 nulls in both | `source_record_id` |
| `kepid` / `tid` | star ID (KIC / TIC) | integer; different ID systems | 0 nulls in both | `star_id` (with `mission`) |
| (added) | mission | constant `Kepler` / `TESS` | never null | `mission` |
| `koi_disposition`, `koi_pdisposition` / `tfopwg_disp` | catalog label(s) | categorical | TESS: 2 nulls, kept null | `candidate_disposition` (raw) + mapped `platform_status` |
| `koi_period` / `pl_orbper` | orbital period | days (**VERIFY**) | Kepler 0% null; TESS 1.37% null; flag `period_above_1000d` | `orbital_period_days` |
| `koi_prad` / `pl_rade` | planet-like radius | Earth radii (**VERIFY**) | Kepler 3.80% null; TESS 6.38% null; flags `radius_above_25_earth`, `radius_uncertainty_high` | `candidate_radius_earth` |
| `koi_steff` / `st_teff` | stellar effective temperature | K (**VERIFY**) | Kepler 3.80%; TESS 2.15% null | `stellar_teff_k` |
| `koi_srad` / `st_rad` | stellar radius | Solar radii (**VERIFY**) | Kepler 3.80%; TESS 7.71% null | `stellar_radius_solar` |
| `koi_insol` / `pl_insol` | insolation (irradiation proxy) | Earth flux (**VERIFY**) | Kepler 3.36%; TESS 2.26% null; Kepler one 0.0 value (K01174.01) flagged `insolation_zero_suspect` | `insolation` |
| `koi_teq` / `pl_eqt` | equilibrium temperature | K (**VERIFY**) | Kepler 3.80%; TESS 3.85% null | `equilibrium_temp_k` |
| `koi_model_snr`, `koi_num_transits`, `koi_max_mult_ev` | observation-quality evidence | Kepler only | SNR 3.80% null; transits 11.94% null | `attributes_json` |
| `koi_score` | Kepler vetting score (not ML confidence) | Kepler only | 15.79% null overall; 30.3% of candidates | `attributes_json`, optional evidence only |
| `koi_fpflag_nt/ss/co/ec` | false-positive flags | Kepler only | `TODO` null fractions | `attributes_json` |
| `pl_trandep`, `pl_trandurh`, `st_dist`, `st_tmag`, `ctoi_alias` | extra TESS fields | `TODO` units | `pl_trandep` 0% null; `st_dist` 2.74% null | `attributes_json` |
| `release_date`, `rowupdate`, `toi_created` | TESS provenance | timestamps | none missing in profile (**VERIFY**) | `source_version`, `retrieved_at_utc` is ours |
| `koi_delivname`, `koi_vet_date`, `koi_disp_prov`, `koi_parm_prov` | Kepler provenance | `TODO` | `TODO` | `source_version`, provenance |

Record count / shape: Kepler 9,564 × 153; TESS 8,148 × 91. Duplicate keys: 0 in both (`kepoi_name`, `toi`); 0 fully identical rows in both. Processing level: archive-curated catalog tables (not raw observations). Uncertainty: both tables use `err1` (upper) and `err2` (lower); `err1` was never negative and `err2` never positive for period, radius, stellar temperature and stellar radius. TESS also has `symerr` and `lim` columns (meaning of `lim` **VERIFY**). Neither table provides uncertainty for insolation or equilibrium temperature in these files. Source selection limits: only the two tables listed were tested; no MAST source was tested.

Null-fraction highlights:

- Kepler, same 363 rows: `koi_prad`, `koi_steff`, `koi_srad`, `koi_teq`, `koi_model_snr` are all null together ("no stellar parameters" pattern).
- TESS: no row is missing all of period, radius, `st_teff`, `st_rad`, but 754 rows miss at least one, so `missing_fields` must be computed per field. Observed patterns across those four fields:

| Missing fields | Rows |
|---|---|
| none | 7,394 |
| `pl_rade`, `st_rad` | 356 |
| `pl_rade`, `st_teff`, `st_rad` | 161 |
| `pl_orbper` only | 112 |
| `st_rad` only | 108 |
| `st_teff` only | 11 |
| `st_teff`, `st_rad` | 3 |
| `pl_rade` only | 3 |

- TESS repeated `st_teff` values: 8868.7 occurs in only 2 rows (TOI 1009.01 and TOI 1013.01), so it is not a widespread default. The most frequent value is 5780.0 (42 rows; next are 6153.0, 5854.0, 5972.0 with 12 each). Among those 42 rows: `st_rad` is null in 52.4% (22 rows) and `pl_rade` in 54.8% (23 rows), against 7.71% and 6.38% across the whole table; `st_tefferr1` and `st_tefferr2` are null in 97.6% (41 of 42) of these rows against 6.17% across the whole table; dispositions are PC 19, KP 10, FP 6, APC 3, FA 3, CP 1 (22 rankable candidates, PC + APC). Several rows are different TOIs of the same star (e.g. TIC 233617847, TIC 356158613). The missing uncertainties strongly suggest 5780.0 is an assumed or fallback temperature, not a measured one, but this is **not confirmed** until the archive notes say so. Because 6.17% of all rows (about 500) lack a temperature error while only 2.15% lack a temperature, a few hundred other rows also have a temperature without an uncertainty. Measured: 328 rows have `st_teff` but a null `st_tefferr1`. 41 of them are exactly 5780.0; the next most common values occur only 4 times (5600.0, 5700.0, 3482.0) and then 2 times, so 5780.0 is the only dominant repeated value and the remaining ~287 rows look like spread-out values published without uncertainties. By disposition: PC 122, KP 120, FP 36, APC 25, CP 17, FA 8 (147 are rankable, PC + APC). Known planets are over-represented (KP 120 of 606, about 20%, against PC 122 of 4,824, about 2.5%). `TODO(Fares)`: check the archive notes on stellar-parameter sources. Proposed handling until confirmed: keep the raw value, add flag `stellar_teff_possibly_defaulted` (and a wider flag `stellar_teff_no_uncertainty`), and treat temperature as lower-quality evidence in Research Priority for those rows.
- 100% null columns, not to be carried into Silver. Kepler (24): `koi_gmag_err`, `koi_imag_err`, `koi_zmag_err`, `koi_rmag_err`, `koi_kepmag_err`, `koi_longp`, `koi_longp_err1/2`, `koi_sage`, `koi_sage_err1/2`, `koi_sma_err1/2`, `koi_ingress`, `koi_ingress_err1/2`, `koi_incl_err1/2`, `koi_teq_err1/2`, `koi_model_dof`, `koi_model_chisq`, `koi_eccen_err1/2`. TESS (15): `sectors`, `raerr1`, `raerr2`, `rasymerr`, `decerr1`, `decerr2`, `decsymerr`, `pl_eqterr1`, `pl_eqterr2`, `pl_eqtsymerr`, `pl_eqtlim`, `pl_insolerr1`, `pl_insolerr2`, `pl_insolsymerr`, `pl_insollim`.

Validity checks (unknown is never mapped to zero; raw values kept, `quality_flags` added):

| Check | Kepler | TESS |
|---|---|---|
| Zero / negative period, radius, Teff, stellar radius | none | none |
| Zero insolation | 1 row (K01174.01) | none |
| Radius above 25 Earth radii | 1,880 (FP 1,791; CANDIDATE 78; CONFIRMED 11) | 107 (FP 69; APC 24; PC 14; none in CP, KP, FA) |
| Period above 1,000 days | 8 (CANDIDATE 6; CONFIRMED 1; FP 1) | 21 (PC 16; APC 2; CP 1; FP 1; KP 1) |
| Extreme values | radius 0.08 to 200,346; period 0.2418 to 129,995.8 days | radius 0.5525 to 297.1117; period 0.1521 to 1,837.89 days |
| Radius relative error above 100% | not run | 221 rows |

## 4. Keys, joins and lineage

- **Stable source IDs:** Kepler `kepoi_name` (candidate), `kepid` (star). TESS `toi` (candidate, string), `tid` (star).
- **Platform `candidate_id` (proposal, not agreed):** source-qualified, for example `kepler:K00752.01` and `tess:TOI-101.01`. Original KOI/TOI IDs are retained in their own columns. `TODO(team)` final format.
- **One-to-many cases (measured):** Kepler 8,214 stars carry 9,564 KOIs; 938 stars have 2 to 7 KOIs; 327 stars have KOIs with different dispositions. TESS 7,826 stars carry 8,148 TOIs; 248 stars have 2 to 5 TOIs (191 / 43 / 11 / 3 stars with 2 / 3 / 4 / 5); 61 stars have TOIs with different dispositions.
- **Proposed join to Zeina's light curves (not yet agreed):** Kepler on `kepid`, TESS on `tid`, candidate-level match with `kepoi_name` / `toi`. TESS `sectors` is 100% null, so no sector-level join can be built from this catalog. A star-level light curve or prediction cannot be assumed to belong to one candidate.
- **Real matching samples:** `TODO`. Blocked until Zeina supplies the IDs her light-curve files use.
- **Ambiguous / missing joins:** stars with several candidates; candidates whose star has no light curve; TESS rows with null disposition. Test plan in section 7.
- **Bronze parents:** `Kepler.csv`, `Tess.csv` as downloaded (checksums in section 2). **Transformation version:** `TODO` (e.g. `silver-candidates-v0.1`). **Silver output:** `transit_candidates`. **Gold output:** candidate table with stable `candidate_id`.
- **Downstream owner acknowledgement:** Zeina Emad (join keys, confidence output): `TODO` pending reply. Fares Hesham (shared catalog, Gold SQL tables): `TODO`.

Questions sent to Zeina (record answers here): (1) Which ID do your light-curve files and predictions use: KIC/TIC, TCE, or KOI/TOI? (2) Are predictions per star, per sector, or per candidate signal? (3) Which light-curve products will be available, and which matches should be tested first?

## 5. Domain-specific hard gate

Gate applied: **Candidates / light curves** (imagery and knowledge/simulator gates are not applicable to this source).

- **Mission-specific IDs:** met for catalog data (section 4). Light-curve-side IDs: `TODO` (Zeina).
- **Time reference, flux definition, quality masks:** not applicable to this catalog investigation; they belong to the light-curve source owned by Zeina. Catalog epochs (`koi_time0bk`, `pl_tranmid`) have unverified time systems (**VERIFY**).
- **Disposition / label source and meaning:**
  - Kepler `koi_disposition` (CONFIRMED / CANDIDATE / FALSE POSITIVE), `koi_pdisposition` (CANDIDATE / FALSE POSITIVE). Ten rows disagree: 9 are CONFIRMED with pipeline FALSE POSITIVE, 1 is FALSE POSITIVE with pipeline CANDIDATE. Store both. `TODO(Fares)`: confirm from the archive which is the final archive label and which is the pipeline label, and `koi_disp_prov` meaning.
  - TESS `tfopwg_disp` codes (**VERIFY** meanings in the archive): PC, APC, CP, KP, FP, FA, plus 2 nulls.
  - Platform rules: keep the original label in its own column plus a separate mapped `platform_status`; never merge candidate with confirmed or known planet; no invented "confirmed" field; null label stays null and is never ranked.
- **Class balance:**

| Kepler `koi_disposition` | Rows | | TESS `tfopwg_disp` | Rows |
|---|---|---|---|---|
| FALSE POSITIVE | 4,839 | | PC | 4,824 |
| CONFIRMED | 2,748 | | FP | 1,314 |
| CANDIDATE | 1,977 | | CP | 814 |
| | | | KP | 606 |
| | | | APC | 488 |
| | | | FA | 100 |
| | | | null | 2 |

- **Proposed leakage-safe splits (proposal for Zeina and the team to confirm):** split by **star** (`kepid` / `tid`), so that all candidates of one star land in the same fold, because 938 Kepler and 248 TESS stars have several candidates and 327 Kepler and 61 TESS stars mix dispositions. Also evaluate **by mission** (train on one, test on the other) as a separate check. A time-based split needs observation times that this catalog does not provide: `TODO(Zeina)`.
- **Actual join evidence:** none yet (blocked on Zeina's IDs).

## 6. Suitability, limitations and costs

**Verdict:** both tables are suitable as the Kepler and TESS halves of the candidate catalog for Features 6 and 8, subject to the open items.

| | Kepler (`CANDIDATE`) | TESS (`PC` + `APC`) |
|---|---|---|
| Candidates | 1,977 | 5,312 |
| Missing core stellar / radius fields | 104 | 572 |
| Radius above 25 Earth radii | 78 | 38 |
| Period above 1,000 days | 6 | 18 |
| Complete and unflagged | 1,790 (90.5%) | 4,686 (88.2%) |
| No `koi_score` | 600 (30.3%) | n/a |

- **Features enabled:** searchable candidate list by mission, status, period, radius and available star properties; candidate detail with units, source, version and unknown fields; catalog-only provisional Research Priority.
- **Features unsupported:** SNR, transit count, vetting score and false-positive flags exist for Kepler only, so the same priority formula cannot run on both missions and normalization must be per mission. Insolation and equilibrium temperature carry no uncertainties in either table, so any habitability-proxy component must say so. No sector-level join for TESS.
- **Sample representativeness:** full tables, not samples; representative-record evidence in section 2.
- **Costs:** storage `TODO` bytes (CSV sizes); runtime for profiling both files `TODO` (not timed); API cost: none measured, no API used.
- **Uncertainty / access limitations:** Kepler has no version stamp in the file; units, label meanings and epochs' time systems are unverified; access behavior of the archive service was not tested.
- **Alternatives:** MAST-hosted catalogs or a second TESS source, only if the archive proves unsuitable. `TODO(Fares)` if one is investigated.
- Candidate confidence (Zeina's ML output) and follow-up priority (Feature 8) remain separate, and `koi_score` is a third, catalog-provided signal that must not be presented as either. No confirmation or habitability claim follows from a score.

## 7. Test plan and observed results

Observed (from the two profiling scripts on the real files):

| Test | Command | Result |
|---|---|---|
| Duplicates | `profile_koi.py`, `profile_toi.py` | 0 duplicate IDs in both; Kepler 0 identical rows |
| Null labels | `profile_toi.py` | 2 TESS rows with null `tfopwg_disp` |
| Conflicting labels | `profile_koi.py` | 10 Kepler rows where the two disposition columns disagree |
| Unusual radii / periods | both | see section 3 table |
| Missing core fields | both | Kepler 363 rows (same rows); TESS 754 rows (different patterns) |
| Error-column signs | both | consistent, `err1` ≥ 0 and `err2` ≤ 0 |
| Suspect values | `profile_koi.py` | K01174.01 insolation 0.0 |

Not run, with reasons:

| Test | Reason / plan |
|---|---|
| Paging and filters on the archive service | not yet attempted; `TODO(Fares)` |
| Access failure, timeouts, rate limits, retry policy | not yet attempted; needs a retrieval script against the service |
| Corrupt or truncated download | not yet attempted; checksum plus row-count check planned |
| Alternate units | no other unit variants observed in the two files; other archive tables not tested |
| Malformed data beyond nulls and outliers | not yet attempted |
| Ambiguous / missing joins against light curves | blocked on Zeina's IDs |
| Direct archive retrieval of ≥ 3 records by ID | not yet done; the records above come from the downloaded CSVs |

## 8. Decision and review

- **Proposed status:** UNDER REVIEW.
- **Evidence supporting it:** both tables profiled in full; stable non-duplicated IDs; ≈ 90% of candidate rows have complete core fields; Kepler and TESS candidate counts and class balance measured; one-to-many star relationships measured.
- **Unresolved blockers:**
  1. Official URLs, license/attribution, update timestamps, retrieval commands and checksums (sections 1 and 2).
  2. Verification of units, disposition meanings and time systems against the archive definitions.
  3. Zeina's answers on join IDs, then a real join test.
  4. Paging, filter, failure and direct-retrieval tests (section 7).
  5. Team decisions: whether `APC` is rankable, whether confirmed or known planets are ever scored, final `candidate_id` format.
- **Owner:** Fares Ahmed. **Next step:** close blockers 1 to 2, send the join proposal to Zeina, then start `FA-03` Silver/Gold candidates.
- **Human reviewer / acceptance date:** `TODO` (fill only after an actual review).
