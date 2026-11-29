# Team branch integration — 20 November 2026

The repository owner requested merging all newer branch work into `main` and
updating all five owner branches. The integration preserves every source branch
history and contributed dataset byte. No force push, history rewrite, branch
deletion or protection change is part of this task.

## Reviewed source revisions

| Branch | Reviewed commit | New content since main |
|---|---|---|
| `fares-ahmed` | `89aeff566d2d9ee85300ac1d265a616c45b5acc5` | Kepler/TESS preparation notebooks and six CSV exports |
| `fares-hesham` | `10a464d18103c739525e5007aac57fe055a3d75c` | No new file changes; synchronization history retained |
| `hassan-gebril` | `6a9915b6abcfa6d75420acf2aa97469c4899d1a4` | Imagery preparation, audits, models, reports and tests |
| `shahd-usama` | `7f7785d5f47f10260c8f248f4223f9f66efbde4f` | Column dictionary and supplemental reference/parameter tables |
| `zeina-emad` | `7dabdc6ad525372042d255523825417849cfb88c` | Six TESS Parquet files, notebook byte-order fix and notes |

Starting main was `1e20170d4e10fc2ab13c47477a971fb986521ad4`.
All five branches combined locally without conflicts. The `.gitignore` merge
retains both the bounded TESS exceptions and exclusions for bulk imagery/weights.
The combined changes are published through the existing `hassan-gebril` branch
and a merge PR. GitHub run/PR records establish actual publication status.

## New asset checks

[Asset review](team-integration-assets-2026-11-20.json) records sizes, hashes,
row/column counts and limitations. These are structural checks, not scientific
approval. Original MAST FITS headers were not supplied or reconstructed.

- Fares Ahmed: cleaned Kepler 7,397 rows / 107 columns; cleaned TESS 6,893 rows /
  37 columns. Metadata row counts agree. All six exports parse with consistent
  row widths. Notebooks parse, excluding IPython magics, and contain no saved
  error outputs. Their processing was reviewed but not re-executed during merge.
- Zeina: all six TESS files decode with time, flux, flux error, quality and sector;
  983,509 rows / 16,450,790 bytes. IDs match TESS rows in the retained label table.
  No duplicate sector/time rows were found. There are 103,538 missing flux rows,
  with corresponding missing errors; these source values remain unchanged.
- Shahd: CSV tables parse with consistent row widths. The column dictionary has
  922 CSV rows, and its JSON also parses. Reference tables contain 51 planet,
  22 solar-system, 156 parameter and 37 source rows. `planets info.csv` is not
  UTF-8; Windows-1252 was used for inspection and source bytes were preserved.
- A scan of changed text files found no matches for the checked GitHub/AWS key
  and private-key patterns. No newly added file exceeds 50 MB. This is a bounded
  pattern scan, not a comprehensive security certification.

## Acceptance limits retained

Fares Ahmed's notebooks replace missing measurement uncertainties with zero.
TESS preparation also keeps absolute `err1`, drops `err2`, and removes symmetry
and limit flags. These operations require scientific review before use in
uncertainty-aware analysis. Row filtering and mission-specific label conventions
also need evaluation before creating training/test splits. Original catalogues
remain available; this integration does not relabel these exports as approved.

TESS source time/flux metadata and original-file lineage remain pending. The
six-star sample is not evidence of generalization. The existing coverage
manifest and project-data validator cover 200 Kepler curves, not these TESS files.
The additional TESS checks are recorded separately in the linked asset review.

Shahd's additional tables retain their contributed paths. They have not been
ingested into `AI_Data` or verified as LLM answers or mission resource advice.
Their external claims were not independently rechecked during this merge.

Hassan's [imagery report](hassan-gebril/dynamic-earthnet-preparation-2026-11-19.md)
records weak baseline accuracy, incomplete registration verification and missing
Delta reference annotations. Bulk imagery and trained weights remain local.
Assistant prompts and handoff instructions are excluded from publication.

## Combined verification

- Python discovery: 152 tests, 147 passed and five browser tests initially skipped
  because the fresh checkout lacked its generated review page. After generating
  that page from the checked-in browse images, all five browser tests passed.
- Two Node annotation-client tests passed.
- Project-data validation: all 305 historical snapshot files passed; 200 Kepler
  curves contain 12,080,728 rows. Mixed-label stars remain explicitly identified.
- Existing AI-data validation: 79 passed, zero failed. The saved historical
  validation timestamp was preserved rather than adding an unrelated change.
- Documentation structure/local links passed. New table/Parquet inspection and
  notebook syntax results are recorded above; no external collection notebook
  was executed and no models were retrained during integration.

The existing workflow brings `main` into all five owner branches after each main
push, preserving unique commits and refusing conflicts. Check its run result
and branch comparisons after the merge; workflow presence alone is not success.
All six branches reported `protected: false` during the live pre-merge check.
No repository protection or permission setting was changed by this integration.
