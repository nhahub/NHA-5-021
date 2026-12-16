# What the satellite and assistant scores mean

Development results from 15 December 2026. The live health check reported commit 6a44d27 and only Vegetation change in the satellite model list. No release weights, database permissions or public routes changed.

## Vegetation

The production comparison is a **local replay** of production weights. Reused development cities, GPU seeds 41–43, the same registration and abstention logic and the same ten validation pairs were used throughout. The per-date networks share the valid footprint. Non-overlap is replaced with identical pixels before convolution and excluded from output. Unsupported reference changes count as misses. All ten real pairs were answered. All ten shifted controls had zero flags and all ten shadow cases were withheld in every arm. Withholding alone cannot demonstrate shadow localization.

| Training set | Updates per seed | Directional F1 | Gain recall | Loss recall | Change located | Stable false flags |
|---|---:|---:|---:|---:|---:|---:|
| Production replay | — | 18.72% | 8.83% | 24.82% | 19.17% | 8.90% |
| Per-date, 48 pairs | 144 | 39.10% | 24.27% | 48.52% | 40.02% | 6.68% |
| Per-date, 137 pairs | 144 | 42.62% | 28.08% | 52.05% | 43.99% | 6.34% |
| Per-date, 137 pairs | 432 | 42.19% | 30.20% | 52.24% | 44.82% | 7.04% |

[Per-city counts and intervals](coverage.json). Each seed pools counts before calculating metrics. The 137-pair run at eight epochs and the 48-pair run at 24 epochs each used 144 optimizer updates. The final minibatch is smaller with 137 pairs. Both collections cover the same 48 training cities. Exact image hashes and city IDs were checked for training/validation overlap. The expansion improved mean F1 by 3.53 percentage points over the earlier experimental model. The paired 95% interval was +1.94 to +5.34 points from 2,000 city resamples with seed 20261215 and matched model seeds. This interval reflects city sampling conditional on the three fits. One of the three seeds regressed. The two expanded runs are within the historical 1.63-point tie band. Prefer the shorter fit for independent evaluation because it generated fewer false flags.

**Where it fails.** Only 68,256 of 655,360 cells changed. Always predicting unchanged would score 89.58% pixel accuracy and zero directional F1. F1 requires both a correct location and direction. Localization counts a gain called loss as found. In the shorter expanded run, 55.36% of all flagged cells pooled across seeds were stable. The 6.34% in the table uses all stable cells as its denominator. Scattered false alarms are therefore quite visible.

63,738 of 68,256 changes (93.38%) were within a two-cell square neighborhood of a vegetation boundary in either reference mask. The shorter expanded model located 40.09% there and 98.93% of the 4,518 interior changes. Near-edge cells accounted for 99.87% of misses. Only 282 missed cells per seed fell outside supported coverage. This identifies a boundary problem, without attributing all errors to registration. Sparse thin changes, mixed pixels, annotation accuracy and lighting need separate review. The image grid is 256 by 256. Two cells do not represent a fixed number of meters across sources.

The independent six-region evaluation still requires [blinded labels](vegetation-expansion.json), registration checks and deployment cost measurements. Preserve current production weights and keep RGB water inconclusive.

## Buildings

The local [Landsat-SCD benchmark](../../../docs/research/hassan-gebril/imagery-training-data-2026-11-19.md) labels building **area transitions**, without individual building footprints. IDs 2 and 4 are gains, 6 and 7 are losses. All other labels mean no annotated building transition, possibly a different change. No counts of intact buildings, demolitions or construction sites can be inferred. The imagery comes from one region in Xinjiang. It lacks calibrated bands, verified cloud masks and exact georeferencing.

The archived ten-class model had 77.09% overall pixel accuracy. Collapsing the saved 567-pair validation confusion matrix yields only 34.30% gain recall and 0.009% loss recall (66 of 721,122 pixels). Its training pixels included 3,366,521 gains and 527,466 losses after masking. This imbalance is one plausible contributor. The following separate replay used the same deterministic sample of 36 validation pairs across three spatial groups for all arms, preserving the original 32-pixel margin.

| Development method | Gain recall | Loss recall | False flags on cells without building change |
|---|---:|---:|---:|
| Archived model | 35.69% | 0.005% | 2.23% |
| Reverse-time gain as loss, cancel conflicting gains | 26.29% | 2.58% | 2.62% |
| Dedicated U-Net from scratch | 2.72% | 0.00% | 2.22% |
| Dedicated U-Net with frozen spatial encoder | 34.17% | 2.29% | 2.78% |

