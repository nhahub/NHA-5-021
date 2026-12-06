"""Score RGB references on the same windows as the calibrated water experiment."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from city_round_data import ROOT
from city_round_water import classes, semantic_session
from evaluate_prithvi_floods import changes, count
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.yolo_pairs import paired_grid
from summarize_flood_transfer import summarize


def evaluate(cache, prithvi, output):
    if output.exists():
        raise FileExistsError(output)
    rows = json.loads(prithvi.read_bytes())["results"]
    seeds = sorted({r["seed"] for r in rows})
    events = sorted({r["event"] for r in rows})
    v2 = onnx_session(ROOT/"AI/models/rgb-change-v2/change-sentinel-v2/model.onnx")
    head = semantic_session()
    meta = []
    for event in events:
        path = cache/(event+".npz")
        record = json.loads(path.with_suffix(".json").read_bytes())
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["array_sha256"]:
            raise ValueError("Source checksum mismatch")
        meta.append(record)
        with np.load(path) as d:
            a,b=Image.fromarray(d["rgb0"]),Image.fromarray(d["rgb1"])
            truth=np.stack([d["water0"],d["water1"]])
            valid=d["valid0"] & d["valid1"]
        bits=v2.run(["bits"],{"images":paired_grid(a,b,512)[0]})[0]
        grid,obs,_=paired_grid(a,b,256)
        cover=classes(head,*grid.transpose(0,2,3,1))
        for name,pred in [("rgb_v2",(bits >> 2) & 3),("rgb_date",changes(cover==2))]:
            pred=np.where(obs,pred,0).astype("uint8")
            pred=np.asarray(Image.fromarray(pred).resize((224,224),Image.Resampling.NEAREST))
            for seed in seeds:
                rows.append(dict(seed=seed,event=event,head=name,counts=count(pred,truth,valid),observed=int(valid.sum())))
    arms=sorted({r["head"] for r in rows})
    available=[event for event in events if any(r["observed"] for r in rows if r["event"]==event)]
    if not available:
        raise ValueError("No jointly usable test cell")
    scores={}
    ix=np.random.default_rng(20261206).integers(len(available),size=(2000,len(available)))
    for arm in arms:
        observations=[r for r in rows if r["head"]==arm]
        totals={(r["seed"],r["event"]):np.add(r["counts"]["gain"],r["counts"]["loss"]) for r in observations}
        matrix=np.asarray([[totals[s,e] for e in available] for s in seeds])
        def f1(x):
            den=2*x[...,0]+x[...,1]+x[...,2]
            return np.divide(2*x[...,0],den,out=np.full(den.shape,np.nan),where=den>0).mean(axis=0)
        scores[arm]=float(f1(matrix.sum(1))),f1(matrix[:,ix].sum(2))
    report={}
    for arm,(point,boot) in scores.items():
        result=summarize([r for r in rows if r["head"]==arm])
        result["directional_F1"]=point if np.isfinite(point) else None
        for ref in ["rgb_v2","rgb_date"]:
            delta=boot-scores[ref][1]
            defined=delta[np.isfinite(delta)]
            result[ref+"_paired_delta_ci95"]=(np.quantile(defined,[.025,.975]).tolist() if len(defined) else None)
        report[arm]=result
    out=dict(summary=report,selection=json.loads((cache/"selection.txt").read_bytes()),sources=meta,results=rows)
    output.write_bytes((json.dumps(out,indent=2,allow_nan=False)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("cache","prithvi","output"):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    evaluate(a.cache,a.prithvi,a.output)
