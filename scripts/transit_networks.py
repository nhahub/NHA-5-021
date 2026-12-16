"""CPU-only grouped development benchmark of folded views, charts and catalog fusion."""
import argparse
from transit_storage import save_predictions
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from PIL import Image, ImageDraw
from torch import nn

from train_transit_reference import branch, MeanBins

KINDS = ("cnn", "resnet", "multimodal", "charts")
EPOCHS = (3, 6)
SEEDS = (41, 42, 43)


def render(local, alternate=False):
    """Deterministic style challenge from the same measured bins. No labels or identifiers."""
    w, h = (192, 128) if alternate else (96, 64)
    charts = []
    for values, mask in local:
        im = Image.new("L", (w, h), 235 if alternate else 255)
        draw = ImageDraw.Draw(im)
        x = np.rint(np.linspace(0, w-1, len(values))).astype(int)
        y = np.rint(np.clip(.5-values/16, 0, 1)*(h-1)).astype(int)
        points = list(zip(x[mask > 0].tolist(), y[mask > 0].tolist()))
        if alternate:
            draw.line(points, fill=80, width=2)
            im = im.resize((96, 64), Image.Resampling.LANCZOS)
        else:
            draw.point(points, fill=0)
        charts.append(1-np.asarray(im, dtype=np.float32)/255)
    return np.array(charts)[:, None]


def scale_train(x, fit):
    """Imputation and standardization use only the supplied fit indices."""
    x = np.where(np.isfinite(x), x, np.nan)
    medians = np.array([np.median(v[np.isfinite(v)]) if np.isfinite(v).any() else 0.
                        for v in x[fit].T])
    x = np.concatenate([np.where(np.isfinite(x), x, medians), np.isnan(x)], axis=1)
    return np.clip((x-x[fit].mean(axis=0))/np.maximum(x[fit].std(axis=0), 1e-6), -6, 6)


class Residual(nn.Module):
    def __init__(self):
        super().__init__()
        self.block = nn.Sequential(nn.Conv1d(16, 16, 5, padding=2), nn.ReLU(), nn.Conv1d(16, 16, 3, padding=1))

    def forward(self, x):
        return torch.relu(x+self.block(x))


def residual():
    return nn.Sequential(nn.Conv1d(2, 16, 7, stride=2, padding=3), nn.ReLU(), nn.MaxPool1d(3),
                         Residual(), nn.Conv1d(16, 32, 3, padding=1), nn.ReLU(), MeanBins(), nn.Flatten())


class Network(nn.Module):
    def __init__(self, kind, features):
        super().__init__()
        self.kind = kind
        if kind == "charts":
            self.chart = nn.Sequential(nn.Conv2d(1, 8, 5, stride=2, padding=2), nn.ReLU(), nn.MaxPool2d(2),
                                       nn.Conv2d(8, 16, 3, stride=2, padding=1), nn.ReLU(),
                                       nn.AdaptiveAvgPool2d((4, 6)), nn.Flatten())
            width = 16*4*6
        else:
            block = residual if kind == "resnet" else branch
            self.global_view, self.local_view = block(), block()
            width = 512 + (features if kind == "multimodal" else 0)
        self.head = nn.Sequential(nn.Linear(width, 48), nn.ReLU(), nn.Linear(48, 1))

    def forward(self, g, l, tabular, charts):
        if self.kind == "charts":
            return self.head(self.chart(charts)).flatten()
        features = [self.global_view(g), self.local_view(l)]
        if self.kind == "multimodal":
            features.append(tabular)
        return self.head(torch.cat(features, dim=1)).flatten()


def macro_ap(y, score, missions):
    def ap(a, b):
        order = np.argsort(-b, kind="stable")
        stops = np.r_[np.flatnonzero(np.diff(b[order])), len(a)-1]
        tp = np.cumsum(a[order])[stops]
        return np.sum(np.diff(np.r_[0, tp])*tp/(stops+1))/tp[-1]
    return np.mean([ap(y[missions == m], score[missions == m]) for m in np.unique(missions)])


