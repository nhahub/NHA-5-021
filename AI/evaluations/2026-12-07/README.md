# Production-readiness review

Protocols were frozen on 7 December 2026. Verification continued through 11 December. Azure serves the public release. The staging code and local experiments are available on the contributor branch.

## Training inputs

| Gold mission | Confirmed or known planet | Labeled negative | Unresolved | Accepted signals |
|---|---:|---:|---:|---:|
| Kepler | 344 | 818 | 279 | 1,441 |
| TESS | 108 | 197 | 436 | 741 |

The historical downloader selected 1,000 stars. Of those, 940 were recovered, and 291 additional stars brought the original manifest to 1,231. Their 1,437 signals appear in Silver. This sampling decision explains most of the reduction from 17,594 Bronze signals. [Original reconciliation](../../../data/lightcurves/restoration-audit.md)

The first frozen build accepted 2,088 signals from 1,903 stars. Targeted acquisition added 128 products, completing 94 more stars. Of those, 92 contributed 94 positive TESS training signals. The expanded build contains 2,182 arrays from 1,995 stars. Of 22,456 verified products, 22,435 belong to complete stars. The remaining 21 belong to incomplete targets.

The audit rehashed both builds in full. Six conflicting signals were quarantined in each. The expanded scalers use 929 resolved training signals. The identities, labels and array hashes for 289 validation and 269 reserved-test rows match their frozen references. [Gold rebuild](lightcurves/manifest-reproduction.json) · [Saved scaler and partition audit](lightcurves/scaler-audit.json) · [Evaluation gates](gates.json)

## Decisions by task

| Task | What was measured | Decision |
|---|---|---|
| Transit classification | Expanded-cohort boosting scored 86.1% Kepler validation balanced accuracy. The paired gain over the shipped SVM was 5.77 points, with a 95% interval of +0.55 to +10.96. TESS has 104 positive training signals, one validation positive and three reserved-test positives. | Keep the deployed classifiers pending independent evaluation with adequate TESS support. [Comparisons](lightcurves.md) |
| Vegetation gain and loss | Per-date segmentation found 50.92% of reference changes on 20 city pairs versus 26.72% for production. Across three independent regions its directional F1 advantage was +2.63 points with a 95% interval of −0.45 to +8.73. Small shifts produced extra false flags. | Keep the registered production model. RGB water change stays inconclusive. [Transfer and controls](vegetation.md) |
| Follow-up priority | Most of the 8,183 observing records had been updated after nomination. The two missions lack comparable evidence at the original decision time. | Keep the transparent follow-up rubric and return reasons and missing inputs. [Label audit](priority.md) |
| Student mission | Four astronauts over 30 days need 537.6 kg baseline water under the selected reference profile. A 25% reserve brings this to 672 kg. | Report supply coverage, limiting resources and unresolved critical requirements. Flight success needs measured outcomes and calibration. [Simulator](../../studentchatbot/simulator.py) |
| Research retrieval | The serving hybrid retriever found the expected document in the top three for 12/12 answerable English and 0/12 Arabic questions. Multilingual E5 achieved 10/12 and 7/12 respectively. | Use the optional Arabic retrieval pilot. Compare generators on fixed passages when hosting becomes available. [Assistant evidence](assistant.md) |
| Paper refresh | Three bounded public-source pages yielded 17 searchable records, seven reusable excerpts and a verified Crossref correction in a separate notice lookup. | Validate hosted quotas, recovery and daily freshness on staging. [Rehearsal](paper-rehearsal.json) |
| Migration | The local PostgreSQL restore recovered newer workspace, preference and identity writes. Worker requests reached both transit classifiers and satellite inference on loopback. | Hosted identity, mail, storage, cold-start and restore checks precede traffic migration. [Staging guide](../../../pilot/README.md) · [Model smoke test](native-smoke.json) |

The image and transit smoke tests establish that requests reach the real model artifacts. Use the labeled evaluation panels for accuracy estimates.
