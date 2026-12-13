# Legacy transit model membership audit

The shared Gold comparison cohort has **zero physical-star overlaps with either shipped SVM's training partition** after quarantine. Before quarantine, one Kepler validation signal matched a historical tabular training star under the cross-mission identity rules. Its signal ID differed from the training signal IDs. A separate Kepler test signal matched a star in historical tabular validation. Quarantine excluded both signals.

| Gold panel | Resolved signals before quarantine | Resolved after quarantine | Paired signals | Paired stars | Paired positives | Tabular training stars in paired panel | Visual training stars in paired panel |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Kepler validation | 236 | 235 | 226 | 206 | 63 | 0 | 0 |
| Kepler reserved test | 220 | 219 | 213 | 194 | 66 | 0 | 0 |
| TESS validation | 39 | 39 | 39 | 39 | 1 | 0 | 0 |
| TESS reserved test | 39 | 39 | 39 | 39 | 3 | 0 | 0 |

The paired cohort keeps resolved Gold signals that pass quarantine and the current tabular input checks. All 265 paired Gold validation signals and all 252 paired Gold test signals reuse their exact signal IDs from the corresponding legacy tabular evaluation partitions. The historical validation cohort contributed to selecting the shipped models. The paired Kepler panels also share nine validation and six test signal IDs with the corresponding historical visual partitions. The paired TESS panels share zero visual signal IDs. These overlaps limit any claim of independent replication of the shipped models' historical evaluation.

The tabular reconstruction recovers 6,071 training signals from 5,450 mission/star groups. The visual reconstruction recovers 160 training signals from 124 mission/star groups. Both models match every historical partition count and their serialized training scaler means and scales. The original tabular input rules allow one historical test signal now rejected by the serving check requiring transit duration to be shorter than the orbital period. [Shipped model manifest](../../../models/manifest.json) · [Audit code](../../../../scripts/audit_legacy_transit_membership.py)

The physical grouping combines catalog identifiers and sky matches within five arcseconds. A nearby source may be a different star, and a missing cross-match can leave aliases unresolved. The training-overlap result holds under the recorded grouping. The TESS paired panels have one positive in validation and three in test, and this membership audit supplies no performance evidence. [Cross-identification records](../tic-identifiers.csv) · [Promotion rules](../gates.json)

The rebuilt Gold table matches the frozen signal IDs, labels and recorded array checksums for all 289 validation and 269 reserved-test rows. The audit made zero prediction calls. [Frozen hashes](training-supplement.json) · [Array-byte verification](scaler-audit.json) · [Full membership counts and hashes](legacy-membership.json)

## Reproduce

Run from the repository root with the scientific Python environment used for Gold and the rebuilt Gold directory.

```sh
python scripts/audit_legacy_transit_membership.py "$EXPANDED_GOLD"
```
