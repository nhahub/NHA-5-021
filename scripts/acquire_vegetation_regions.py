"""Build the preregistered external RGB/annual-reference panels using public COG windows."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio as rio
from public_cog_ranges import SingleRaster
from affine import Affine
from pyproj import Transformer
from rasterio.windows import from_bounds, Window
from rasterio.warp import reproject, transform_bounds
from rasterio.enums import Resampling
from acquire_calibrated_flood_pairs import request, asset_url

ROOT=Path(__file__).resolve().parents[1]
PROTOCOL=ROOT/"AI/evaluations/2026-12-06/vegetation-region-protocol.json"


def search(endpoint,collection,lon,lat,start,end):
    params=dict(collections=collection,datetime=start+"T00:00:00Z/"+end+"T23:59:59Z",
                bbox=f"{lon-.0001},{lat-.0001},{lon+.0001},{lat+.0001}",limit=100)
    features=[]
    while endpoint:
        data=request(endpoint,params).json()
        features+=data["features"]
        link=next((l for l in data["links"] if l["rel"]=="next"),None)
        if link and link.get("method","GET")!="GET":raise ValueError("Unsupported STAC pagination")
        endpoint=link["href"] if link else None
        params=None
    if not features:raise ValueError(f"No item for {collection} {start} {lon},{lat}")
    return min(features,key=lambda r:(r["properties"].get("eo:cloud_cover",100),r["id"]))


def crop(item,key,bands,crs,tr,continuous):
    dest=np.zeros((len(bands),768,768),dtype=np.uint8)
    url=asset_url(item,key)
    print("Reading",item["id"],key,flush=True)
    with rio.open("window.tif",opener=SingleRaster(url)) as src:
        bounds=transform_bounds(crs,src.crs,*rio.transform.array_bounds(768,768,tr))
        win=from_bounds(*bounds,src.transform)
        win=Window(np.floor(win.col_off)-1,np.floor(win.row_off)-1,np.ceil(win.width)+3,np.ceil(win.height)+3)
        data=src.read(bands,window=win,boundless=True,fill_value=0)
        if src.dtypes[0]!="uint8":raise ValueError(f"Unexpected {key} dtype: {src.dtypes}")
        for i,a in enumerate(data):
            reproject(a,dest[i],src_transform=src.window_transform(win),src_crs=src.crs,dst_transform=tr,dst_crs=crs,
                      src_nodata=0,dst_nodata=0,resampling=Resampling.bilinear if continuous else Resampling.nearest)
    return dest


def main(cache, protocol=PROTOCOL):
    cache.mkdir(parents=True,exist_ok=True)
    for area in json.loads(protocol.read_bytes())["areas"]:
        lon,lat=area["lon"],area["lat"]
        p=cache/(area["id"]+".npz")
        if p.exists() and p.with_suffix(".json").exists():continue
        crs=f"EPSG:{(32600 if lat>0 else 32700)+int((lon+180)//6)+1}"
        x,y=Transformer.from_crs(4326,crs,always_xy=True).transform(lon,lat)
        tr=Affine(10,0,round(x/10)*10-3840,0,-10,round(y/10)*10+3840)
        data={}; items=[]
        for i,year in enumerate([2020,2023]):
            start,end=area.get("window", ("06-01","08-31") if lat<0 else ("01-01","03-31"))
            item=search("https://earth-search.aws.element84.com/v1/search","sentinel-2-l2a",lon,lat,
                        f"{year}-{start}",f"{year}-{end}")
            data[f"rgb{i}"]=crop(item,"visual",[1,2,3],crs,tr,True).transpose(1,2,0)
            scl=crop(item,"scl",[1],crs,tr,False)[0]
            items.append(item["id"])
            states=[];good=np.isin(scl,[4,5,6,7])
            for yy in [year-1,year]:
                m=search("https://planetarycomputer.microsoft.com/api/stac/v1/search","io-lulc-annual-v02",lon,lat,
                         f"{yy}-06-01",f"{yy}-06-02")
                label=crop(m,"data",[1],crs,tr,False)[0]
                items.append(m["id"])
                states.append(np.isin(label,[2,4,5,11]))
                good &= np.isin(label,[1,2,4,5,7,8,11])
            data[f"valid{i}"]=good & (states[0]==states[1])
            data[f"state{i}"]=states[1]
            print(area["id"],year,items[-3:],flush=True)
        np.savez_compressed(p,**data)
        p.with_suffix(".json").write_bytes((json.dumps(dict(area=area,items=items,transform=list(tr),crs=crs,
                     sha256=hashlib.sha256(p.read_bytes()).hexdigest()),indent=2)+"\n").encode())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cache",type=Path)
    parser.add_argument("--protocol",type=Path,default=PROTOCOL)
    args=parser.parse_args()
    with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_MAX_RETRY="3",GDAL_HTTP_TIMEOUT="40"):
        main(args.cache,args.protocol)
