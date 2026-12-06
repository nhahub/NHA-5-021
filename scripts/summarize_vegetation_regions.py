"""Aggregate the frozen predictions by region, using the same location draws for every arm."""
import argparse
import json
from pathlib import Path

import numpy as np
from city_round_data import SEEDS, read


def statistics(c):
    # Each direction stores exact-match hits, predicted and reference counts.
    gain,loss,loc,stable=c[...,0:3],c[...,3:6],c[...,6:8],c[...,8:10]
    def percent(n,d):
        return np.divide(100.*n,d,out=np.full(n.shape,np.nan),where=d>0)
    return np.stack([percent(2*(gain[...,0]+loss[...,0]),gain[...,1]+loss[...,1]+gain[...,2]+loss[...,2]),
                     percent(gain[...,0],gain[...,2]),percent(loss[...,0],loss[...,2]),
                     percent(loc[...,0],loc[...,1]),percent(stable[...,0],stable[...,1])],axis=-1)


def finite_mean(x):
    v=np.asarray(x)
    return float(v.mean()) if np.isfinite(v).all() else None


def summarize(directory,cache):
    geo=read(directory/"vegetation-geometry.json")
    refs={r["tile"]:r for r in geo}
    regions=sorted({r["region"] for r in geo})
    arms=("v2","v31","E2","revised","date","paired")
    scores={k:np.zeros((len(SEEDS),len(regions),10),dtype="int64") for k in arms}
    def add(arm,seed,tile,row):
        ix=regions.index(refs[tile]["region"])
        scores[arm][SEEDS.index(seed),ix]+=np.asarray(sum([row[k] for k in ("gain","loss","localization","stable")],[]))
    for row in geo:
        for arm in arms[:2]:
            for seed in SEEDS: add(arm,seed,row["tile"],row[arm])
    for filename,choices in (("trees",arms[2:4]),("satlas",arms[4:])):
        rows=read(directory/f"vegetation-{filename}.json")
        if {(r["tile"],r["seed"]) for r in rows}!={(t,s) for t in refs for s in SEEDS} or len(rows)!=len(refs)*len(SEEDS):
            raise ValueError("Incomplete or duplicated regional prediction")
        for r in rows:
            for arm in choices: add(arm,r["seed"],r["tile"],r[arm])
    ix=np.random.default_rng(20261206).integers(len(regions),size=(2000,len(regions)))
    report={}
    metrics=("directional_F1","gain_recall","loss_recall","localization","stable_false_flag")
    for arm,x in scores.items():
        draw=statistics(x[:,ix].sum(2)).mean(0)
        delta=draw-statistics(scores["v2"][:,ix].sum(2)).mean(0)
        point=statistics(x.sum(1)).mean(0)
        def ci(samples):
            ok=samples[np.isfinite(samples)]
            return np.quantile(ok,[.025,.975]).tolist() if len(ok) else None
        report[arm]={k:dict(percent=finite_mean(point[i]),ci95=ci(draw[:,i]),paired_delta_vs_v2=finite_mean(point[i]-statistics(scores["v2"].sum(1)).mean(0)[i]),
                            paired_ci95=ci(delta[:,i]),defined_draws=int(np.isfinite(delta[:,i]).sum())) for i,k in enumerate(metrics)}
    regional={}
    for i,region in enumerate(regions):
        r=[t for t in geo if t["region"]==region]
        n=scores["v2"][0,i]
        regional[region]=dict(valid=sum(t["valid"] for t in r),ref_gain=int(n[2]),ref_loss=int(n[5]),
                              stable_tiles=sum(t["v2"]["localization"][1]==0 for t in r),
                              old_answered=sum(t["baseline_reason"] is None for t in r),revised_answered=sum(t["candidate_reason"] is None for t in r),
                              scores={a:dict(zip(metrics,[finite_mean(v) for v in statistics(x[:,i]).mean(0)])) for a,x in scores.items()})
    return dict(reference="Annual map proxy; 2 geographic clusters, 9 contiguous tiles each. Conditional interval excludes undefined draws. All-pairs metrics count withheld changes as misses.",
                provenance=[read(cache/(r+".json")) for r in regions],regional=regional,overall=report)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("cache",type=Path)
    a=p.parse_args()
    (a.directory/"vegetation-regional-metrics.json").write_bytes((json.dumps(summarize(a.directory,a.cache),indent=2,allow_nan=False)+"\n").encode())
