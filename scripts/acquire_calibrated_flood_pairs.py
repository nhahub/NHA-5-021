"""Acquire same-calendar-day calibrated optical windows and independent flood references.

Fit/validation/test allocations are by flood event, before inspecting the labels.
Reference products are WorldFloods v2 (CC BY-NC 4.0), research use only.
"""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import time
import urllib.parse
from functools import lru_cache

import numpy as np
import pandas as pd
import rasterio as rio
from affine import Affine
from pyproj import Transformer
import requests
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.windows import from_bounds

REV="1f3faa2989e69930ac31d5c0a79fd224461123f8"
BASE=f"https://huggingface.co/datasets/isp-uv-es/WorldFloodsv2/resolve/{REV}/"
EVENTS=[
 ("training","EMSR280_01MALUNG_DEL_MONIT03_v1","EMSR280_01MALUNG_DEL_MONIT04_v1"),
 ("validation","EMSR444_AOI03_FEP_PRODUCT","EMSR444_AOI03_DEL_PRODUCT"),
 ("test","EMSR427_AOI03_DEL_PRODUCT","EMSR427_AOI03_DEL_MONIT01"),
 ("test","EMSR347_07ZOMBA_DEL_v2","EMSR347_07ZOMBA_DEL_MONIT01_v1"),
 ("test","EMSR446_AOI01_DEL_MONIT04","EMSR446_AOI01_DEL_MONIT05")]
BANDS=["blue","green","red","nir08","swir16","swir22"]
HLS=["B02","B03","B04","B8A","B11","B12","Fmask"]


def request(url,params=None):
    for attempt in range(4):
        try:
            r=requests.get(url,params=params,timeout=(12,60))
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt==3: raise
            retry=r.headers.get("Retry-After", "") if "r" in locals() else ""
            time.sleep(max(2**attempt,int(retry) if retry.isdigit() else 0))


def scene(day,lon,lat):
    params={"datetime":day+"T00:00:00Z/"+day+"T23:59:59Z","bbox":f"{lon-.001},{lat-.001},{lon+.001},{lat+.001}","limit":10}
    options=[("https://planetarycomputer.microsoft.com/api/stac/v1/search","hls2-s30"),
             ("https://earth-search.aws.element84.com/v1/search","sentinel-2-l2a")]
    for endpoint, collection in options:
        items=request(endpoint,dict(collections=collection,**params)).json()["features"]
        keys=HLS if collection=="hls2-s30" else BANDS+["scl"]
        items=[s for s in items if all(k in s["assets"] for k in keys)]
        if items:
            return min(items,key=lambda s:(s["properties"].get("eo:cloud_cover",100),s["id"])), keys
    raise ValueError("No calibrated image at the footprint on "+day)


@lru_cache(maxsize=8)
def public_token(account, container):
    return request(f"https://planetarycomputer.microsoft.com/api/sas/v1/token/{account}/{container}").json()["token"]


def asset_url(item,key):
    href=item["assets"][key]["href"]
    if ".blob.core.windows.net/" in href:
        u=urllib.parse.urlsplit(href)
        account=u.netloc.split(".")[0]; container=u.path.split("/")[1]
        token=public_token(account,container)
        return href+"?"+token
    if href.startswith("s3://"):
        u=urllib.parse.urlsplit(href)
        return "https://"+u.netloc+".s3.amazonaws.com"+u.path
    return href


def window(source,band,transform,crs,method,nodata):
    dest=np.full((224,224),nodata,dtype="float32")
    # Read only the source pixels needed by this fixed window.
    left,bottom,right,top=rio.transform.array_bounds(224,224,transform)
    box=rio.warp.transform_bounds(crs,source.crs,left,bottom,right,top)
    w=from_bounds(*box,source.transform)
    w=rio.windows.Window(int(np.floor(w.col_off))-2,int(np.floor(w.row_off))-2,
                         int(np.ceil(w.width))+5,int(np.ceil(w.height))+5)
    arr=source.read(band,window=w,boundless=True,fill_value=source.nodata or 0)
    reproject(arr,dest,src_transform=source.window_transform(w),src_crs=source.crs,
              src_nodata=source.nodata if source.nodata is not None else 0,
              dst_transform=transform,dst_crs=crs,dst_nodata=nodata,resampling=method)
    return dest


