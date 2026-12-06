"""Compare each frozen CNN seed with the shipped image classifier on identical signals."""
import argparse
import json
from pathlib import Path
import numpy as np
from restored_learning_curve import interval, SEEDS


def summarize(gold, partition):
    with np.load(gold/"reference-panel.npz",allow_pickle=False) as f:
        records={k:f[k] for k in ("labels","split","ids","group","visual_score","visual_decision")}
    train_groups=set(records["group"][records["split"]=="train"])
    keep=records["split"]==partition
    if train_groups.intersection(records["group"][keep]):
        raise ValueError("Training and evaluation stars overlap")
    y, group, ids, margin, decisions=(records[k][keep] for k in ("labels","group","ids","visual_score","visual_decision"))
    if len(set(ids))!=len(ids) or len(set(y))!=2:
        raise ValueError("Invalid evaluation panel")
    common=np.isfinite(margin)
    labels,totals=np.unique(decisions,return_counts=True)
    result=dict(partition=partition,signals=len(ids),stars=len(set(group)),common_with_shipped=int(common.sum()),
                shipped_endpoint_decisions=dict(zip(labels.tolist(),totals.tolist())),
                note="Continuous shipped image margins use the checked original renderer. Endpoint abstentions are reported separately. Validation runs do not qualify a release.",
                seeds={})
    if common.any() and len(set(y[common]))==2:
        result["shipped_margin_common"]=interval(y[common],margin[common],group[common])
    for seed in SEEDS:
        with np.load(gold/f"cnn-{partition}-{seed}.npz",allow_pickle=False) as f:
            if not np.array_equal(ids,f["ids"]) or str(f["partition"])!=partition or int(f["seed"])!=seed:
                raise ValueError("CNN predictions do not match the frozen panel")
            s=f["logits"]
            entry=dict(selected_epoch=int(f["epoch"]),device=str(f["device"]),all_metrics=interval(y,s,group))
            if "shipped_margin_common" in result:
                entry["common_with_shipped"]=interval(y[common],s[common],group[common],margin[common])
            result["seeds"][str(seed)]=entry
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("gold",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--partition",choices=("validation","test"),default="test")
    a=p.parse_args()
    if a.output.exists(): raise FileExistsError(a.output)
    a.output.write_bytes((json.dumps(summarize(a.gold,a.partition),indent=2,allow_nan=False)+"\n").encode())
