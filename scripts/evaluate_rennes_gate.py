"""Compare frozen Rennes evidence and the same per-date head with a revised gate."""
import json
import sys
from collections import Counter
from pathlib import Path
import numpy as np

from city_round_data import E, OUT, SEEDS, read, files, counts, metrics
from city_round_holdout import holdout_cases
from city_round_train import fit, predict, feature
from nvip_imagery.registration import estimate, warp
from robust_city_gate import revise


def aggregate(rows, name):
    answered = [r for r in rows if not r["arms"][name]["reason"]]
    def score(selected):
        if not selected:
            return None
        scored = [metrics([r["arms"][name]["counts"][i] for r in selected]) for i in range(3)]
        return {key:float(np.mean([s[key] for s in scored])) if all(s[key] is not None for s in scored) else None for key in scored[0]}
    return dict(pairs=len(rows),answered=len(answered),abstention=1-len(answered)/len(rows),
                all_pairs=score(rows),answered_only=score(answered))


def main(out):
    frozen = {r["city"]:r for r in read(E/"city-round-enriched-frozen.json")}
    previous = {r["tile"]:r["counts"] for r in read(E/"city-round-enriched.json")["rows"]}
    source = OUT/"city-cover-78"
    training = [(source/"train",n) for n in read(source/"cohorts.json")["train"]]
    training.extend((f,n) for f,n,_ in files())
    models = [fit(training,s,True,False) for s in SEEDS]
    rows = []
    for n,a,b,truth,valid in holdout_cases("enriched"):
        observed = np.ones_like(valid)
        info = estimate(a,b,observed)
        why = frozen[n]["reason"]
        rec = revise(a,b,observed,info,why)
        arms = {k:dict(reason=(None if k=="v2" else why),counts=previous[n][k]) for k in ["v2","v3.1","E2-aug"]}
        if rec["reason"]==why and rec["shift"]==info["shift_px"]:
            new_counts = previous[n]["E2-aug"]
        elif rec["reason"]:
            new_counts = [counts(np.zeros_like(truth[valid]),truth[valid],np.zeros_like(valid[valid]))]*3
        else:
            dx,dy = rec["shift"]
            moved = warp(b,dx,dy)
            support = warp(observed.astype("float32"),dx,dy) >= .999
            if np.hypot(dx,dy)<.20:
                moved,support=b,observed
            fa,fb = feature(a),feature(moved)
            new_counts = [counts(predict(m,fa,fb,False)[valid],truth[valid],support[valid]) for m in models]
        arms["fixed"] = dict(reason=rec["reason"],counts=new_counts)
        # Oracle masking is diagnostic only; no model or gate receives these labels.
        oracle = estimate(a,b,valid & (truth==0))
        rows.append(dict(tile=n,changed_fraction=float((truth[valid]!=0).mean()),old_geometry=info,
                         stable_only_geometry=oracle,decision=rec,arms=arms))
    bins = {}
    for low,hi in [(-1,0),(0,.05),(.05,.20),(.20,1)]:
        subset = [r for r in rows if low<r["changed_fraction"]<=hi]
        if subset:
            bins[f"({low},{hi}]"]={k:aggregate(subset,k) for k in rows[0]["arms"]}
    report=dict(region="Rennes (previously evaluated)",seeds=list(SEEDS),units="percentage points for scores; abstention as fraction",
                summary={k:aggregate(rows,k) for k in rows[0]["arms"]},change_strata=bins,rows=rows)
    out.write_bytes((json.dumps(report,indent=2,allow_nan=False)+"\n").encode())
    print(report["summary"])


if __name__=="__main__":
    main(Path(sys.argv[1]))
