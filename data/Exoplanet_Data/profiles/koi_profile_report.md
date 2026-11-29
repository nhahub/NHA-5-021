# KOI table profile

- File: `D:\Depi - Data Engineer\Final project\data\Kepler.csv`
- Rows: 9,564
- Columns: 153

## Core columns found

- Present: kepoi_name, kepid, koi_disposition, koi_pdisposition, koi_period, koi_prad, koi_steff, koi_srad, koi_insol, koi_teq, koi_model_snr, koi_num_transits, koi_score
- **Missing from file:** none

## Missingness: core fields

|                  | meaning                                  |   null_count |   null_pct |
|:-----------------|:-----------------------------------------|-------------:|-----------:|
| koi_score        | Kepler vetting score (not ML confidence) |         1510 |      15.79 |
| koi_num_transits | number of transits                       |         1142 |      11.94 |
| koi_prad         | candidate radius [Earth radii]           |          363 |       3.8  |
| koi_steff        | stellar effective temperature [K]        |          363 |       3.8  |
| koi_model_snr    | transit model SNR                        |          363 |       3.8  |
| koi_teq          | equilibrium temperature [K]              |          363 |       3.8  |
| koi_srad         | stellar radius [Solar radii]             |          363 |       3.8  |
| koi_insol        | insolation flux [Earth flux]             |          321 |       3.36 |
| koi_period       | orbital period [days]                    |            0 |       0    |
| kepoi_name       | KOI identifier (source_record_id)        |            0 |       0    |
| koi_pdisposition | pipeline disposition                     |            0 |       0    |
| koi_disposition  | archive disposition                      |            0 |       0    |
| kepid            | Kepler Input Catalog star ID (star_id)   |            0 |       0    |

## Columns that are 100% null

koi_gmag_err, koi_imag_err, koi_zmag_err, koi_rmag_err, koi_kepmag_err, koi_longp_err2, koi_sage_err2, koi_sage_err1, koi_sage, koi_sma_err1, koi_sma_err2, koi_ingress_err1, koi_ingress, koi_ingress_err2, koi_incl_err2, koi_teq_err1, koi_teq_err2, koi_incl_err1, koi_model_dof, koi_eccen_err1, koi_model_chisq, koi_longp, koi_longp_err1, koi_eccen_err2

## Dispositions

**koi_disposition**

| koi_disposition   |   count |
|:------------------|--------:|
| FALSE POSITIVE    |    4839 |
| CONFIRMED         |    2748 |
| CANDIDATE         |    1977 |

**koi_pdisposition**

| koi_pdisposition   |   count |
|:-------------------|--------:|
| FALSE POSITIVE     |    4847 |
| CANDIDATE          |    4717 |

**Cross-tab (rows: koi_disposition, cols: koi_pdisposition)**

| koi_disposition   |   CANDIDATE |   FALSE POSITIVE |
|:------------------|------------:|-----------------:|
| CANDIDATE         |        1977 |                0 |
| CONFIRMED         |        2739 |                9 |
| FALSE POSITIVE    |           1 |             4838 |

## Duplicates

- Rows sharing a `kepoi_name`: 0
- Fully identical rows: 0

## Star to KOI relationship (one-to-many)

- Distinct stars: 8,214
- Stars with more than one KOI: 938
- Max KOIs on one star: 7

|   kois_per_star |   n_stars |
|----------------:|----------:|
|               1 |      7276 |
|               2 |       661 |
|               3 |       179 |
|               4 |        68 |
|               5 |        25 |
|               6 |         3 |
|               7 |         2 |

- Stars whose KOIs have different dispositions: 327

## Sanity checks

- `koi_period`: zero=0, negative=0 (zero may mean unknown encoded as 0; investigate)
- `koi_prad`: zero=0, negative=0 (zero may mean unknown encoded as 0; investigate)
- `koi_steff`: zero=0, negative=0 (zero may mean unknown encoded as 0; investigate)
- `koi_srad`: zero=0, negative=0 (zero may mean unknown encoded as 0; investigate)
- `koi_insol`: zero=1, negative=0 (zero may mean unknown encoded as 0; investigate)
- `koi_prad` > 25.0 Earth radii: 1880
- `koi_prad` range: 0.08 to 200346.0
- `koi_period` > 1000.0 days: 8
- `koi_period` range: 0.241842544 to 129995.7784
- `koi_period` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- `koi_prad` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- `koi_steff` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)
- `koi_srad` errors: err1<0 in 0 rows, err2>0 in 0 rows (expected 0 and 0 if err1 upper / err2 lower)

## Candidate sample records (complete core data, one per disposition)

| kepoi_name   |    kepid | koi_disposition   |   koi_period |   koi_prad |   koi_steff |   koi_srad |
|:-------------|---------:|:------------------|-------------:|-----------:|------------:|-----------:|
| K00752.01    | 10797460 | CONFIRMED         |      9.48804 |       2.26 |        5455 |      0.927 |
| K00753.01    | 10811496 | CANDIDATE         |     19.8991  |      14.6  |        5853 |      0.868 |
| K00754.01    | 10848459 | FALSE POSITIVE    |      1.73695 |      33.46 |        5805 |      0.791 |

**One missing-data example:**

| kepoi_name   |   kepid | koi_disposition   |   koi_period |   koi_prad |   koi_steff |   koi_srad |
|:-------------|--------:|:------------------|-------------:|-----------:|------------:|-----------:|
| K01046.01    | 6209637 | FALSE POSITIVE    |     0.734525 |        nan |         nan |        nan |