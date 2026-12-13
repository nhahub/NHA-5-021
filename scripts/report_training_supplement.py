"""Describe new training examples and verify that validation and reserved test inputs are identical."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd

def digest(data):
    return hashlib.sha256(data).hexdigest()

def panel(frame):
    return frame[["signal_id","label","array_sha256"]].sort_values("signal_id").reset_index(drop=True)

def main(a):
    before,after=[pd.read_parquet(p/"signals.parquet") for p in (a.original,a.expanded)]
    protected={}
    for split in ("validation","test"):
        left,right=[panel(x[x.split==split]) for x in (before,after)]
        if not left.equals(right):
            raise ValueError(f"{split} membership, label or array changed")
        protected[split]=dict(signals=len(left),sha256=digest(left.to_csv(index=False,lineterminator="\n").encode()))
    joined=panel(before).merge(panel(after),on="signal_id",how="left",validate="one_to_one",suffixes=("_old","_new"))
    if not (joined.label_old.eq(joined.label_new) & joined.array_sha256_old.eq(joined.array_sha256_new)).all():
        raise ValueError("An older Gold example changed")
    added=after[~after.signal_id.isin(before.signal_id)]
    eligible=set(pd.read_csv(a.queue).star_id)
    if not (added.mission.eq("TESS") & added.split.eq("train") & added.star_id.isin(eligible)).all():
        raise ValueError("Unexpected supplement cohort")
    for r in added.itertuples():
        if digest((a.expanded/r.array).read_bytes())!=r.array_sha256: raise ValueError("Invalid supplemented array")
    cols=["signal_id","mission","star_id","label","split","product_family","array_sha256"]
    added[cols].sort_values("signal_id").to_csv(a.out/"training-supplement-signals.csv",index=False,lineterminator="\n")
    old=pd.read_csv(a.old_manifest/"products.csv.gz")
    new=pd.read_csv(a.new_manifest/"products.csv.gz")
    products=new[~new.id.isin(old.id)]
    products.to_csv(a.out/"training-supplement-products.csv.gz",index=False,lineterminator="\n",compression={"method":"gzip","mtime":0})
    report=dict(before=json.loads((a.original/"validation.json").read_bytes()),after=json.loads((a.expanded/"validation.json").read_bytes()),
                snapshot=json.loads((a.new_manifest/"snapshot.json").read_bytes()),protected=protected,
                added_positive_TESS_training=int(added.label.eq("planet").sum()),
                completed_stars_products_delta=len(products),array_checksums_verified=len(added),
                added_stars=added.star_id.nunique(),tested_predictions=False)
    (a.out/"training-supplement.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ("original","expanded","old_manifest","new_manifest","queue","out"): parser.add_argument(n,type=Path)
    main(parser.parse_args())