def run(cache, centers=None):
    cache.mkdir(parents=True,exist_ok=True)
    raw=request(BASE+"dataset_metadata.csv").content
    metadata=pd.read_csv(io.BytesIO(raw)).set_index("event id")
    for split,k1,k2 in EVENTS:
        if centers is not None and k1 not in centers:
            continue
        destination=cache/(k1+".npz")
        if destination.exists() and destination.with_suffix(".json").exists(): continue
        box=np.array([ast.literal_eval(metadata.loc[k,"bounds"]) for k in [k1,k2]])
        crs=metadata.loc[k1,"crs"]
        if metadata.loc[k2,"crs"]!=crs: raise ValueError("Reference CRS mismatch")
        low=box[:,:2].max(0);high=box[:,2:].min(0)
        if (high<=low).any():raise ValueError("No common footprint")
        x,y=np.round((low+high)/60)*30 if centers is None else centers[k1]
        lon,lat=Transformer.from_crs(crs,4326,always_xy=True).transform(x,y)
        transform=Affine(30,0,x-3360,0,-30,y+3360)
        arrays={}; provenance=[]
        for i,k in enumerate([k1,k2]):
            row=metadata.loc[k];day=row.s2_date[:10]
            if day!=row["satellite date"][:10]:raise ValueError("Reference date mismatch")
            item,keys=scene(day,lon,lat)
            gt_path=cache/(k+"-label.tif")
            if not gt_path.exists():
                data=request(BASE+row["split"]+"/gt/"+k+".tif").content
                with rio.MemoryFile(data) as mem,mem.open() as ref:
                    if ref.count!=2:raise ValueError("Expected clear/cloud and land/water bands")
                gt_path.write_bytes(data)
            with rio.open(gt_path) as ref:
                clear,water=[window(ref,j,transform,crs,Resampling.nearest,0) for j in [1,2]]
            stack=[]
            for key in keys:
                signed=asset_url(item,key)
                with rio.open(signed) as ds:
                    qa=key==keys[-1]
                    a=window(ds,1,transform,crs,Resampling.nearest if qa else Resampling.average,-9999)
                    if not qa:
                        bmeta=item["assets"][key].get("raster:bands",[{}])[0]
                        scale=bmeta.get("scale",ds.scales[0]);offset=bmeta.get("offset",ds.offsets[0])
                        # HLS and Sentinel SR convention uses 10000-scaled reflectance.
                        if scale==1 and offset==0:
                            scale=.0001
                        a=np.where(a==-9999,np.nan,10000*(a*scale+offset))
                        stack.append(a.astype("float32"))
                    else:
                        ok=(a>=0)
                        if key=="Fmask":
                            ok &= (a.astype(int)&0b11111)==0
                        else:
                            ok &= np.isin(a,[4,5,6,7])
            arrays["sr"+str(i)]=np.stack(stack)
            arrays["valid"+str(i)]=ok & (clear==1) & np.isin(water,[1,2]) & np.isfinite(stack).all(axis=0)
            arrays["water"+str(i)]=water==2
            provenance.append(dict(event=k,reference_url=BASE+row["split"]+"/gt/"+k+".tif",
                              reference_sha256=hashlib.sha256(gt_path.read_bytes()).hexdigest(),item=item["id"],
                              collection=item["collection"],assets={key:item["assets"][key]["href"].split("?")[0] for key in keys},
                              date=day))
            if centers is not None:
                from public_cog_ranges import SingleRaster
                rgb_item=item
                if "visual" not in rgb_item["assets"]:
                    from acquire_vegetation_regions import search
                    rgb_item=search("https://earth-search.aws.element84.com/v1/search","sentinel-2-l2a",
                                    lon,lat,day,day)
                with rio.open("window.tif",opener=SingleRaster(asset_url(rgb_item,"visual"))) as ref:
                    rgb=np.stack([window(ref,j,transform,crs,Resampling.average,0) for j in [1,2,3]])
                arrays["rgb"+str(i)]=np.rint(rgb).astype("uint8").transpose(1,2,0)
                arrays["valid"+str(i)] &= rgb.any(axis=0)
                provenance[-1]["TCI_item"]=rgb_item["id"]
            print(split,k,item["id"],flush=True)
        np.savez_compressed(destination,**arrays)
        destination.with_suffix(".json").write_bytes((json.dumps(dict(partition=split,date_pair=provenance,crs=crs,
                           transform=list(transform),ref_version=REV,center_lonlat=[lon,lat],
                           usable_cells=int((arrays["valid0"]&arrays["valid1"]).sum()),
                           array_sha256=hashlib.sha256(destination.read_bytes()).hexdigest()),indent=2)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache",type=Path)
    args=p.parse_args()
    with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_MAX_RETRY="3",GDAL_HTTP_TIMEOUT="40"):
        run(args.cache)
