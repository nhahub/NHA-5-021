"""Compare models on a frozen development cohort; the final test partition is never opened."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from build_restored_lightcurves import SCALARS, ROOT, targets
from lightcurve_identity import attach_identity, physical_stars

sys.path.insert(0,str(ROOT))
from AI.inference import Classifier
from AI.transit import numeric_features


def metrics(y,s,w):
    positive=s>=0
    tp=np.sum(w*y*positive)
    fp=np.sum(w*(~y)*positive)
    npos=w[y].sum()
    nneg=w[~y].sum()
    recall=tp/npos
    return [tp/(tp+fp) if tp+fp else 0., recall,
            average_precision_score(y,s,sample_weight=w), (recall+1-fp/nneg)/2]


def summarize(rows,scores,baseline):
    result={}
    for mission,idx in rows.groupby("mission").indices.items():
        y=rows.label.iloc[idx].eq("planet").to_numpy()
        groups,inv=np.unique(rows.physical_group.iloc[idx],return_inverse=True)
        if len(np.unique(y))<2:
            result[mission]={"signals":len(idx),"positives":int(y.sum()),"reason":"one class"}
            continue
        s=scores[idx]
        other=baseline[idx]
        w=np.ones(len(idx))
        point=metrics(y,s,w)
        gain=point[-1]-metrics(y,other,w)[-1]
        rng=np.random.default_rng(20261207)
        samples=[]
        for _ in range(1000):
            weight=np.bincount(rng.integers(0,len(groups),len(groups)),minlength=len(groups))[inv]
            if weight[y].sum() and weight[~y].sum():
                m=metrics(y,s,weight)
                samples.append([*m,m[-1]-metrics(y,other,weight)[-1]])
        names=["precision","recall","average_precision","balanced_accuracy","paired_balanced_gain"]
        result[mission]=dict(signals=len(idx),stars=len(groups),positives=int(y.sum()),
            valid_bootstraps=len(samples),**{k:{"value":float(v),"ci95":q.tolist()} for k,v,q in
            zip(names,[*point,gain],np.quantile(samples,[.025,.975],axis=0).T)})
    return result


def prepare(gold,identifiers,out, *, splits=("train", "validation")):
    if not splits or not set(splits).issubset({"train", "validation"}):
        raise ValueError("Only development partitions may be prepared")
    rows=pd.read_parquet(gold/"signals.parquet")
    ids,_=physical_stars(targets(),identifiers)
    rows=attach_identity(rows,ids)
    rows=rows[rows.split.isin(splits) & rows.label.ne("to_score") & ~rows.split_conflict].sort_values("signal_id")
    return prepare_rows(gold, rows, out)


def prepare_rows(gold, rows, out):
    """Extract the same development features for explicitly selected Gold rows."""
    if not rows.split.isin(["train", "validation"]).all() or rows.split_conflict.any():
        raise ValueError("Only non-quarantined development signals may be prepared")
    data=[]; global_views=[]; local_views=[]; manifest=[]
    for r in rows.itertuples():
        try:
            tab=numeric_features(r.mission,r.period_days,r.duration_hr,r.depth_ppm)
        except ValueError:
            continue
        path=gold/r.array
        if hashlib.sha256(path.read_bytes()).hexdigest()!=r.array_sha256:
            raise ValueError("Array integrity failure: "+r.signal_id)
        with np.load(path,allow_pickle=False) as arr:
            features=list(tab)+[getattr(r,c) for c in SCALARS[3:]]
            for key in ("global","local","odd","even","secondary"):
                a=np.clip(arr[key],-15,15)
                observed=arr[key+"_observed"]
                middle=len(a)//2
                width=max(1,round(len(a)*min(.08,r.duration_hr/(24*r.period_days)/2))) if key=="global" else max(1,len(a)//12)
                distance=np.abs(np.arange(len(a))-middle)
                core=a[observed & (distance<=width)]
                side=a[observed & (distance>2*width)]
                contrast=np.median(side)-np.median(core) if len(core) and len(side) else np.nan
                features.extend([float(observed.mean()),contrast])
                if key in ("global","local"):
                    (global_views if key=="global" else local_views).append(np.stack([a,observed]))
            data.append(features)
            manifest.append([r.signal_id,r.mission,r.physical_group,r.split,r.label,r.array_sha256])
    meta=pd.DataFrame(manifest,columns=["signal_id","mission","physical_group","split","label","array_sha256"])
    meta.to_csv(out/"development.csv",index=False,lineterminator="\n")
    np.savez_compressed(out/"reference-panel.npz",**{"global":np.array(global_views,dtype="float32"),
        "local":np.array(local_views,dtype="float32"),"labels":meta.label.eq("planet").to_numpy(),
        "split":meta.split.to_numpy(dtype=str),"ids":meta.signal_id.to_numpy(dtype=str)})
    return meta,np.array(data,dtype=float)


def run(args):
    args.out.mkdir(parents=True,exist_ok=True)
    meta,x=prepare(args.gold,args.identifiers,args.out)
    train=meta.split.eq("train").to_numpy()
    val=~train
    m=meta[val].reset_index(drop=True)
    baseline_model=Classifier("tabular")
    start=time.perf_counter()
    baseline=np.array([baseline_model.score(row[:5]) for row in x[val]])
    prediction_ms=(time.perf_counter()-start)*1000/len(m)
    results={"shipped_catalog_svm":{"validation":summarize(m,baseline,baseline),"ms_per_signal":prediction_ms}}
    pred_table={"signal_id":m.signal_id,"shipped_catalog_svm":baseline}
    y=meta.label.eq("planet").to_numpy()
    folds=list(StratifiedGroupKFold(3,shuffle=True,random_state=41).split(x[train],y[train],meta.physical_group[train]))
    for key, features, model, grid in [
        ("logistic_catalog",x[:,:5],LogisticRegression(class_weight="balanced",max_iter=3000),{"logisticregression__C":[.1,1,10]}),
        ("logistic_shapes",x,LogisticRegression(class_weight="balanced",max_iter=3000),{"logisticregression__C":[.1,1,10]}),
        ("pca_logistic_shapes",x,LogisticRegression(class_weight="balanced",max_iter=3000),{"pca__n_components":[.90,.99],"logisticregression__C":[.1,1,10]}),
        ("boosted_shapes",x,HistGradientBoostingClassifier(class_weight="balanced",random_state=42,early_stopping=False),
         {"histgradientboostingclassifier__max_leaf_nodes":[7,15],"histgradientboostingclassifier__max_iter":[60,120]})
    ]:
        steps=[SimpleImputer(strategy="median",add_indicator=True,keep_empty_features=True),StandardScaler()]
        if key.startswith("pca"): steps.append(PCA(svd_solver="full"))
        pipeline=GridSearchCV(make_pipeline(*steps,model),grid,cv=folds,scoring="average_precision",error_score="raise")
        start=time.perf_counter()
        pipeline.fit(features[train],y[train])
        fit_seconds=time.perf_counter()-start
        start=time.perf_counter()
        scores=pipeline.decision_function(features[val])
        prediction_ms=(time.perf_counter()-start)*1000/len(m)
        pred_table[key]=scores
        results[key]=dict(validation=summarize(m,scores,baseline),params=pipeline.best_params_,
                          training_seconds=fit_seconds,batch_ms_per_signal=prediction_ms)
    pd.DataFrame(pred_table).to_csv(args.out/"validation-predictions.csv",index=False)
    report={"cohort_sha256":hashlib.sha256((args.out/"development.csv").read_bytes()).hexdigest(),
            "selection_partition":"validation","train":int(train.sum()),"validation":int(val.sum()),"results":results}
    args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


def append_cnn(args):
    m=pd.read_csv(args.out/"development.csv").query("split=='validation'").reset_index(drop=True)
    pred=pd.read_csv(args.out/"validation-predictions.csv")
    if not m.signal_id.equals(pred.signal_id):
        raise ValueError("Development panel order changed")
    report=json.loads(args.report.read_text())
    for seed in [41,42,43]:
        with np.load(args.out/f"cnn-validation-{seed}.npz",allow_pickle=False) as f:
            if not np.array_equal(m.signal_id.to_numpy(),f["ids"]):
                raise ValueError("CNN panel order changed")
            report["results"][f"cnn_seed_{seed}"]=dict(epoch=int(f["epoch"]),device=str(f["device"]),
                validation=summarize(m,f["logits"],pred.shipped_catalog_svm.to_numpy()))
    args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ["gold","identifiers","out","report"]: p.add_argument(name,type=Path)
    p.add_argument("--append-cnn",action="store_true")
    args=p.parse_args()
    (append_cnn if args.append_cnn else run)(args)
