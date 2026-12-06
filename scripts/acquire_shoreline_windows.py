"""Select change-enriched windows by reference alone, following shoreline-protocol.json."""
import argparse
import json
from pathlib import Path
import shutil

import numpy as np
import rasterio as rio
from affine import Affine
from rasterio.warp import reproject

from acquire_calibrated_flood_pairs import EVENTS, run


def select(source, first, later):
    original = json.loads((source / (first+".json")).read_bytes())
    box = []
    for event in (first, later):
        with rio.open(source / (event+"-label.tif")) as ref:
            box.append(ref.bounds)
    bounds = np.array(box)
    left, bottom = np.ceil(bounds[:, :2].max(axis=0)/30).astype(int)
    right, top = np.floor(bounds[:, 2:].min(axis=0)/30).astype(int)
    grid = Affine(30,0,30*left,0,-30,30*top)
    states=[]
    for event in (first,later):
        land = np.zeros((2,top-bottom,right-left),dtype="uint8")
        with rio.open(source/(event+"-label.tif")) as ref:
            reproject(rio.band(ref,[1,2]),land,dst_transform=grid,dst_crs=ref.crs)
        states.append(np.where(land[0]==1,land[1],0))
    a,b=states
    old_col,old_row=(~grid) * (original["transform"][2],original["transform"][5])
    candidates=[]
    for y in range(0,top-bottom-223,112):
        for x in range(0,right-left-223,112):
            if abs(x-round(old_col))<224 and abs(y-round(old_row))<224:
                continue
            sl=np.s_[y:y+224,x:x+224]
            gain=int(((a[sl]==1)&(b[sl]==2)).sum())
            loss=int(((a[sl]==2)&(b[sl]==1)).sum())
            if gain+loss:
                candidates.append((min(gain,loss),gain+loss,-y,-x,gain,loss))
    if not candidates:
        return {"reason":"no disjoint window containing clear reference changes"}
    _,_,ny,nx,gain,loss=max(candidates)
    center=grid*(112-nx,112-ny)
    return dict(center=list(map(float,center)),clear_gain=gain,clear_loss=loss)


def acquire(source,output):
    if source.resolve()==output.resolve():
        raise ValueError("Keep exploratory and original panels separate")
    output.mkdir(parents=True,exist_ok=True)
    selections={}
    for split,a,b in EVENTS:
        if split!="test":
            for ext in [".npz",".json"]:
                shutil.copyfile(source/(a+ext),output/(a+ext))
        else:
            selections[a]=select(source,a,b)
            if "center" in selections[a]:
                for event in (a,b):
                    shutil.copyfile(source/(event+"-label.tif"),output/(event+"-label.tif"))
    print(selections,flush=True)
    (output/"selection.txt").write_text(json.dumps(selections,indent=2))
    run(output,centers={k:v["center"] for k,v in selections.items() if "center" in v})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_MAX_RETRY="3",GDAL_HTTP_TIMEOUT="40"):
        acquire(args.source,args.output)
