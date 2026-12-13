"""Compare RGB vegetation predictions with shared registration and frozen geographic references."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image

import city_round_data as data
from city_round_train import feature, fit, predict
from compare_release_vegetation import cases
from evaluate_vegetation_regions import counts, districts
from nvip_imagery.change_prediction import ChangeModelCatalog
from nvip_imagery.registration import warp

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "AI/evaluations/2026-12-07/vegetation-protocol.json"
NAMES = ["gain_precision", "gain_recall", "loss_precision", "loss_recall", "directional_f1", "localization_recall", "stable_false_flag"]


def scores(c):
    a,b,g,d,e,l,hit,changed,fp,stable = c
    return [n / den if den else None for n,den in ((a,b),(a,g),(d,e),(d,l),
            (2*(a+d),b+g+e+l),(hit,changed),(fp,stable))]


def observations(root, cache, include_regions):
    data.OUT = root
    for panel,name,a,b,truth,valid in cases(data,lambda _: ()):
        yield panel,name,a,b,truth,valid
    if include_regions:
        for region,tile,a,b,valid,truth in districts(cache,PROTOCOL):
            yield region,tile,a,b,truth,valid


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["panel"],r["arm"],r["seed"])].append(r)
    result = []
    for (panel,arm,seed), group in groups.items():
        answered = [r for r in group if r["answered"]]
        total = np.sum([r["counts"] for r in group],axis=0)
        assessed = np.sum([r["counts"] for r in answered],axis=0) if answered else np.zeros(10)
        result.append(dict(panel=panel,arm=arm,seed=seed,pairs=len(group),answered=len(answered),
                           abstention=1-len(answered)/len(group),counts=total.tolist(),
                           all_pairs=dict(zip(NAMES,scores(total))),answered_only=dict(zip(NAMES,scores(assessed))),
                           median_ms=float(np.median([r["ms"] for r in group]))))
    return result


def intervals(summary, regions):
    # Resample geographic clusters, using identical draws for all arms and seeds.
    rng = np.random.default_rng(20261207)
    draws = rng.integers(0,len(regions),(2000,len(regions)))
    def cluster(arm,seed):
        by = {r["panel"]:r["counts"] for r in summary if r["arm"]==arm and r["seed"]==seed}
        return np.asarray([by[k] for k in regions])
    def f1(a):
        num=2*(a[...,0]+a[...,3])
        den=a[...,1]+a[...,2]+a[...,4]+a[...,5]
        return np.divide(num,den,out=np.full(num.shape,np.nan),where=den>0)
    base=cluster("production",None)
    ans={}
    for arm in ("per_date","paired"):
        counts_by_seed=[cluster(arm,s) for s in data.SEEDS]
        delta=np.mean([f1(c[draws].sum(1)) for c in counts_by_seed],0)-f1(base[draws].sum(1))
        finite=delta[np.isfinite(delta)]
        point=float(np.mean([f1(c.sum(0)) for c in counts_by_seed])-f1(base.sum(0)))
        ans[arm]=dict(paired_delta=point if np.isfinite(point) else None,defined_draws=len(finite),
                      ci95=np.quantile(finite,[.025,.975]).tolist() if len(finite) else None)
    return ans


def main(args):
    cohort=args.archive/"city-cover-78"
    names=data.read(cohort/"cohorts.json")["train"]
    train=[(cohort/"train",n) for n in names]
    training_cities={data.city(n) for n in names}
    data.OUT=args.archive
    eval_cities={data.city(n) for _,n,p in data.files() if p=="real20"}
    if training_cities & eval_cities:
        raise ValueError("City overlap between fitting and evaluation")
    candidates={(arm,s):fit(train,s,True,arm=="paired") for arm in ("per_date","paired") for s in data.SEEDS}
    catalog=ChangeModelCatalog()
    model=catalog.select(catalog.default).pipeline
    rows=[]
    for panel,name,a,b,truth,valid in observations(args.archive,args.regions,not args.controls_only):
        tic=time.perf_counter()
        production,support,_,info,reason=model.run(Image.fromarray(a),Image.fromarray(b))
        base_ms=(time.perf_counter()-tic)*1000
        prediction={("production",None):(production,base_ms)}
        # The gate uses only RGB observations. Valid reference pixels enter scoring only.
        tic=time.perf_counter()
        shift=info["shift_px"]
        second=warp(b,*shift) if info["mode_used"]=="registered_predicted" and shift is not None else b
        xy=(feature(a),feature(second)) if reason is None else None
        feature_ms=(time.perf_counter()-tic)*1000
        for (arm,seed),estimator in candidates.items():
            tic=time.perf_counter()
            bits=predict(estimator,*xy,arm=="paired") if xy is not None else np.zeros_like(truth)
            # Conservative shared-pipeline latency includes the current model execution for registration.
            prediction[arm,seed]=(bits,base_ms+feature_ms+(time.perf_counter()-tic)*1000)
        for (arm,seed),(bits,ms) in prediction.items():
            c=counts(bits,truth,valid,support)
            rows.append(dict(panel=panel,arm=arm,seed=seed,item=name,answered=reason is None,reason=reason,
                             ms=ms,counts=c["gain"]+c["loss"]+c["localization"]+c["stable"]))
    summary=summarize(rows)
    regions=[r["id"] for r in data.read(PROTOCOL)["areas"]]
    output=dict(protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),training_cities=len(training_cities),
                training_tiles=len(names),seeds=list(data.SEEDS),metrics=summary,regional_intervals=None,
                controls_note="A localized edit has no directional ground truth. Interpret its answered count only.")
    if not args.controls_only:
        output["regional_intervals"]=intervals(summary,regions)
        output["provenance"]=[data.read(args.regions/(k+".json")) for k in regions]
    args.out.write_text(json.dumps(output,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("regions",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--controls-only",action="store_true")
    main(p.parse_args())