def train(kind, views, fit, check, epochs, seed):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    g, l, x, y, charts, alt = views
    tabular = torch.from_numpy(scale_train(x, fit)).float()
    model = Network(kind, tabular.size(1))
    loss = nn.BCEWithLogitsLoss(pos_weight=(1-y[fit]).sum()/y[fit].sum())
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    outputs = {}

    def predict(idx, image):
        return model(g[idx], l[idx], tabular[idx], image[idx] if image is not None else None)

    for epoch in range(1, max(epochs)+1):
        model.train()
        order = rng.permutation(fit)
        for start in range(0, len(order), 64):
            idx = order[start:start+64]
            optimizer.zero_grad()
            loss(predict(idx, charts), y[idx]).backward()
            optimizer.step()
        if epoch in epochs:
            model.eval()
            with torch.no_grad():
                start = perf_counter()
                scores = predict(check, charts).numpy()
                batch_ms = 1000*(perf_counter()-start)/len(check)
                outputs[epoch] = (scores, predict(check, alt).numpy() if alt is not None else None,
                                  batch_ms, sum(p.numel() for p in model.parameters()))
    return outputs


def run(out, names, seeds):
    if any((parent / ".git").exists() for parent in (out.resolve(), *out.resolve().parents)):
        raise ValueError("Keep predictions out of Git")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    audit = json.loads((out/"audit.json").read_text())
    for path, key in (("folds.npz", "folds_sha256"), ("reference-panel.npz", "views_sha256")):
        if hashlib.sha256((out/path).read_bytes()).hexdigest() != audit[key]:
            raise ValueError("Stale input panel")
    with np.load(out/"reference-panel.npz", allow_pickle=False) as panel, np.load(out/"folds.npz", allow_pickle=False) as folds:
        if not np.all(panel["split"] == "train") or any(not np.array_equal(panel[k], folds[k]) for k in ("ids", "labels")):
            raise ValueError("Train-only panel and ordered identities required")
        g, l, y = [torch.from_numpy(panel[k]).float() for k in ("global", "local", "labels")]
        x, groups, missions = [folds[k] for k in ("x", "groups", "missions")]
        for kind in names:
            charts, alt = [torch.from_numpy(render(l.numpy(), flip)) for flip in (False, True)] if kind == "charts" else (None, None)
            views = (g, l, x, y, charts, alt)
            for seed in seeds:
                start = perf_counter()
                scores, changed = (np.full(len(y), np.nan) for _ in range(2))
                outer = folds[f"outer{seed}"]
                fits = []
                for i, inner in enumerate(folds[f"inner{seed}"]):
                    fit, check = np.flatnonzero(outer != i), np.flatnonzero(outer == i)
                    if set(groups[fit]) & set(groups[check]) or not np.array_equal(inner < 0, outer == i):
                        raise ValueError("Outer leakage")
                    candidates = {epoch: np.full(len(y), np.nan) for epoch in EPOCHS}
                    for j in range(3):
                        train_id = np.flatnonzero((inner >= 0) & (inner != j))
                        valid_id = np.flatnonzero(inner == j)
                        if set(groups[train_id]) & set(groups[valid_id]):
                            raise ValueError("Inner leakage")
                        results = train(kind, views, train_id, valid_id, EPOCHS, seed)
                        for epoch, (logits, *_) in results.items():
                            candidates[epoch][valid_id] = logits
                    aps = {k: float(macro_ap(y.numpy()[fit], s[fit], missions[fit])) for k, s in candidates.items()}
                    chosen = max(aps, key=aps.get)
                    pred, robustness, ms, n = train(kind, views, fit, check, [chosen], seed)[chosen]
                    scores[check] = pred
                    if robustness is not None:
                        changed[check] = robustness
                    fits.append(dict(epoch=chosen, inner_ap=aps, batch_ms=ms, parameters=n))
                    print(kind, seed, "fold", i, "epoch", chosen, flush=True)
                if not np.isfinite(scores).all() or (kind == "charts" and not np.isfinite(changed).all()):
                    raise ValueError("Missing out-of-fold prediction")
                info = dict(folds=fits, torch=str(torch.__version__), elapsed_seconds=perf_counter()-start)
                save_predictions(out/f"{kind}-{seed}.npz", ids=folds["ids"], scores=scores, alternate=changed, info=json.dumps(info))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--models", nargs="+", default=KINDS, choices=KINDS)
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS, choices=SEEDS)
    args = parser.parse_args()
    run(args.out, args.models, args.seeds)
