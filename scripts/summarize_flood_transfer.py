"""Summarize frozen flood predictions. Regions, not seeds or pixels, are replicates."""
import argparse
import json
from pathlib import Path
import numpy as np


def measures(counts):
    values = {}
    for k in ("gain", "loss"):
        tp, fp, fn = counts[k]
        for name, num, den in (("precision",tp,tp+fp),("recall",tp,tp+fn),
                               ("F1",2*tp,2*tp+fp+fn),("IoU",tp,tp+fp+fn)):
            values[f"{k}_{name}"] = num/den if den else None
    for k in ("dry","water"):
        fp,total = counts[k]
        values[f"stable_{k}_false_flag"] = fp/total if total else None
    return values


def summarize(rows):
    events = sorted({r["event"] for r in rows if r["observed"]})
    if not events:
        raise ValueError("No valid events")
    seeds = sorted({r["seed"] for r in rows})
    by_key = {(r["seed"],r["event"]):r for r in rows}
    def draw(indices):
        statistics = []
        for seed in seeds:
            observations = [by_key[seed,events[i]]["counts"] for i in indices]
            pooled = {k:np.sum([r[k] for r in observations],axis=0) for k in observations[0]}
            statistics.append(measures(pooled))
        return {k:float(np.mean([r[k] for r in statistics])) if all(r[k] is not None for r in statistics)
                else None for k in statistics[0]}
    rng = np.random.default_rng(20261206)
    indices, repeats = np.unique(np.sort(rng.integers(len(events),size=(2000,len(events))),axis=1),
                                 axis=0, return_counts=True)
    distribution = [draw(index) for index in indices]
    result = {}
    for k,point in draw(range(len(events))).items():
        defined = [(r[k],n) for r,n in zip(distribution,repeats) if r[k] is not None]
        samples = [v for v,n in defined for _ in range(n)]
        result[k] = dict(estimate=point, ci95=np.quantile(samples,[.025,.975]).tolist() if samples else None,
                         defined_draws=len(samples))
    return dict(eligible_events=events,metrics=result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("result",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("output",type=Path)
    args = p.parse_args()
    rows=json.loads(args.result.read_bytes())["results"]
    report={s:summarize([r for r in rows if r["head"]==s]) for s in sorted({r["head"] for r in rows})}
    report["inputs"]=[json.loads(f.read_bytes()) for f in sorted(args.cache.glob("*.json"))]
    report["units"]="Fractions. Paired geographic bootstrap, seed 20261206; point estimates averaged over three fitted seeds. No jointly valid transition in either scored event. Undefined denominators stay null."
    args.output.write_bytes((json.dumps(report,indent=2,allow_nan=False)+"\n").encode())
