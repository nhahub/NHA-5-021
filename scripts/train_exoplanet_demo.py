"""Train paired exoplanet signal classifiers and build the traceable priority catalog."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score,
                             confusion_matrix, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.transit import numeric_features, transit_image, visual_features
from AI.inference import Classifier, research_priority

DATA = ROOT / "data"
OUT = ROOT / "AI/models"
SEED = 42


def write_json(path, value):
    path.write_text(json.dumps(value, allow_nan=False, separators=(",", ":"))+"\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(y, margin):
    predicted = margin >= 0
    binary = len(np.unique(y)) == 2
    return {"n":len(y),"positives":int(y.sum()),"accuracy":float(accuracy_score(y,predicted)),
            "balanced_accuracy":float(balanced_accuracy_score(y,predicted)) if binary else None,
            "average_precision":float(average_precision_score(y,margin)) if binary else None,
            "roc_auc":float(roc_auc_score(y,margin)) if binary else None,
            "precision":float(precision_score(y,predicted,zero_division=0)),
            "recall":float(recall_score(y,predicted,zero_division=0)),
            "confusion_matrix":confusion_matrix(y,predicted,labels=[0,1]).tolist()}


def train_classifier(name, rows, x, partitions):
    y=(rows.label=="planet").astype(int).to_numpy()
    groups=rows.split_group.to_numpy()
    split=np.array([partitions[g] for g in groups])
    train,val,test=[np.where(split==s)[0] for s in ("train","validation","test")]
    assert all(len(np.unique(y[i]))==2 for i in (train,val,test))
    for a,b in ((train,val),(train,test),(val,test)):
        assert set(groups[a]).isdisjoint(groups[b])
    # Selection uses validation, then evaluates the fixed winner on test.
    candidates={"logistic":LogisticRegression(C=1,class_weight="balanced",max_iter=2000,random_state=SEED),
                "rbf_svm":SVC(C=2,gamma="scale",class_weight="balanced",random_state=SEED)}
    scores={}
    trained={}
    for kind, estimator in candidates.items():
        model=make_pipeline(StandardScaler(),estimator)
        model.fit(x[train],y[train])
        scores[kind]=evaluate(y[val], model.decision_function(x[val]))
        trained[kind]=model
    winner=max(scores,key=lambda k:scores[k]["average_precision"])
    model=trained[winner]
    scaler,estimator=model.steps[0][1],model.steps[1][1]
    params={"kind":winner,"mean":scaler.mean_.tolist(),"scale":scaler.scale_.tolist(),
            "intercept":float(estimator.intercept_[0])}
    if winner=="logistic":
        params["coef"]=estimator.coef_[0].tolist()
    else:
        params.update(support=estimator.support_vectors_.tolist(),dual_coef=estimator.dual_coef_[0].tolist(),
                      gamma=float(estimator._gamma))
    path=OUT/f"{name}.json"
    write_json(path,params)
    # Inference parity is checked against the serialized implementation after manifest creation.
    margin=model.decision_function(x[test])
    per_mission={}
    for mission in ("Kepler","TESS"):
        idx=np.where(rows.iloc[test].mission.to_numpy()==mission)[0]
        if len(idx):
            per_mission[mission]=evaluate(y[test][idx],margin[idx])
    detail={"method":winner,"sha256":sha(path),"bytes":path.stat().st_size,
            "partitions":{kind:{"signals":len(idx),"stars":len(set(groups[idx])),"positives":int(y[idx].sum())}
                          for kind,idx in zip(("train","validation","test"),(train,val,test))},
            "validation":scores,"test":evaluate(y[test],margin),"test_by_mission":per_mission}
    return detail, x[test], margin, test


def finite_positive(value):
    try:
        v=float(value)
        return v if np.isfinite(v) and v>0 else None
    except (ValueError,TypeError):
        return None


def build_priority_catalog():
    catalog=DATA/"Exoplanet_Data/catalogs"
    k=pd.read_csv(catalog/"Kepler.csv",comment="#",low_memory=False)
    t=pd.read_csv(catalog/"Tess.csv",comment="#",low_memory=False)
    # Fares Hesham/Ahmed's cleaned planet catalog provides additional confirmed-planet
    # context only when its catalog name matches exactly.
    planets=pd.read_csv(DATA/"Exoplanet_Data/Cleaned/Planets/Planets_Cleaned.csv",low_memory=False)
    planets["normalized_name"]=planets.pl_name.str.strip().str.casefold()
    names=planets.drop_duplicates("normalized_name",keep=False).set_index("normalized_name")
    result=[]
    for mission,frame,fields,eligible in (
            ("Kepler",k,("kepoi_name","koi_disposition","koi_prad","koi_insol","koi_depth","koi_kepmag","koi_period","koi_duration"),{"CONFIRMED","CANDIDATE"}),
            ("TESS",t,("toi","tfopwg_disp","pl_rade","pl_insol","pl_trandep","st_tmag","pl_orbper","pl_trandurh"),{"KP","CP","PC","APC"})):
        for _,row in frame.iterrows():
            key,status,radius,flux,depth,mag,period,duration=(row[f] for f in fields)
            if status not in eligible:
                continue
            radius,flux,depth,period,duration=map(finite_positive,(radius,flux,depth,period,duration))
            mag=float(mag) if pd.notna(mag) and np.isfinite(float(mag)) else None
            key=str(key) if mission=="Kepler" else f"TOI-{float(key):.2f}"
            context=None
            if mission=="Kepler" and pd.notna(row.kepler_name) and row.kepler_name.strip().casefold() in names.index:
                known=names.loc[row.kepler_name.strip().casefold()]
                context={"planet_name":str(row.kepler_name),"source":"supplied cleaned confirmed-planet catalog",
                         "distance_pc":finite_positive(known.sy_dist),"mass_earth":finite_positive(known.pl_bmasse)}
            entry={"id":key,"mission":mission,"disposition":status,"planet_radius":radius,
                   "insolation":flux,"depth_ppm":depth,"magnitude":mag,"period_days":period,"duration_hr":duration,
                   "confirmed_planet_context":context}
            entry.update(research_priority(mission,radius,flux,depth,mag))
            result.append(entry)
    write_json(OUT/"priority_catalog.json",result)
    return {"entries":len(result),"by_mission":{m:sum(r["mission"]==m for r in result) for m in ("Kepler","TESS")},
            "high":sum(r["priority"]=="high priority" for r in result),
            "low":sum(r["priority"]=="low priority" for r in result),
            "insufficient":sum(r["priority"]=="insufficient evidence" for r in result),
            "exact_confirmed_name_matches":sum(r["confirmed_planet_context"] is not None for r in result),
            "threshold_sensitivity":{str(threshold):sum(r["priority"]!="insufficient evidence" and r["score"]>=threshold
                                                    for r in result) for threshold in (50,60,70)},
            "sha256":sha(OUT/"priority_catalog.json")}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    target_path=DATA/"lightcurves/bronze/targets.parquet"
    target=pd.read_parquet(target_path)
    rows=target[target.label.isin(["planet","not_planet"])].copy()
    assert not rows.signal_id.duplicated().any()
    groups=rows.split_group.drop_duplicates().to_numpy()
    first=GroupShuffleSplit(n_splits=1,test_size=.4,random_state=SEED)
    train,rest=next(first.split(groups,groups=groups))
    second=GroupShuffleSplit(n_splits=1,test_size=.5,random_state=SEED)
    val,test=next(second.split(groups[rest],groups=groups[rest]))
    partitions={g:"train" for g in groups[train]}
    partitions.update({g:"validation" for g in groups[rest][val]})
    partitions.update({g:"test" for g in groups[rest][test]})
    print("Partition assigned:",len(partitions),flush=True)
    valid_rows=[]; features=[]
    for i,row in rows.iterrows():
        try:
            features.append(numeric_features(row.mission,row.period_days,row.duration_hr,row.depth_ppm))
            valid_rows.append(i)
        except ValueError:
            continue
    numeric=rows.loc[valid_rows].reset_index(drop=True)
    visual_rows=[]; images=[]; rejected=0
    for mission,folder,segment in (("Kepler","kepler","quarter"),("TESS","tess","sector")):
        for path in sorted((DATA/"lightcurves/legacy_sample"/folder).glob("*.parquet")):
            star_id=int(path.stem.split("_")[1])
            subset=rows[(rows.mission==mission)&(rows.star_id==star_id)]
            if subset.empty:
                continue
            curve=pd.read_parquet(path,columns=["time","flux","quality",segment])
            for _,row in subset.iterrows():
                try:
                    picture=transit_image(curve.time,curve.flux,curve.quality,curve[segment],
                                          row.period_days,row.epoch_lk,row.duration_hr)
                    visual_features(picture)
                except ValueError:
                    rejected+=1
                    continue
                visual_rows.append(row);images.append(picture)
    visual=pd.DataFrame(visual_rows).reset_index(drop=True)
    # Group all observations of a star before rendering. Also reject copied plots
    # under different identifiers if they would leak across the assigned splits.
    star_split = {}
    for row in rows.itertuples():
        split = partitions[row.split_group]
        if star_split.setdefault((row.mission, row.star_id), split) != split:
            raise ValueError(f"Star assigned to multiple partitions: {row.signal_id}")
    plot_split = {}
    for row, image in zip(visual.itertuples(), images, strict=True):
        split = partitions[row.split_group]
        pixels = hashlib.sha256(image.tobytes()).digest()
        if plot_split.setdefault(pixels, split) != split:
            raise ValueError(f"Identical plot in multiple partitions: {row.signal_id}")
    tab, tx, tm, _=train_classifier("tabular",numeric,np.stack(features),partitions)
    print("Tabular:",tab["test"],flush=True)
    vx_all=np.stack([visual_features(im) for im in images])
    vision,vx,vm,test_ids=train_classifier("visual",visual,vx_all,partitions)
    print("Visual:",vision["test"],"excluded",rejected,flush=True)
    example_dir=ROOT/"AI/static/examples";example_dir.mkdir(parents=True,exist_ok=True)
    examples=[]
    for label in ("planet","not_planet"):
        idx=next(i for i in test_ids if visual.iloc[i].label==label and visual.iloc[i].mission=="Kepler")
        name=f"{label}.png";images[idx].save(example_dir/name)
        row=visual.iloc[idx]
        examples.append({"file":name,"signal_id":row.signal_id,"reference_label":label})
    # Add a demonstrative correct negative, and retain the fixed two examples.
    i=next(i for position,i in enumerate(test_ids)
           if visual.iloc[i].label=="not_planet" and visual.iloc[i].mission=="Kepler" and vm[position]<0)
    images[i].save(example_dir/"negative_correct.png")
    examples.append({"file":"negative_correct.png","signal_id":visual.iloc[i].signal_id,
                     "reference_label":"not_planet","selection":"illustrative correctly classified negative"})
    priority=build_priority_catalog()
    manifest={"version":"nvip-exoplanet-demo-v1","seed":SEED,"source_targets_sha256":sha(target_path),
              "source_labeled_signals":len(rows),"tabular_excluded":len(rows)-len(numeric),
              "visual_rejected":rejected,"models":{"tabular":tab,"visual":vision},"priority_catalog":priority,
              "priority_policy_sha256":sha(OUT/"priority_policy.json"),
              "examples":examples}
    write_json(OUT/"manifest.json",manifest)
    for name,x,m in (("tabular",tx,tm),("visual",vx,vm)):
        loaded=Classifier(name)
        checks=np.array([loaded.score(v) for v in x])
        np.testing.assert_allclose(checks,m,atol=1e-8)
    print("Portable model scores reproduce every held-out margin.",flush=True)
    print("Priority:",priority,flush=True)


if __name__=="__main__":
    main()
