"""Independent-event water experiment on calibrated imagery using TerraTorch's Prithvi encoder."""
import argparse
import hashlib
import importlib.util
from importlib.metadata import distribution
import json
import os
from pathlib import Path

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG",":4096:8")
import numpy as np
import torch
from torch.nn import functional as F
from torch import nn

MEAN=[1087,1342,1433,2734,1958,1363]
STD=[2248,2179,2178,1850,1242,1049]
SEEDS=(41,42,43)


def encoder(weights,device):
    with weights.open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest()!="faab2c8b776f0723f93431747603a7ec586a54fc45473613b4322c29752486e7":
            raise ValueError("Wrong encoder checkpoint")
    # Load the installed TerraTorch architecture directly, avoiding optional trainer integrations.
    path=distribution("terratorch").locate_file("terratorch/models/backbones/prithvi_mae.py")
    module_spec=importlib.util.spec_from_file_location("terratorch_prithvi_mae",path)
    module=importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    model=module.PrithviViT(img_size=224,patch_size=(1,16,16),num_frames=1,in_chans=6,embed_dim=1024,
                           depth=24,num_heads=16,mlp_ratio=4,coords_encoding=[])
    original=torch.load(weights,map_location="cpu",weights_only=True,mmap=True)
    original=original.get("model",original)
    state={}
    expected=set(model.state_dict())
    for k,v in original.items():
        k=k.removeprefix("encoder.")
        if k in expected:
            state[k]=model.pos_embed if k=="pos_embed" else v
    model.load_state_dict(state,strict=True)
    return model.eval().to(device)


@torch.no_grad()
def extract(model,data,device):
    mean=np.array(MEAN,dtype="float32")[:,None,None]
    std=np.array(STD,dtype="float32")[:,None,None]
    features=[]
    for i in range(2):
        sr=data["sr"+str(i)]
        x=np.where(np.isfinite(sr),(sr-mean)/std,0).astype("float32")
        tokens=model.forward_features(torch.from_numpy(x)[None,:,None].to(device))[-1]
        features.append(tokens[0,1:].T.reshape(1024,14,14).contiguous())
    return torch.stack(features)


def pair_features(x):
    a,b=x.split(1)
    return torch.cat([a,b,b-a],dim=1)


def sample_train(x, labels,valid,rng,device):
    X=[];Y=[]
    for index in range(len(labels)):
        allowed=valid[index]
        for label in np.unique(labels[index][allowed]):
            ids=np.flatnonzero(allowed & (labels[index]==label))
            ids=rng.choice(ids, min(len(ids),1024), replace=False)
            y,z=np.divmod(ids,224)
            grid=np.stack([(z+.5)*2/224-1,(y+.5)*2/224-1],axis=1).astype("float32")[None,None]
            feature=F.grid_sample(x[index:index+1],torch.from_numpy(grid).to(device),align_corners=False,padding_mode="border")
            X.append(feature[0,:,0].T)
            Y.extend([int(label)]*len(ids))
    if len(set(Y))!=int(labels.max())+1:
        raise ValueError("Training sample lacks at least one required transition class")
    return torch.cat(X),torch.tensor(Y,device=device)


def fit(x,labels,valid,nclass,rng,device):
    X,y=sample_train(x,labels,valid,rng,device)
    if y.unique().numel()!=nclass:
        raise ValueError("Cannot train missing direction")
    head=nn.Linear(X.shape[1],nclass).to(device)
    optimizer=torch.optim.AdamW(head.parameters(),lr=.001)
    for _ in range(100):
        ix=rng.choice(len(y),size=min(256,len(y)),replace=False)
        loss=F.cross_entropy(head(X[ix]),y[ix])
        optimizer.zero_grad();loss.backward();optimizer.step()
    return head


@torch.no_grad()
def score_head(head,feat):
    logits=head(feat.movedim(1,-1)).movedim(-1,1)
    return F.interpolate(logits,size=(224,224),mode="bilinear",align_corners=False).softmax(1).cpu().numpy()


def changes(m):
    return ((~m[0]) & m[1]).astype("uint8")+2*(m[0] & ~m[1]).astype("uint8")