[Archived and reversed predictions](building.json) · [From scratch](building-fit.json) · [Transfer](building-transfer.json). The archived model and initialization used a checkpoint selected on validation, so this is exploratory. New fits used 108 training pairs across three disjoint groups, no shared date hashes, seeds 41–43, 480 steps, 96-cell crops, temporal reversal and a weighted cross-entropy plus change Dice objective. The transfer experiment also changed width, optimizer rate, class weights and control sampling, so this does not isolate the effect of pretraining. See the scripts for exact settings. The archived model flagged 1.43% on raw two-cell shifts of unchanged scenes. Transfer averaged 1.12% on those controls. No building branch meets a defensible release standard. Prioritize independent high-resolution, two-date building footprints with confirmed removals before offering an overlay.

## Research assistance

[Retrieval replay](paper-support.json) on the previously inspected 14 answerable and six unsupported questions per language. A hit requires the annotated passage and supporting phrase in the first three retrieved excerpts. This is retrieval coverage. It cannot establish a correct generated answer.

| Arabic development method | Correct document | Correct passage | Supporting excerpt |
|---|---:|---:|---:|
| Original E5 windows | 12/14 | 10/14 | 7/14 |
| Context-weighted ranking | 12/14 | 9/14 | 6/14 |
| Raw and normalized queries | 12/14 | 11/14 | 7/14 |
| Adjacent windows only | 12/14 | 10/14 | 10/14 |
| Both query forms and adjacent windows | 12/14 | 11/14 | 11/14 |

The pilot averages original and normalized E5 scores and expands the selected excerpt with contiguous neighbors from the same passage, at most 160 words per citation. The expanded text must occur in the source after whitespace normalization. Three additional hits came from showing more context alone. The combined method used 4,765 words across the 14 result sets compared with 2,606 originally. All six unsupported Arabic prompts still produced candidates in every arm. These are sources only. The combined pilot is disabled by default. To test it locally set NVIP_MULTILINGUAL_INDEX to the verified E5 cache and NVIP_ARABIC_CONTEXT_PILOT=1. Unset the switch for rollback. Live feed matches keep precedence. The comparison used the frozen collection with no live override. English E5 variants reached 12/14 versus the existing English hybrid's [13/14](../2026-12-11/research-retrieval/README.md). Keep the native English retriever.

The private n8n feed resumed the deferred Crossref notice scan at 19:21 Cairo time. PostgreSQL confirmed four current checkpoints through December 14 UTC, 23 metadata records, 21 distinct searchable papers, 10 eligible abstracts and 26 indexed excerpts with zero duplicate citation IDs. This computer and Docker must be running. The local feed has no Azure connection. A first local evidence request failed and a repeat completed. The reason for the initial failure is unconfirmed.

[English generation replay](generation-feed.json). The local feed provided candidate excerpts for 12 of 20 questions. Replaying the same questions with and without those candidates changed zero answer hashes and zero citation IDs. Both arms answered 14/14 answerable questions, cited the annotated supporting phrase and passage for 11/14, and abstained on 6/6 unsupported questions. Twelve answers were source excerpts. Two were generated sentences that matched the evidence. An answer being returned does not establish correctness. This panel predates the new papers and does not measure new-topic coverage. The generator weights are unchanged. Monthly retriever training still requires reviewed examples.

## Reproduce

Run from the repository root with the existing imagery, ONNX and tokenizer dependencies. ARCHIVE contains city-cover-78. LANDSAT is the original local archive checkout containing the preserved Landsat training inputs and output/landsat-scd-spatial/best-model.pt. OUT is outside Git. Use the pinned multilingual E5 cache and the original generator base files. The paired generation check requires the private feed settings described in [automation](../../../automation/README.md). New harvests may change that comparison.

~~~sh
export CUBLAS_WORKSPACE_CONFIG=:4096:8
python scripts/diagnose_vegetation_coverage.py "$ARCHIVE/city-cover-78" "$OUT/coverage.json"
python scripts/diagnose_building_transitions.py "$LANDSAT" "$OUT/building.json" --allow-unverified-quality
python scripts/train_building_development.py "$LANDSAT" "$OUT/building-fit.json" --allow-unverified-quality
python scripts/train_building_development.py "$LANDSAT" "$OUT/building-transfer.json" --allow-unverified-quality --transfer
python scripts/diagnose_paper_support.py "$CACHE" "$OUT/paper-support.json"
python scripts/replay_generation_feed.py "$BASE" "$OUT/generation-feed.json"
python -m unittest tests.test_development_diagnosis tests.test_vegetation_development tests.test_research_multilingual tests.test_arabic_context tests.test_role_guide tests.test_paper_feed tests.test_research_rag
~~~
