"""Audit a dated public ExoFOP export for independent nomination labels before model fitting."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd

URL="https://exofop.ipac.caltech.edu/tess/download_toi.php?sort=toi&output=csv"
ROOT=Path(__file__).resolve().parents[1]
def main(args):
    if not args.csv.is_file():
        import requests
        res=requests.get(URL,timeout=(15,150))
        res.raise_for_status()
        args.csv.write_bytes(res.content)
    rows=pd.read_csv(args.csv)
    if not {"Master","Date Modified","Date TOI Alerted (UTC)","Date TOI Updated (UTC)","TOI"}<=set(rows):
        raise ValueError("Unexpected ExoFOP table")
    alerted=pd.to_datetime(rows["Date TOI Alerted (UTC)"],errors="coerce",utc=True,format="mixed")
    revised=pd.to_datetime(rows["Date TOI Updated (UTC)"],errors="coerce",utc=True,format="mixed")
    changed=pd.to_datetime(rows["Date Modified"],errors="coerce",utc=True,format="mixed")
    inventories={}
    for name in ("Kepler","Tess"):
        path=ROOT/f"data/Exoplanet_Data/catalogs/{name}.csv"
        m=pd.read_csv(path,comment="#",low_memory=False)
        inventories[name]=dict(rows=len(m),fields=[c for c in m if any(t in c.lower() for t in ("priority","follow","disp","date","alert"))],
                               sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    report=dict(source=URL,sha256=hashlib.sha256(args.csv.read_bytes()).hexdigest(),records=len(rows),
                distinct_toi=rows.TOI.nunique(),distinct_TIC=rows["TIC ID"].nunique(),
                current_master_counts={str(k):int(v) for k,v in rows.Master.value_counts(dropna=False).items()},
                dated_alerts=int(alerted.notna().sum()),parameters_updated_after_alert=int((revised.dt.date> alerted.dt.date).fillna(False).sum()),
                record_modified_after_alert=int((changed.dt.date>alerted.dt.date).fillna(False).sum()),
                local_catalogs=inventories,decision="Current TFOP priorities can be revised. Historical nomination-time measurements paired to independently dated decisions were not established for either mission. Keep the documented rubric. Do not use absence of observation as a negative.")
    args.out.write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    p.add_argument("out",type=Path)
    main(p.parse_args())
