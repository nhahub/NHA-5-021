# Dashboard Builder

Open `/analytics/builder` through either Explorer or Researcher preview. Both roles use the same import, profiling, and analysis code. Explorer sees plain-language guidance. Researcher sees additional methodology.

## Preview

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open `http://localhost:5173/login`, choose a preview role, then open **Analytics & Insights → Dashboard Builder**. Choose or drop a CSV, review its schema and missing-value policy, then select **Generate dashboard**. Use **Filters**, **Manage charts**, and **Selected cohort and downloads** to refine or export the result. Open **View exact chart values** or **View displayed observations** for an accessible chart table. **Automatic** restores inference. **Clear dataset** returns to the initial state.

## CSV contract

One file with a `.csv` extension is accepted, up to **3 MiB**, **25,000 data records**, **50 columns**, **500,000 data cells**, and **8 KiB per decoded field**, including header fields. The preview shows at most **100 records**. An exceeded limit rejects the import. The worker decodes UTF-8 strictly, including an optional BOM. A small strict reader checks the CSV grammar and keeps positional values. It accepts commas, escaped double quotes, quoted line breaks, and LF or CRLF record separators, including files that mix those separators. Bare carriage returns between records, partial quoting, text after a closing quote, inconsistent widths, and blank headers are errors. Error positions name logical CSV records, with record numbering including the header and skipped blank lines.

Zero-character physical records outside quoted fields are ignored. Explicit empty records such as a comma-separated row of empty fields or a quoted empty cell are kept when their width matches. A file must contain a header and at least one data record with a nonblank cell under the default policy. Field strings preserve decoded value text, including surrounding whitespace and embedded line endings. The BOM, separating commas, and quoting syntax are CSV structure. Repeated headers preserve their names and get positional IDs such as `column-1` and `column-2`.

## Inference and quality

The worker inspects every accepted row. The order is intentional:

1. All-missing columns require review.
2. A header token such as `id`, `identifier`, `uuid`, `guid`, or `sku`, with compact values, supports an Identifier inference. Compact values are at most 128 characters and use letters, numbers, or `_.:+/-`. Integer-only columns with any leading-zero spelling or unsafe integer also infer Identifier.
3. Boolean, calendar date, zoned timestamp, and numeric inference each require all nonmissing values to match. Booleans accept only case-insensitive `true` and `false`. Dates use Gregorian `YYYY-MM-DD`. Timestamps require uppercase `T`, hours and minutes, optional seconds and up to nine fractional digits, and `Z` or a signed offset through 14:00. An unknown offset of `-00:00` requires review. Regional date strings and timezone-free datetimes require review. Numeric parsing accepts signed decimal and scientific notation with finite results. Unsafe integer results and nonzero values that underflow to zero are incompatible. Decimal interpretations otherwise use JavaScript floating-point precision. Original strings always remain available.
4. Mixed typed values and unsupported date-like or numeric-like values require review. Other text infers Categorical when values are all single-line and at most 80 characters, with distinct count at most 20 and at most the larger of 4 or half the nonmissing count. The remaining values infer Text.

Typed checks trim surrounding whitespace for interpretation. Manual overrides recompute compatibility on the same source cells. A numeric override can explicitly interpret a padded safe integer. Display labels and units are presentation metadata. They leave the values and their interpretations intact and perform no unit conversion.

Empty and whitespace-only cells are missing. Additional tokens are opt-in, one per line, with case-sensitive exact matching after trimming. Total observations equal missing + invalid + compatible + unvalidated. Invalid means a nonmissing cell incompatible with the active typed interpretation. Present values in unresolved columns count as unvalidated. Identifier, text, and categorical types retain present strings without numeric, boolean, or calendar validation. A column remains in review while its active type requires review or it has invalid cells.

Dataset percentages divide by total data cells. Column percentages divide by that column’s observation count. Completeness is the share of cells present, including present invalid cells. Distinct counts use exact nonmissing raw strings. Duplicates count repeated positional value arrays beyond the first instance using collision-safe JSON serialization. Records stay in order and duplicates remain available for later analysis.

## Statistical definitions

The worker uses the latest accepted active types and missing tokens. Numeric, Boolean, categorical, and unambiguous temporal columns participate in the corresponding analyses. Identifiers, unresolved columns, and free text are excluded from semantic analysis. Duplicate rows remain included. Missing and invalid cells are excluded only from their relevant calculation. Numeric summaries report total, valid, missing, and invalid observations with min, max, arithmetic mean, median, Q1, Q3, IQR, sample standard deviation, and sample variance. Dispersion uses Welford updates with centering and scaling and a denominator of n−1. Variance has squared units when a unit is specified. Quartiles and median interpolate at (n−1)p. Empty columns and unavailable dispersion or unrepresentable results display as Unavailable. Computations use JavaScript binary floating-point. The UI rounds for display.

