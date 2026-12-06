# Control expectations fixed before follow-up evaluation

| Existing generator control or explicit follow-up addition | Expected behavior | Scoring criterion |
|---|---|---|
| identity | Should not flag | Answer, zero vegetation flags |
| shift (existing 2 px; additionally 0.5, 1 and 3 px) | Should not flag | Zero flags on common support or inconclusive. Report which occurred. |
| tint, dim, half_tint, gradient | Should abstain | A lighting difference alone cannot establish vegetation change |
| shadow (new smooth, spatially varying exposure) | Should abstain | Count false answers even if they have zero flags |
| local_shift, mixed | Should abstain | Partial displacement cannot justify a single translation |
| localized_edit | Should flag | Compare the union of gain/loss flags with rows [76,112), columns [73,119). Report IoU, edit-pixel recall and false positives outside. An abstention misses the whole edit. |
| real (20 TERRA-CD city pairs) | Should flag annotated changes | Score actual per-date vegetation label differences; stable cells should not flag. Coverage alone is insufficient. |

For geometric controls the unobserved translation rim is excluded. For the copied rectangle the edit mask is known, but its true ecological class direction is unknown. Use these scores to diagnose localization of appearance changes.
