"""Replay the production v3.1 abstention decision and proposed research gate."""
import json
from collections import defaultdict
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

from city_round_data import OUT, ROOT, files, images, read, shadow
from nvip_imagery.translation_inference import TranslationVegetation
from robust_city_gate import revise


def run(output):
    model=TranslationVegetation(ROOT/"models/rgb-change-v3.1", ROOT/"AI/models/rgb-change-v2/change-sentinel-v2/model.onnx")
    rows=defaultdict(list)
    def check(kind,n,a,b):
        flags,support,_,info,why=model.run(Image.fromarray(a),Image.fromarray(b))
        decision=revise(a,b,np.ones(a.shape[:2],bool),info,why)
        # A rescued pair requires fresh inference on its registered grid.
        if why and not decision["reason"]:
            raise ValueError(f"Recompute changed geometry for {kind} {n}")
        count=int((((flags & 3)!=0) & support)[8:-8,8:-8].sum()) if not decision["reason"] else 0
        rows[kind].append(dict(name=n,old=why,new=decision["reason"],flags=count,full_flags=int((((flags & 3)!=0)&support).sum()) if not decision["reason"] else 0,old_full_flags=int((((flags & 3)!=0)&support).sum())))
    control=OUT/"paired-vegetation-holdout"
    for n in read(control/"selection.json"):
        a=np.asarray(Image.open(control/"test"/n).convert("RGB"))
        tint=np.uint8(np.clip(a*np.array([1.08,.92,1]),0,255))
        half=a.copy()
        half[:,:128]=tint[:,:128]
        local=a.copy()
        local[:128]=np.roll(a[:128],2,axis=1)
        mixed=local.copy()
        mixed[:,:128]=np.uint8(np.clip(mixed[:,:128]*np.array([1.08,.92,1]),0,255))
        edit=half.copy()
        edit[76:112,73:119]=a[8:44,35:81]
        for k,b in dict(dim=np.uint8(a*.8),tint=tint,shift=np.roll(a,2,axis=1),
                        half=half,local=local,mixed=mixed,gradient=np.uint8(a*np.linspace(.72,1,256)[None,:,None]),
                        edit=edit,identity=a,shadow=shadow(a)).items():
            check(k,n,a,b)
        for dx in (.5,1,2,3):
            b=cv2.warpAffine(a,np.float32([[1,0,dx],[0,1,0]]),(256,256),borderMode=cv2.BORDER_WRAP)
            check("shifted",n,a,b)
    for f,n,panel in files():
        if panel=="real20":
            (a,b),_=images(f,n)
            check("real",n,a,b)
    summary={k:dict(total=len(v),old_withheld=sum(r["old"] is not None for r in v),
                    new_withheld=sum(r["new"] is not None for r in v),flags=sum(r["flags"] for r in v),full_flags=sum(r["full_flags"] for r in v),old_full_flags=sum(r["old_full_flags"] for r in v))
             for k,v in rows.items()}
    output.write_bytes((json.dumps(dict(summary=summary,rows=rows),indent=2)+"\n").encode())
    print(summary)


if __name__=="__main__":
    run(Path(sys.argv[1]))