def count(pred,water,valid):
    p=pred[valid]
    t=changes(water)[valid]
    out={}
    for k,v in [("gain",1),("loss",2)]:
        tp=int(((p==v)&(t==v)).sum());fp=int(((p==v)&(t!=v)).sum());fn=int(((p!=v)&(t==v)).sum())
        out[k]=[tp,fp,fn]
    for name,mask in [("dry",~water[0]&~water[1]),("water",water[0]&water[1])]:
        out[name]=[int(((pred!=0)&mask&valid).sum()),int((mask&valid).sum())]
    return out


def ratio(a,b):
    return a/b if b else None


def rates(c):
    out={}
    for key in ["gain","loss"]:
        tp,fp,fn=c[key]
        out[key]=dict(precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),F1=ratio(2*tp,2*tp+fp+fn),IoU=ratio(tp,tp+fp+fn))
    for key in ["dry","water"]:
        out[key+"_false_flag"]=ratio(*c[key])
    return out


def main(cache,weights,output):
    if output.exists():raise FileExistsError(output)
    device=torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.set_num_threads(2);torch.use_deterministic_algorithms(True)
    model=encoder(weights,device)
    events={}
    for p in sorted(cache.glob("*.json")):
        meta=json.loads(p.read_bytes())
        file=p.with_suffix(".npz")
        if hashlib.sha256(file.read_bytes()).hexdigest()!=meta["array_sha256"]:raise ValueError("Window checksum mismatch")
        with np.load(file) as data:
            x=extract(model,data,device)
            water=np.stack([data["water0"],data["water1"]])
            valid=np.stack([data["valid0"],data["valid1"]])
        events[p.stem]=(meta["partition"],x,water,valid)
    expected_test={"EMSR347_07ZOMBA_DEL_v2","EMSR427_AOI03_DEL_PRODUCT","EMSR446_AOI01_DEL_MONIT04"}
    selected=cache/"selection.txt"
    if selected.is_file():
        selection=json.loads(selected.read_bytes())
        if set(selection)!=expected_test:
            raise ValueError("Unexpected shoreline selection")
        expected_test={name for name,row in selection.items() if "center" in row}
    expected={name:"test" for name in expected_test}
    expected.update(EMSR280_01MALUNG_DEL_MONIT03_v1="training",EMSR444_AOI03_FEP_PRODUCT="validation")
    if not expected_test or {name:r[0] for name,r in events.items()}!=expected:
        raise ValueError("Incomplete or inconsistent frozen events")
    del model
    _,x,y,v=next(v for v in events.values() if v[0]=="training")
    result=[]
    for seed in SEEDS:
        torch.manual_seed(seed)
        rng=np.random.default_rng(seed)
        per=fit(x,y,v,2,rng,device)
        both=fit(pair_features(x),changes(y)[None],v.all(axis=0)[None],3,rng,device)
        _,vx,vy,vv=next(a for a in events.values() if a[0]=="validation")
        prob=score_head(per,vx)[:,1]
        def validation(cut):
            stats=rates(count(changes(prob>=cut),vy,vv.all(0)))
            return sum(stats[k]["F1"] or 0 for k in ["gain","loss"]),-abs(cut-.5)
        cut=max([.3,.4,.5,.6,.7],key=validation)
        for event,(s,x1,y1,v1) in events.items():
            if s!="test":continue
            preds={"per_date":changes(score_head(per,x1)[:,1]>=cut),"bitemporal":score_head(both,pair_features(x1))[0].argmax(0)}
            for name,pred in preds.items():
                totals=count(pred,y1,v1.all(0))
                result.append(dict(event=event,head=name,seed=seed,threshold=cut if name=="per_date" else None,
                                   counts=totals,metrics=rates(totals),observed=int(v1.all(0).sum())))
    output.write_bytes((json.dumps(dict(backend="TerraTorch PrithviViT",input="six-band 30m surface reflectance",seeds=SEEDS,results=result),indent=2,allow_nan=False)+"\n").encode())
    print("Scored",len(result),"head/seed/event combinations")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("cache","weights","output"):p.add_argument(arg,type=Path)
    a=p.parse_args();main(a.cache,a.weights,a.output)
