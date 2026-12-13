"""Audit the frozen Gold cohort, including unavailable targets and cross-mission identity."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from astropy.io import fits
import numpy as np
import pandas as pd
from lightcurve_identity import attach_identity, physical_stars

from build_restored_lightcurves import DATA, ROOT, SCALARS, raw_curve, targets
from lightcurve_views import clean, phase
from restore_lightcurve_archive import flux_column


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def family(mission, product_id):
    if mission=="Kepler":
        return "Kepler-LC"
    if product_id.startswith("hlsp_qlp"):
        return "TESS-QLP"
    return "TESS-FFI" if product_id.startswith("hlsp_tess-spoc") else "TESS-2min"


def audit_fits(cache, products):
    signatures = Counter()
    for r in products.itertuples():
        path = cache / r.mission / str(r.star) / (r.id+".gz")
        with gzip.open(path,"rb") as f, fits.open(f,memmap=False) as hdus:
            h = hdus[1].header
            col = flux_column(r.id)
            unit = hdus[1].columns[col].unit or "unspecified"
            interval = h.get("TIMEDEL", hdus[0].header.get("TIMEDEL"))
            if interval is None:
                time = hdus[1].data["TIME"]
                intervals = np.diff(time[np.isfinite(time)])
                interval = np.median(intervals[intervals>0])
            key = (family(r.mission,r.id),col,unit,h["TIMEUNIT"],round(float(interval)*86400),
                   h["TIMESYS"], h["BJDREFI"])
            signatures[key] += 1
    return [dict(family=f,flux_column=c,flux_unit=u,time_unit=t,cadence_seconds=d,
                 time_system=s,bjd_origin=o,products=n) for (f,c,u,t,d,s,o),n in sorted(signatures.items())]


def depth_checks(cache, products, meta, bronze):
    tests=[]
    rng = np.random.default_rng(42)
    for fam, group in meta[meta.split.eq("train") & ~meta.split_conflict].groupby("product_family"):
        for row in group.drop_duplicates("star_id").sample(frac=1,random_state=42).itertuples():
            part=products[(products.mission==row.mission)&(products.star==row.star_id)]
            curve=raw_curve(cache,part,row.mission,row.star_id)
            eph=bronze[(bronze.mission==row.mission)&(bronze.star_id==row.star_id)]
            real=eph[["period_days","epoch_lk","duration_days"]].to_numpy()
            t=curve.time.to_numpy()
            epoch=np.nanmedian(t)+rng.uniform(0,2)
            injected=np.array([2.719,epoch,.14])
            mask=np.abs(phase(t,*injected[:2]))<=injected[2]/2
            ephemerides=np.vstack([real,injected])
            try:
                orig_t,orig_flux=clean(curve,ephemerides)
                altered=curve.copy()
                altered.loc[mask,"flux"]*=.99
                new_t,new_flux=clean(altered,ephemerides)
            except ValueError:
                continue
            both,left,right=np.intersect1d(orig_t,new_t,return_indices=True)
            inside=abs(phase(both,*injected[:2]))<=injected[2]/2
            if inside.sum()<10:
                continue
            depth=float(np.median((orig_flux[left][inside]-new_flux[right][inside])/(1+orig_flux[left][inside])))
            tests.append(dict(family=fam,mission=row.mission,star=int(row.star_id),samples=int(inside.sum()),
                              injected_fraction=.01,recovered_fraction=depth))
            if sum(x["family"]==fam for x in tests)>=3:
                break
    return tests


def training_scalers(meta):
    train = meta[meta.split.eq("train") & meta.label.ne("to_score") & ~meta.split_conflict]
    result = {}
    for col in SCALARS:
        series = pd.to_numeric(train[col], errors="coerce").dropna()
        scale = float(series.quantile(.75) - series.quantile(.25)) if len(series) else 1.
        result[col] = dict(median=float(series.median()) if len(series) else 0.,
                           iqr=scale or 1.,
                           train_observations=len(series))
    return {"training_signals": len(train), "physical_stars": train.physical_group.nunique(), "scalars": result}


def report(args):
    if args.out.exists():
        raise FileExistsError(args.out)
    bronze=targets()
    snap=args.snapshot
    snapshot=json.loads((snap/"snapshot.json").read_text())
    if any(sha(snap/k)!=v for k,v in snapshot["sha256"].items()):
        raise ValueError("Frozen manifest hash mismatch")
    coverage=pd.read_csv(snap/"coverage.csv.gz").rename(columns={"star":"star_id"})
    products=pd.read_csv(snap/"products.csv.gz")
    meta=pd.read_parquet(args.gold/"signals.parquet")
    outcomes=pd.read_parquet(args.gold/"outcomes.parquet")
    if meta.signal_id.duplicated().any() or meta.groupby(["mission","star_id"]).split.nunique().max()!=1:
        raise ValueError("Duplicate or split star")
    for row in meta.itertuples():
        if sha(args.gold/row.array)!=row.array_sha256:
            raise ValueError("Gold hash mismatch: "+row.signal_id)
    mapping, identity=physical_stars(bronze,args.identifiers)
    meta=attach_identity(meta,mapping)
    ledger=bronze[["signal_id","mission","star_id","split","label"]].merge(coverage,on=["mission","star_id"],validate="many_to_one")
    ledger=ledger.merge(outcomes[["signal_id","drop","product_family","array_sha256"]],how="left",on="signal_id",validate="one_to_one")
    ledger=ledger.merge(mapping,on="signal_id",validate="one_to_one")
    ledger["result"]=np.select([ledger.products.eq(0), ledger.verified.lt(ledger.products),
                                ledger["drop"].notna(), ledger.array_sha256.notna()],
                               ["no product","star downloads incomplete",ledger["drop"].fillna(""),"accepted"], default="unreconciled")
    if len(ledger)!=len(bronze) or ledger.result.eq("unreconciled").any():
        raise ValueError("Bronze to Gold reconciliation failed")
    headers=audit_fits(args.cache,products)
    injections=depth_checks(args.cache,products,meta,bronze)
    args.out.mkdir(parents=True)
    ledger.sort_values("signal_id").to_csv(args.out/"signal-ledger.csv.gz",index=False,lineterminator="\n",
                                          compression={"method":"gzip","mtime":0})
    (args.out/"training-scalers.json").write_text(json.dumps(training_scalers(meta),indent=2)+"\n")
    table=meta.groupby(["mission","product_family","split","label"]).size().rename("signals")
    table.to_csv(args.out/"class-balance.csv",lineterminator="\n")
    ready=dict(archive=snapshot,bronze_signals=len(bronze),gold_signals=len(meta),
               gold_stars=len(meta[["mission","star_id"]].drop_duplicates()),
               outcomes={str(k):int(v) for k,v in ledger.result.value_counts().items()},
               identity=identity,gold_signals_quarantined=int(meta.split_conflict.sum()),
               verified_arrays=len(meta),headers=headers,depth_injection_checks=injections,
               sha256={p.name:sha(p) for p in [args.identifiers,args.out/"signal-ledger.csv.gz",args.out/"class-balance.csv"]},
               training_only_tess_queue_stars=0)
    # Order incomplete positive training stars deterministically, independent of model scores.
    candidates=ledger[(ledger.mission=="TESS") & (ledger.label=="planet") & (ledger.split=="train")
                      & ~ledger.split_conflict & (ledger.result=="star downloads incomplete")]
    priority=candidates[["mission","star_id"]].drop_duplicates().sort_values("star_id")
    priority.to_csv(args.out/"training-acquisition.csv",index=False,lineterminator="\n")
    ready["training_only_tess_queue_stars"]=len(priority)
    (args.out/"readiness.json").write_text(json.dumps(ready,indent=2)+"\n")
    print(ready["outcomes"],identity, flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("cache","snapshot","gold","identifiers","out"):
        p.add_argument(name,type=Path)
    report(p.parse_args())
