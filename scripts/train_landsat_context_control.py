#!/usr/bin/env python3
"""Controlled forest comparison: same samples, with/without image neighbourhoods.

This isolates spatial features from the change in sampling used by the first run.
All three models are scored on identical validation pixels; test data are unused.
"""
import hashlib
import json
from pathlib import Path
import sys
import time

import joblib
import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter
import scipy
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import pixel_features, CLASSES


def read(row):
    arrays = []
    for key in ("before_path", "after_path", "label_path", "valid_mask_path"):
        with Image.open(resolve_data_path(ROOT, row[key])) as image: arrays.append(np.asarray(image).copy())
    a, b, labels, mask = arrays
    from nvip_imagery.landsat_scd import checked_pair_mask
    valid = checked_pair_mask(a, b, labels, mask)
    valid[:32] = False; valid[-32:] = False; valid[:, :32] = False; valid[:, -32:] = False
    return a, b, labels, valid


def features(a, b, valid, selected):
    base = pixel_features(a,b).reshape(-1,14)[selected]
    colors = np.concatenate((a,b),axis=2).astype(np.float32) / 255
    weight = valid.astype(np.float32)
    parts = [base]
    for window in (5,17):
        denominator = uniform_filter(weight, size=window, mode="constant").clip(1e-6)
        mean = uniform_filter(colors * weight[...,None], size=(window,window,1), mode="constant") / denominator[...,None]
        moment = uniform_filter(colors**2 * weight[...,None], size=(window,window,1), mode="constant") / denominator[...,None]
        std = np.sqrt(np.maximum(0,moment-mean**2))
        for value in (mean,std,mean[...,3:] - mean[...,:3]):
            parts.append(value.reshape(-1,value.shape[-1])[selected])
    return np.concatenate(parts,axis=1)


def metrics(cm):
    tp = np.diag(cm); union = cm.sum(0)+cm.sum(1)-tp
    iou = np.divide(tp,union,out=np.zeros(10),where=union>0)
    tc, fp, fn = cm[1:,1:].sum(),cm[0,1:].sum(),cm[1:,0].sum()
    return {"macro_iou":float(iou.mean()),
            "per_class_iou":dict(zip(CLASSES, iou.tolist())),
            "binary_change_precision":float(tc/(tc+fp)) if tc+fp else None,
            "binary_change_recall":float(tc/(tc+fn)) if tc+fn else None,
            "binary_change_iou":float(tc/(tc+fp+fn)) if tc+fp+fn else None,
            "weighted_confusion_matrix":cm.tolist()}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-unverified-quality", action="store_true")
    require_benchmark_acknowledgement(parser.parse_args().allow_unverified_quality)
    out = ROOT / "output/landsat-scd-context-control"; out.mkdir(parents=True,exist_ok=True)
    if (out/"metrics.json").exists(): raise FileExistsError("Preserve the existing experiment")
    source_bytes = Path(__file__).read_bytes()
    (out/"executed-train_landsat_context_control.py").write_bytes(source_bytes)
    index = ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl"
    audit = json.loads(index.with_name("landsat-scd-spatial-audit-v2.json").read_text())
    if audit["index_sha256"] != hashlib.sha256(index.read_bytes()).hexdigest() or audit["cross_split_verified_overlaps"]:
        raise ValueError("Resolve stale audit or verified spatial leakage first")
    rows = [json.loads(line) for line in index.read_text().splitlines()]
    train, val = [[r for r in rows if r["split"]==s] for s in ("train","validation")]
    rng = np.random.default_rng(42); xs,ys = [],[]
    started = time.monotonic()
    for i,row in enumerate(train):
        a,b,label,valid = read(row); eligible = np.flatnonzero(valid)
        chosen = rng.choice(eligible,min(512,len(eligible)),replace=False)
        xs.append(features(a,b,valid,chosen)); ys.append(label.ravel()[chosen])
        if i%200==0: print(f"Prepared context features {i+1}/{len(train)}",flush=True)
    x,y = np.concatenate(xs),np.concatenate(ys)
    config = dict(n_estimators=64,max_depth=24,min_samples_leaf=4,max_features="sqrt",n_jobs=4,random_state=42)
    models = {"uniform_pixel":RandomForestClassifier(**config), "uniform_context":RandomForestClassifier(**config)}
    for name,model in models.items():
        model.fit(x[:,:14] if name=="uniform_pixel" else x,y)
        joblib.dump(model,out/f"{name}.joblib")
        print(f"Fitted {name}",flush=True)
    # A local checkpoint produced by this project's first verified experiment.
    historical = ROOT/"output/landsat-scd-baseline/random-forest.joblib"
    if historical.exists():
        models["original_balanced_pixel"] = joblib.load(historical)
    cms = {name:np.zeros((10,10),np.float64) for name in models}
    rng = np.random.default_rng(129); points = 0
    for i,row in enumerate(val):
        a,b,label,valid=read(row); eligible=np.flatnonzero(valid)
        chosen=rng.choice(eligible,min(512,len(eligible)),replace=False)
        xx=features(a,b,valid,chosen); actual=label.ravel()[chosen]
        weights=np.full(len(chosen),len(eligible)/len(chosen)); points+=len(chosen)
        for name,model in models.items():
            pred=model.predict(xx if name=="uniform_context" else xx[:,:14])
            cms[name]+=confusion_matrix(actual,pred,labels=range(10),sample_weight=weights)
        if i%200==0: print(f"Evaluated identical pixels {i+1}/{len(val)}",flush=True)
    result={"config":config,"margin":32,"training_pairs":len(train),"training_pixels":len(y),
        "training_class_counts":np.bincount(y,minlength=10).tolist(),"validation_pairs":len(val),
        "validation_pixels_sampled":points,"test_set_evaluated":False,
        "sampling":"Uniform up to 512 pixels per pair; validation weighted by valid area; seed 129",
        "features":"14 pixel features plus valid-normalized mean/std/signed mean difference at 5x5 and 17x17",
        "index_sha256":hashlib.sha256(index.read_bytes()).hexdigest(),
        "script_sha256":hashlib.sha256(source_bytes).hexdigest(),
        "numpy":np.__version__,"scipy":scipy.__version__,"sklearn":sklearn.__version__,
        "elapsed_seconds":round(time.monotonic()-started,2),
        "models":{name:metrics(cm) for name,cm in cms.items()},
        "limitations":["Single region and seed; no independent geographic-generalization claim",
            "Original balanced model differs in both sampling and forest configuration",
            "Uniform pixel and context models share configuration and sample identities",
            "Sampled estimates cannot be directly compared to full-pixel CNN validation"]}
    (out/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({name:{k:v[k] for k in ("macro_iou","binary_change_precision","binary_change_recall")}
                      for name,v in result["models"].items()},indent=2),flush=True)


if __name__=="__main__": main()
