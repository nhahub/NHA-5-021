"""Train a paired segmentation model from labeled RGB dates. Keep test cities sealed until export."""

import argparse
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from collect_city_cover_cases import city


def conv(a, b):
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1, bias=False),
        nn.BatchNorm2d(b),
        nn.ReLU(),
        nn.Conv2d(b, b, 3, padding=1, bias=False),
        nn.BatchNorm2d(b),
        nn.ReLU(),
    )


class PairedCover(nn.Module):
    def __init__(self):
        super().__init__()
        self.fine = conv(8, 16)
        self.medium = conv(16, 24)
        self.coarse = conv(24, 32)
        self.middle = conv(56, 24)
        self.decode = conv(40, 16)
        self.cover = nn.Conv2d(16, 3, 1)
        self.change = nn.Sequential(conv(48, 16), nn.Conv2d(16, 2, 1))

    def forward(self, first, second):
        rgb = torch.cat((first, second)).float() / 255.0
        ratios = rgb / (rgb.sum(1, keepdim=True) + 0.02)
        excess = 2 * rgb[:, 1:2] - rgb[:, 0:1] - rgb[:, 2:3]
        light = rgb.mean(1, keepdim=True)
        fine = self.fine(torch.cat((rgb, ratios, excess, light), 1))
        mid = self.medium(F.avg_pool2d(fine, 2))
        coarse = self.coarse(F.avg_pool2d(mid, 2))
        mid = self.middle(
            torch.cat((mid, F.interpolate(coarse, scale_factor=2, mode="nearest")), 1)
        )
        feat = self.decode(
            torch.cat((fine, F.interpolate(mid, scale_factor=2, mode="nearest")), 1)
        )
        a, b = feat.chunk(2)
        other = torch.cat((b, a))
        return self.cover(feat), self.change(torch.cat((feat, other, other - feat), 1))


class Scores(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, first, second):
        cover, change = self.model(first, second)
        old, new = cover.softmax(1).chunk(2)
        fwd, rev = change.sigmoid().chunk(2)
        forward = (fwd * new[:, 1:] * (1 - old[:, 1:])).clamp_min(0).sqrt()
        reverse = (rev * old[:, 1:] * (1 - new[:, 1:])).clamp_min(0).sqrt()
        return torch.cat((forward, reverse), 1)


def read_pair(folder, name):
    images = []
    labels = []
    for filename in (name, name.replace("_2019_", "_2024_")):
        with Image.open(folder / filename) as im:
            images.append(np.array(im.convert("RGB")).transpose(2, 0, 1))
        with Image.open(folder / ("m_" + filename)) as im:
            raw = np.array(im)
            if raw.shape != (256, 256) or raw.max() > 3:
                raise ValueError(filename)
            labels.append(np.take(np.array([2, 0, 1, 1], np.uint8), raw))
    return np.stack(images), np.stack(labels)


def samples(pairs, rng, n=8, side=96):
    x = []
    y = []
    for i in rng.integers(len(pairs), size=n):
        images, labels = pairs[i]
        top, left = rng.integers(257 - side, size=2)
        images = images[:, :, top : top + side, left : left + side]
        labels = labels[:, top : top + side, left : left + side]
        if rng.random() < 0.5:
            images, labels = images[..., ::-1], labels[..., ::-1]
        if rng.random() < 0.5:
            images, labels = images[..., ::-1, :], labels[..., ::-1, :]
        x.append(images)
        y.append(labels)
    return np.stack(x), np.stack(y)


def directed(a, b):
    return torch.stack([((a != k) & (b == k)) for k in (1, 2)], 1).float()


def counts(f, r, a, b, k, cut):
    inc = (f >= cut) & (f > r)
    dec = (r >= cut) & (r > f)
    gain = (a != k) & (b == k)
    loss = (a == k) & (b != k)
    tp = (gain & inc).sum() + (loss & dec).sum()
    return np.array([tp, inc.sum() + dec.sum() - tp, gain.sum() + loss.sum() - tp])


def metrics(row):
    tp, fp, fn = map(int, row)
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
    )