Pearson correlation uses paired valid rows according to source row position. It centers and scales each paired cohort and updates covariance online. Values require at least three pairs and nonconstant variables. Diagonals follow the same rules. The table paginates all unique symmetric pairs and shows each paired count. Correlation does not establish causation.

Boolean values are canonical true or false. Categorical values use exact decoded strings. Percentages divide by all valid values in that column. The frequency summary reports distinct interpreted categories and the size of any modal tie. Named entries are sorted by frequency, then lexical order. The top 20 are shown with a separately identified bucket for the rest. Presentation may abbreviate unusually long labels or units. Original strings remain in the worker.

## Recommendations and chart specifications

Recommendations use rules and the observed data. A histogram uses the first varying numeric column in schema order, or a repeated constant if no varying column is available. Bins use at most 30 equal-width target intervals, based on ceil(log₂(n)) + 1. Indistinguishable boundaries collapse. The final interval includes its maximum. A repeated constant gets one single-value bar. All eligible values contribute to the counts.

Frequency recommendations require at least two observed categories and repetition. They favor the largest valid cohort and break ties by schema order. A scatter uses the largest eligible pair with variation in both measurements. A temporal chart uses the largest valid date/measurement pairing. A grouped comparison requires at least two groups with at least two paired observations each. It ranks groups by sample size then lexical order, shows means and medians with each group's sample size, and discloses any groups outside the 20-category cap. A quality chart shows up to 20 affected columns ordered by missing plus invalid cell count. An opposite-type categorical or Boolean chart may fill a remaining slot. Ties otherwise retain schema order. The dashboard returns at most six charts.

Chart specifications contain a family, stable positional column IDs, a recommendation reason, cohort counts, and bounded display data. Scatter and temporal plots use markers and select up to 3,000 evenly spaced positions from the ordered eligible rows, including both endpoints. Scatter uses file order. Temporal charts sort by instant and retain original strings and duplicate timestamps. Date-only ticks show calendar dates. Zoned timestamps use UTC, with chart positions at millisecond precision and finer fractions retained for ordering. Full-cohort calculations are independent of display sampling. The existing lazy-loaded Plotly basic bundle draws bar and scatter traces. Generated chart text is escaped, and exact count or displayed-observation tables are available as alternatives.

## Filters and chart management

Filter edits are drafts until **Apply filters**. Separate conditions combine with AND. Multiple selected categories or Boolean values within one condition combine with OR. Numeric and temporal ranges are inclusive, with either boundary optional. Bounds use the current strict interpretation. Dates have calendar-day semantics. Timestamps require explicit offsets, compare the same instants across offsets, and retain fractional precision through nine digits. Invalid bounds and reversed ranges are rejected. Quality conditions distinguish missing, compatible, invalid, and unvalidated observations. Category search is case-insensitive, returns 20 actual source categories per page, and uses exact case-sensitive raw-string equality after selection. Derived remainder labels are chart-only. Reset applies the full source cohort.

The worker evaluates filters against immutable source rows in original order and maintains their source row numbers. The selected cohort keeps the source schema, even when filtering changes distribution or cardinality. Its statistics, quality summaries, and preview are distinct from the original overview and preview. Cell quality shares divide by selected cells. Per-column quality divides by selected records. Category shares divide by compatible observations. Numeric pairs and grouped statistics use jointly compatible observations. A zero-match cohort shows an empty state. Duplicate records survive filtering unless their own values fail a condition.

Chart configurations contain stable chart and positional column IDs. Add, edit, remove, or reorder up to six charts with the controls in **Manage charts**. Configure compatible variables, titles up to 100 characters, one to 30 histogram bins, count or percentage frequency, and mean, median, or paired count for grouping. Data quality can show one column or up to 20 at once. Refiltering preserves chart configurations. Ineligible or empty configurations show a reason where their chart would appear. **Restore recommendations** replaces the configuration with recommendations for the current cohort. Label, title, order, and presentation changes use existing analytical data. Structural changes use the cached cohort plan when possible.

## Worker lifecycle and exports

