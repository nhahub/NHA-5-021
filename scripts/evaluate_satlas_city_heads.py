"""RGB transfer experiment with Satlas Sentinel-2 single-image ResNet50.

Frozen multiscale encoder with supervised per-date and bitemporal pixel heads.
No exported or website models are changed. Inputs are rendered TERRA-CD RGB;
this measures website-style transfer and does not establish radiometric parity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import resnet50

from city_round_data import OUT, CACHE, SEEDS, read, files, folds, city, images, counts, flags, metrics, E

EXPECTED = "ae3309807bff4d455aaa57f05dd5da89b2c5630b009560d4ee3aeca62c5f524d"


def encoder(path, device):
    with path.open("rb") as source:
        if hashlib.file_digest(source,"sha256").hexdigest() != EXPECTED:
            raise ValueError("Satlas checksum mismatch")
    state = torch.load(path, map_location="cpu", weights_only=True)
    model = resnet50()
    model.fc = nn.Identity()
    prefix = "backbone.resnet."
    model.load_state_dict({k[len(prefix):]:v for k,v in state.items() if k.startswith(prefix) and not k.startswith(prefix+"fc.")})
    return model.eval().to(device)


@torch.no_grad()
def encode(model, pair, device):
    x = torch.from_numpy(np.stack(pair).copy()).permute(0,3,1,2).to(device,torch.float32)/255
    low = model.layer1(model.maxpool(model.relu(model.bn1(model.conv1(x)))))
    high = model.layer2(low)
    return torch.cat([low,F.interpolate(high,size=low.shape[-2:],mode="bilinear",align_corners=False)],1).cpu().half()


class Heads(nn.Module):
    def __init__(self):
        super().__init__()
        self.shared = nn.Sequential(nn.Conv2d(768,32,1),nn.GroupNorm(4,32),nn.ReLU())
        self.cover = nn.Conv2d(32,2,1)
        self.change = nn.Sequential(nn.Conv2d(96,32,3,padding=1),nn.ReLU(),nn.Conv2d(32,3,1))

    def forward(self,x):
        x = self.shared(x)
        p = self.cover(x)
        a,b=x.split(1)
        change=self.change(torch.cat([a,b,b-a],1))
        return [z.repeat_interleave(4,dim=2).repeat_interleave(4,dim=3) for z in (p,change)]


def fit_heads(labeled, train, device, seed):
    torch.manual_seed(seed)
    model = Heads().to(device)
    optimizer = torch.optim.AdamW(model.parameters(),lr=.001)
    rng=np.random.default_rng(seed)
    for epoch in range(4):
        for n in rng.permutation(train):
            x,y,change = labeled[n]
            cov,bi=model(x.to(device,torch.float32))
            weights=bi.new_tensor([1,3,3])
            loss=F.cross_entropy(cov.movedim(1,-1).reshape(-1,2),y.to(device).reshape(-1))+F.cross_entropy(bi.movedim(1,-1).reshape(-1,3),change.to(device).reshape(-1),weight=weights)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    model.eval()
    return model


def evaluate(out):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(2)
    backbone = encoder(OUT/"sentinel2_resnet50_si_rgb.pth",device)
    rows = files()
    assignments = folds(rows)
    source = OUT/"city-cover-78"
    extra = [(source/"train",n) for n in read(source/"cohorts.json")["train"]]
    # Encode once; no labels are used by the frozen encoder.
    labeled = {}
    for f,n in extra+[(f,n) for f,n,_ in rows]:
        pair, masks = images(f,n)
        labeled[n] = (encode(backbone,pair,device),torch.from_numpy(np.stack(masks)).long(),
                      torch.from_numpy(flags(*masks)).long()[None])
    eval_cache = {}
    for f,n,panel in rows:
        with np.load(CACHE/(n+"-"+panel+".npz")) as data:
            eval_cache[n]=(encode(backbone,data["pair"],device),data["support"],data["truth"])
    result=[]
    for fold in range(3):
        train = [n for _,n in extra]+[n for _,n,_ in rows if assignments[city(n)]!=fold]
        scored = [n for _,n,_ in rows if assignments[city(n)]==fold]
        if {city(n) for n in scored} & {city(n) for n in train}:
            raise ValueError("Location leakage")
        for seed in SEEDS:
            model=fit_heads(labeled,train,device,seed)
            with torch.no_grad():
                for n in scored:
                    x,ok,truth=eval_cache[n]
                    cover,bi=model(x.to(device,torch.float32))
                    mask=cover.argmax(1).cpu().numpy()==1
                    result.append(dict(name=n,fold=fold,seed=seed,
                                       date=counts(flags(*mask),truth,ok),
                                       paired=counts(bi.argmax(1)[0].cpu().numpy(),truth,ok)))
            print("finished",fold,seed,flush=True)
    old={r["name"]:r for r in read(E/"city-round-frozen.json")["pairs"] if r["panel"] in {"real20","burned7"}}
    base={r["name"]:r for r in read(E/"city-round-crossfit.json")["rows"] if r["panel"] in {"real20","burned7"}}
    names=sorted(old)
    summary={}
    for arm in ("date","paired"):
        mats=np.stack([[next(r[arm] for r in result if r["name"]==n and r["seed"]==s) for n in names] for s in SEEDS])
        rng=np.random.default_rng(20261206)
        ix=rng.integers(len(names),size=(2000,len(names)))
        def f1(a):
            return 200*a[...,0]/np.maximum(a[...,1]+a[...,2],1)
        s=f1(mats[:,ix].sum(2)).mean(0)
        point=f1(mats.sum(1)).mean()
        report={"F1_percent":float(point),"localization_percent":float(np.mean([metrics(a)["localization"] for a in mats]))}
        for ref in ["v2","E2-aug"]:
            m=np.stack([[old[n]["counts"]["v2"] if ref=="v2" else base[n]["models"][ref][str(seed)]["counts"] for n in names] for seed in SEEDS])
            delta=s-f1(m[:,ix].sum(2)).mean(0)
            report[ref]={"paired_gain_points":float(point-f1(m.sum(1)).mean()),"ci95_points":np.quantile(delta,[.025,.975]).tolist()}
        summary[arm]=report
    out.write_bytes((json.dumps(dict(weights=EXPECTED,device=str(device),seeds=SEEDS,encoder="frozen stem through layer2",rows=result,summary=summary),indent=2)+"\n").encode())
    print(summary)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    evaluate(p.parse_args().output)
