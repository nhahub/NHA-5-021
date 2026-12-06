"""Fit a small two-branch 1D CNN. The local panel contains no object/pickle arrays."""
import argparse
import os
from pathlib import Path

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
import torch
from torch import nn


class MeanBins(nn.Module):
    def forward(self, x):
        return torch.stack([part.mean(dim=-1) for part in x.tensor_split(8, dim=-1)], dim=-1)


def branch():
    return nn.Sequential(nn.Conv1d(2,16,7,stride=2,padding=3),nn.ReLU(),nn.MaxPool1d(3),
                         nn.Conv1d(16,32,5,padding=2),nn.ReLU(),MeanBins(),nn.Flatten())


class TransitCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.global_view = branch()
        self.local_view = branch()
        self.head = nn.Sequential(nn.Linear(512,48),nn.ReLU(),nn.Linear(48,1))

    def forward(self, g, l):
        return self.head(torch.cat([self.global_view(g),self.local_view(l)],dim=1)).flatten()


def fit(panel, output, seed, validation_only):
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(2)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    with np.load(panel,allow_pickle=False) as f:
        g,l,y = [torch.from_numpy(f[k]).float() for k in ("global","local","labels")]
        split, ids = f["split"], f["ids"]
    train,val = (np.flatnonzero(split==s) for s in ("train","validation"))
    if min(y[train].sum(),(1-y[train]).sum(),len(val)) < 1:
        raise ValueError("Training needs both classes and a nonempty validation partition")
    model = TransitCNN().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=.001)
    loss = nn.BCEWithLogitsLoss(pos_weight=((1-y[train]).sum()/y[train].sum()).to(device))
    rng = np.random.default_rng(seed)
    best = float("inf")
    def score(indices):
        with torch.no_grad():
            return torch.cat([model(g[b].to(device),l[b].to(device)).cpu() for b in np.array_split(indices,max(1,(len(indices)+63)//64))])
    for epoch in range(12):
        model.train()
        order = rng.permutation(train)
        for start in range(0,len(order),64):
            idx = order[start:start+64]
            opt.zero_grad()
            batch_loss=loss(model(g[idx].to(device),l[idx].to(device)),y[idx].to(device))
            batch_loss.backward()
            opt.step()
        model.eval()
        v = loss(score(val).to(device),y[val].to(device)).item()
        if v < best:
            best, chosen = v, epoch+1
            state = {k:t.detach().cpu().clone() for k,t in model.state_dict().items()}
    model.load_state_dict(state)
    chosen_rows = val if validation_only else np.flatnonzero(split=="test")
    np.savez_compressed(output, ids=ids[chosen_rows], logits=score(chosen_rows).numpy(),
                        epoch=chosen, validation_loss=best, seed=seed, device=str(device),
                        torch_version=str(torch.__version__), partition="validation" if validation_only else "test")
    print(f"seed {seed}, {device}, epoch {chosen}, predictions {len(chosen_rows)}", flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("panel",type=Path)
    p.add_argument("--validation-only",action="store_true")
    args=p.parse_args()
    for seed in [41,42,43]:
        name=("cnn-validation" if args.validation_only else "cnn-test")+f"-{seed}.npz"
        fit(args.panel,args.panel.parent/name,seed,args.validation_only)