def run(base, extra, out):
    torch.manual_seed(731)
    rng = np.random.default_rng(731)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    out.mkdir(exist_ok=True)
    groups = json.loads((base / "cohorts.json").read_bytes())
    added = json.loads((extra / "selection.json").read_bytes())
    old = json.loads((base / "expanded-training.json").read_bytes())
    train = [(base / "train", n) for n in old] + [
        (extra / "train", n) for n in added["new_train"]
    ]
    val = [(base / "test", n) for n in groups["validation"]]
    test = [(extra / "test", n) for n in added["test"]]
    cities = {}
    seen = {}
    for split, items in [("train", train), ("validation", val), ("test", test)]:
        for folder, name in items:
            if cities.setdefault(city(name), split) != split:
                raise ValueError("City crosses splits")
            for f in (name, name.replace("_2019_", "_2024_")):
                h = sha256((folder / f).read_bytes()).hexdigest()
                if seen.setdefault(h, split) != split:
                    raise ValueError("Image crosses splits")
    train = [read_pair(*x) for x in train]
    val = [read_pair(*x) for x in val]
    model = PairedCover().to(device)
    scorer = Scores(model)
    opt = torch.optim.AdamW(model.parameters(), lr=0.001)
    epochs = 18
    steps = 44
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=0.00012)
    cuts = np.arange(0.05, 0.951, 0.025)
    best = {}
    history = []
    print(device, len(train), len(val), flush=True)
    for ep in range(epochs):
        model.train()
        for _ in range(steps):
            x, y = samples(train, rng)
            x = torch.as_tensor(x, device=device).float()
            y = torch.as_tensor(y, device=device).long()
            light = torch.empty((*x.shape[:2], 1, 1, 1), device=device).uniform_(
                0.84, 1.16
            )
            tint = torch.empty((*x.shape[:3], 1, 1), device=device).uniform_(0.95, 1.05)
            x = (x * light * tint).clamp(0, 255)
            a, b = y[:, 0], y[:, 1]
            covers, changes = model(x[:, 0], x[:, 1])
            target = torch.cat((directed(a, b), directed(b, a)))
            weights = torch.where(
                target > 0,
                torch.tensor([3.0, 8.0], device=device)[None, :, None, None],
                1.0,
            )
            loss = F.cross_entropy(
                covers,
                torch.cat((a, b)),
                weight=torch.tensor([1.0, 1.0, 2.0], device=device),
            )
            loss += F.binary_cross_entropy_with_logits(changes, target, weight=weights)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        sched.step()
        model.eval()
        total = np.zeros((2, len(cuts), 3), np.int64)
        with torch.inference_mode():
            for imgs, labels in val:
                x = torch.as_tensor(imgs, device=device)
                p = scorer(x[:1], x[1:])[0].cpu().numpy()
                for j in range(2):
                    for i, t in enumerate(cuts):
                        total[j, i] += counts(p[j], p[j + 2], *labels, j + 1, t)
        results = {}
        for j, key in enumerate(("vegetation", "water")):
            candidates = [
                dict(threshold=float(t), **metrics(m)) for t, m in zip(cuts, total[j])
            ]
            eligible = [
                v for v in candidates if v["precision"] >= (0.64 if j == 0 else 0.50)
            ]
            pick = max(eligible or candidates, key=lambda v: v["f1"])
            rank = (bool(eligible), pick["f1"])
            if key not in best or rank > best[key][0]:
                best[key] = (rank, dict(epoch=ep + 1, **pick))
                torch.save(model.state_dict(), out / (key + ".pt"))
            results[key] = pick
        history.append(results)
        print(
            ep + 1,
            [
                (k, round(v["precision"], 3), round(v["recall"], 3))
                for k, v in results.items()
            ],
            flush=True,
        )
    for k in best:
        model.load_state_dict(torch.load(out / (k + ".pt"), weights_only=True))
        dummy = torch.zeros(1, 3, 256, 256, device=device, dtype=torch.uint8)
        torch.onnx.export(
            scorer.eval(),
            (dummy, dummy),
            out / (k + ".onnx"),
            input_names=["before", "after"],
            output_names=["scores"],
            opset_version=17,
        )
    result = dict(
        seed=731,
        epochs=epochs,
        steps=steps,
        training_tiles=len(train),
        validation_tiles=len(val),
        selection=added,
        history=history,
        selected={k: v[1] for k, v in best.items()},
    )
    (out / "training.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "extra", "out"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    run(a.base, a.extra, a.out)
