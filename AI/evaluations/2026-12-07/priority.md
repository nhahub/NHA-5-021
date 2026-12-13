# Evidence for candidate follow-up priority

The researcher endpoint gives an evidence-weighted score for deciding which candidates merit follow-up observation. It returns the measured contribution from each available input, its weight, missing measurements, and the evidence coverage. Existing score and bucket thresholds are preserved. Radius and irradiation describe the project's scientific preferences. Transit depth and host brightness proxy the feasibility of a follow-up. This rubric cannot estimate the chance of habitability or the probability that an observation will confirm a planet.

We audited 8,183 public TESS Objects of Interest with 7,841 distinct TICs. All rows had alert dates. On 6,443 rows parameters were updated after the alert date, and 8,175 records were modified later. The current Master priorities span levels 1–5. Associating today's values with the original nomination would expose the model to later evidence. The local Kepler tables contain dispositions and vetting dates. They do not supply a comparable set of independent nomination-time follow-up decisions. An unobserved candidate has an unknown follow-up outcome.

A learned ranking and its top-slot recall are deferred. Collect dated feature snapshots and independently dated nominations, observing slots and decisions for each mission. Evaluate on later cohorts using only information available at nomination. The selection rationale for a low-priority example must be recorded. The public audit includes source hashes, field inventories and rank counts. [Audit](followup-labels.json) · [TESS vetting documentation](https://tess.mit.edu/toi-releases/tess-exoplanet-vetter-tev-website/)

```sh
python scripts/audit_followup_priorities.py LOCAL_TOI_CSV followup-labels.json
```
