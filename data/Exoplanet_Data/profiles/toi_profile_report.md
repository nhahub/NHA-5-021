# TOI table profile

- File: `D:\Depi - Data Engineer\Final project\data\Tess.csv`
- Rows: 8,148
- Columns: 91

## Core columns found

- Present: toi, tid, tfopwg_disp, pl_orbper, pl_rade, st_teff, st_rad, pl_insol, pl_eqt, pl_trandep, st_dist, sectors
- **Missing from file:** none

## Version / update stamps

- `toi_created`: min 2018-08-30 14:17:58, max 2026-08-27 20:16:53, distinct 2008
- `rowupdate`: min 2021-10-29 12:59:15, max 2026-10-01 12:04:02, distinct 1113
- `release_date`: min 2026-10-01 20:29:34, max 2026-10-01 20:29:34, distinct 1

## Missingness: core fields

|             | meaning                                           |   null_count |   null_pct |
|:------------|:--------------------------------------------------|-------------:|-----------:|
| sectors     | observed TESS sectors                             |         8148 |     100    |
| st_rad      | stellar radius [Solar radii]                      |          628 |       7.71 |
| pl_rade     | planet radius [Earth radii]                       |          520 |       6.38 |
| pl_eqt      | equilibrium temperature [K]                       |          314 |       3.85 |
| st_dist     | stellar distance                                  |          223 |       2.74 |
| pl_insol    | insolation flux [Earth flux]                      |          184 |       2.26 |
| st_teff     | stellar effective temperature [K]                 |          175 |       2.15 |
| pl_orbper   | orbital period [days]                             |          112 |       1.37 |
| tfopwg_disp | TFOPWG disposition code                           |            2 |       0.02 |
| tid         | TESS Input Catalog star ID (star_id)              |            0 |       0    |
| toi         | TOI identifier (source_record_id); keep as string |            0 |       0    |
| pl_trandep  | transit depth                                     |            0 |       0    |

## Columns that are 100% null (15)

rasymerr, raerr2, raerr1, decerr1, decerr2, decsymerr, pl_eqterr1, pl_eqtsymerr, pl_eqterr2, pl_eqtlim, pl_insolerr1, pl_insolerr2, pl_insolsymerr, pl_insollim, sectors

## Missing-field patterns (numeric core fields)

- Rows with all of ['pl_orbper', 'pl_rade', 'st_teff', 'st_rad'] missing: 0
- Rows with any missing: 754

| missing fields           |   rows |
|:-------------------------|-------:|
| none                     |   7394 |
| pl_rade, st_rad          |    356 |
| pl_rade, st_teff, st_rad |    161 |
| pl_orbper                |    112 |
| st_rad                   |    108 |
| st_teff                  |     11 |
| st_teff, st_rad          |      3 |
| pl_rade                  |      3 |

## Dispositions

| tfopwg_disp   |   count | proposed_platform_status (VERIFY)   |
|:--------------|--------:|:------------------------------------|
| PC            |    4824 | candidate                           |
| FP            |    1314 | false-positive                      |
| CP            |     814 | confirmed-planet                    |
| KP            |     606 | known-planet                        |
| APC           |     488 | ambiguous-candidate                 |
| FA            |     100 | false-alarm                         |
| NULL          |       2 | unmapped / null label               |

- Codes not in the proposed mapping: none

**Rows with a null disposition (null-label test cases):**

| toi     | tid      | pl_orbper   | pl_rade    | st_teff   |
|:--------|:---------|:------------|:-----------|:----------|
| 7711.01 | 1309019  | 3.2425265   | 12.0388513 | 5749.0    |
| 7713.01 | 77287067 | 4.0764373   | 15.0649068 | 6287.0    |

## Duplicates

- Duplicate `toi` values: 0
- Fully identical rows: 0

## Star to TOI relationship (one-to-many)

- Distinct stars: 7,826
- Stars with more than one TOI: 248
- Max TOIs on one star: 5

|   tois_per_star |   n_stars |
|----------------:|----------:|
|               1 |      7578 |
|               2 |       191 |
|               3 |        43 |
|               4 |        11 |
|               5 |         3 |

- Stars whose TOIs have different dispositions: 61

## Sanity checks

- `pl_orbper`: zero=0, negative=0
- `pl_rade`: zero=0, negative=0
- `st_teff`: zero=0, negative=0
- `st_rad`: zero=0, negative=0
- `pl_insol`: zero=0, negative=0
- `pl_rade` > 25.0: 107; range 0.5525072 to 297.1117262
- `pl_orbper` > 1000.0: 21; range 0.152076 to 1837.8897313
- `pl_orbper` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- `pl_rade` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- `st_teff` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- `st_rad` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- Rows where radius relative error > 100%: 221

**Disposition vs radius > 25.0**

| tfopwg_disp   |   False |   True |
|:--------------|--------:|-------:|
| APC           |     464 |     24 |
| CP            |     814 |      0 |
| FA            |     100 |      0 |
| FP            |    1245 |     69 |
| KP            |     606 |      0 |
| NULL          |       2 |      0 |
| PC            |    4810 |     14 |

**Disposition vs period > 1000.0**

| tfopwg_disp   |   False |   True |
|:--------------|--------:|-------:|
| APC           |     486 |      2 |
| CP            |     813 |      1 |
| FA            |     100 |      0 |
| FP            |    1313 |      1 |
| KP            |     605 |      1 |
| NULL          |       2 |      0 |
| PC            |    4808 |     16 |

(In these tables, `False` includes rows where the value is null.)

## Rankable candidate subset (codes: PC, APC)

- Candidates: 5,312 ({'PC': 4824, 'APC': 488})
- Missing any of ['pl_orbper', 'pl_rade', 'st_teff', 'st_rad']: 572
- Radius > 25.0: 38
- Period > 1000.0: 18
- **Complete and unflagged: 4,686 (88.2%)**

## Sample records (complete core data, one per disposition code)

| toi     | tid       | tfopwg_disp   | pl_orbper   | pl_rade    | st_teff   | st_rad   |
|:--------|:----------|:--------------|:------------|:-----------|:----------|:---------|
| 1062.01 | 299799658 | CP            | 4.1150527   | 2.2374095  | 5394.0    | 0.89     |
| 1063.01 | 406976746 | PC            | 10.0665517  | 2.1804375  | 5552.0    | 0.791742 |
| 1065.01 | 7088246   | KP            | 2.1605155   | 12.5491935 | 5780.0    | 1.2      |
| 1070.01 | 31858844  | FP            | 2.9776152   | 26.88423   | 5740.0    | 1.28     |
| 1012.01 | 427508467 | APC           | 0.884182    | 24.8132    | 8928.0    | 2.72     |
| 1022.01 | 47384844  | FA            | 3.09574     | 3.4262     | 6084.0    | 1.41     |

**Missing-data examples:**

| toi     | tid       | tfopwg_disp   | pl_orbper   | pl_rade   | st_teff   | st_rad   |
|:--------|:----------|:--------------|:------------|:----------|:----------|:---------|
| 1003.01 | 106997505 | FP            | 2.74323     | nan       | 5388.5    | nan      |
| 1009.01 | 107782586 | PC            | 1.9600277   | nan       | 8868.7    | nan      |
| 1013.01 | 97700520  | FP            | 5.4255548   | nan       | 8868.7    | nan      |