`workerSession.js` owns the complete positional dataset, latest accepted schema and missing policy, and cached selected cohort. React receives summaries, up to 100 preview rows per cohort, paged category options, and bounded chart specifications. `workerController.js` rejects stale request IDs and terminates the worker on replacement, cancel, clear, or unmount. Reprofiling invalidates the analysis immediately. Regeneration revalidates applied filters and chart choices. Canceling a running operation clears the dataset and requires reimport. Audio uses the existing completion event after explicit import or a completed dashboard update.

- **Selected CSV** includes every selected row with original field order, repeated headers, and duplicate records. It uses UTF-8, CRLF separators, and standard quoting with doubled quotes. Output is prepared as a worker Blob, capped at 8 MiB, and gated by the current analysis revision. Zero-match cohorts disable CSV export. Formula protection prefixes an apostrophe for leading formula sigils `=`, `+`, `-`, or `@` after whitespace, and for leading control characters. Headers are treated as text. Strictly valid, nonmissing negative numeric measurements with only optional ASCII-space padding remain numeric text. The serialized CSV retains leading zeros and large integer strings. Spreadsheet applications can still coerce those strings on open.
- **PNG** captures the current rendered chart locally with its title, axes, and units. The button is disabled while the current plot is unavailable or rendering. Superseded image requests are discarded. Image output includes the displayed chart content.
- **Configuration JSON** uses `schemaVersion: 1`. It includes positional column IDs and active types, plus ordered chart families, column references, bins, frequency presentation, and grouped aggregation. The allowlist excludes original column names, filenames, filter values, titles, labels, units, rows, chart points, and statistics. Reuse may require manually mapping columns. Configuration import is deferred.

Files, file names, settings, and results are temporary browser memory. The builder makes no dataset network requests and writes no dataset state to browser storage or URLs. Explicit exports create files on the device, and temporary download URLs are revoked. Browser extensions, OS behavior, and handling of downloaded files remain outside app control. Browser-local processing does not provide an absolute data-security guarantee.

Later work can build on the separate filter, cohort, and chart configuration inputs. Scientific Analytics and its verified benchmark snapshot remain separate from user datasets.

## Analysis performance

Local Node worker measurements on Windows used synthetic inputs after import. A mixed 2,000 × 8 dataset took about 43 ms. A 10,000 × 50 all-numeric dataset took about 625 ms and returned 1,275 unique correlation pairs. A 25,000 × 20 input with a high-cardinality category and 19 numeric columns took about 550 ms. These timings include worker analysis and chart preparation. Browser rendering and perceived interaction time are separate.

Task 08E measured inclusive filtering, selected-cohort reanalysis, and full selected CSV serialization in Node workers on Windows. The 2,000 × 10 fixture selected 2,000 rows in 34 ms and prepared CSV in 21 ms. The 10,000 × 50 fixture selected 5,028 rows in 307 ms and prepared CSV in 116 ms. The 25,000 × 20 fixture selected 15,003 rows in 288 ms and prepared CSV in 249 ms. A cached histogram change took under 1 ms in these runs. Browser rendering time was not measured.

## Synthetic check

```csv
sample_id,value,good
001,0,true
002,NA,false
002,NA,false
003,,true
004,no,false
```

Initial results are **5 records**, **3 columns**, **15 cells**, **1 missing**, **0 invalid**, **93.33% completeness**, and **1 exact duplicate beyond the first**. The proposed types are Identifier, Requires review, and Boolean. Changing `value` to Numeric gives 3 invalid cells. Adding `NA` as a missing token gives 3 missing, 1 invalid, and 80.00% completeness with the same duplicate count. The source strings and order remain visible.

For an analysis check, import this separate fixture and generate a dashboard.

```csv
x,y,group,day
-2,-4,A,2024-01-03
0,0,A,2024-01-02
2,4,B,2024-01-01
2,4,B,2024-01-01
```

For `x`, expect min −2, max 2, mean 0.5, median 1, Q1 −0.5, Q3 2, IQR 2.5, sample variance 11/3, and sample SD √(11/3). Pearson r for `x` and `y` is 1 from four pairs. Groups A and B each contribute two rows. Their `x` means and medians are −1 and 2, respectively. The temporal plot keeps both January 1 records. Switch `x` to Text to clear the generated results and confirm that regeneration excludes `x` from numeric statistics.

With the original numeric interpretation restored, apply an inclusive `x` minimum of 0 and maximum of 2. Expect 3 selected rows out of 4, with `x` equal to 0, 2, and 2 in that order. Mean is 4/3, median is 2, sample variance is 4/3, and Pearson r is 1 from three pairs. Group B contributes two of the three valid group observations. The filtered CSV keeps both repeated rows.
