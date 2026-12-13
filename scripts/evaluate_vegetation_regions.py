"""Score the two preregistered vegetation regions, keeping annual labels out of preprocessing."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from city_round_data import OUT, ROOT, SEEDS, files, flags, images, read
from nvip_imagery.registration import warp
from nvip_imagery.yolo_pairs import paired_grid
from robust_city_gate import revise


def prepared(first, second, observed, shift, reason):
    if reason:
        return np.stack([first,second]),np.zeros_like(observed)
    dx,dy=shift
    if np.hypot(dx,dy)<.2:
        return np.stack([first,second]),observed
    return np.stack([first,warp(second,dx,dy)]), observed & (warp(observed.astype("float32"),dx,dy)>=.9999)


def counts(pred, truth, valid, support):
    p=np.where(support,pred & 3,0)[valid]
    t=truth[valid]
    return {k:[int(np.sum((p==i)&(t==i))),int(np.sum(p==i)),int(np.sum(t==i))]
            for k,i in (("gain",1),("loss",2))} | {
                "localization":[int(np.sum((p!=0)&(t!=0))),int(np.sum(t!=0))],
                "stable":[int(np.sum((p!=0)&(t==0))),int(np.sum(t==0))]}


def districts(cache, protocol_path=ROOT/"AI/evaluations/2026-12-06/vegetation-region-protocol.json"):
    protocol=read(protocol_path)
    for region in protocol["areas"]:
        p=cache/(region["id"]+".npz")
        record=read(p.with_suffix(".json"))
        if hashlib.sha256(p.read_bytes()).hexdigest()!=record["sha256"]:
            raise ValueError("Region window checksum mismatch")
        with np.load(p,allow_pickle=False) as d:
            for y in range(3):
                for x in range(3):
                    sl=np.s_[y*256:(y+1)*256,x*256:(x+1)*256]
                    yield (region["id"],f"{region['id']}-{y}-{x}",d["rgb0"][sl],d["rgb1"][sl],
                           d["valid0"][sl]&d["valid1"][sl],flags(d["state0"][sl],d["state1"][sl]))


def geometry(cache,scratch):
    from nvip_imagery.translation_inference import TranslationVegetation
    model=TranslationVegetation(ROOT/"models/rgb-change-v3.1",ROOT/"AI/models/rgb-change-v2/change-sentinel-v2/model.onnx")
    rows=[]
    for region,tile,a,b,valid,truth in districts(cache):
        before,after=Image.fromarray(a),Image.fromarray(b)
        observed=paired_grid(before,after,256)[1]
        big=paired_grid(before,after,512)[0]
        v2=model.sentinel.run(["bits"],{"images":big})[0]
        v31,support,_,info,reason=model.run(before,after)
        decision=revise(a,b,observed,info,reason)
        pair,old_support=prepared(a,b,observed,info["shift_px"],reason)
        fixed,fixed_support=prepared(a,b,observed,decision["shift"],decision["reason"])
        old_support &= support
        np.savez_compressed(scratch/(tile+".npz"),pair=pair,old=old_support,fixed=fixed,
                            revised=fixed_support,truth=truth,valid=valid)
        rows.append(dict(region=region,tile=tile,valid=int(valid.sum()),baseline_reason=reason,
                         candidate_reason=decision["reason"],shift=info["shift_px"],revised_shift=decision["shift"],
                         v2=counts(v2,truth,valid,observed),v31=counts(v31,truth,valid,support)))
    return rows


def training():
    src=OUT/"city-cover-78"
    return [(src/"train",n) for n in read(src/"cohorts.json")["train"]]+[(f,n) for f,n,_ in files()]


def trees(scratch):
    from city_round_train import fit,feature,predict
    rows=[]
    for seed in SEEDS:
        model=fit(training(),seed,True,False)
        for p in sorted(scratch.glob("*.npz")):
            with np.load(p,allow_pickle=False) as d:
                arms={}
                for name,pair,mask in (("E2","pair","old"),("revised","fixed","revised")):
                    a,b=d[pair]
                    pred=predict(model,feature(a),feature(b),False) if d[mask].any() else np.zeros_like(d["truth"])
                    arms[name]=counts(pred,d["truth"],d["valid"],d[mask])
                rows.append(dict(tile=p.stem,seed=seed,**arms))
    return rows


def satlas(scratch):
    import torch
    from evaluate_satlas_city_heads import encoder,encode,fit_heads
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(2)
    backbone=encoder(OUT/"sentinel2_resnet50_si_rgb.pth",device)
    labeled={}
    for folder,n in training():
        pair,masks=images(folder,n)
        labeled[n]=(encode(backbone,pair,device),torch.from_numpy(np.stack(masks)).long(),
                    torch.from_numpy(flags(*masks)).long()[None])
    rows=[]
    for seed in SEEDS:
        model=fit_heads(labeled,list(labeled),device,seed)
        with torch.no_grad():
            for p in sorted(scratch.glob("*.npz")):
                with np.load(p,allow_pickle=False) as d:
                    cov,bi=model(encode(backbone,d["pair"],device).to(device,torch.float32))
                    cover=cov.argmax(1).cpu().numpy()==1
                    pred=bi.argmax(1)[0].cpu().numpy()
                    rows.append(dict(tile=p.stem,seed=seed,
                                     date=counts(flags(*cover),d["truth"],d["valid"],d["old"]),
                                     paired=counts(pred,d["truth"],d["valid"],d["old"])))
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("geometry","trees","satlas"))
    p.add_argument("cache",type=Path)
    p.add_argument("scratch",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if args.output.exists(): raise FileExistsError(args.output)
    args.scratch.mkdir(parents=True,exist_ok=True)
    if args.mode!="geometry" and len(list(args.scratch.glob("*.npz")))!=18:
        raise ValueError("Prepare all 18 tiles first")
    rows=geometry(args.cache,args.scratch) if args.mode=="geometry" else (trees if args.mode=="trees" else satlas)(args.scratch)
    args.output.write_bytes((json.dumps(rows,indent=2,allow_nan=False)+"\n").encode())
