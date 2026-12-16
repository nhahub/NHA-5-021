"""Train a symmetric construction/demolition segmenter using all screened training pairs."""

import argparse
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from prepare_full_buildings import MANIFEST, ROOT, SIDE, VIEWS, digest
from torch import nn
from torch.nn import functional as F
from train_high_resolution_buildings import UNet, objective, unpack


class DirectedNet(UNet):
    """Shared weights enforce that reversing the dates interchanges gain and loss."""

    def __init__(self):
        super().__init__(True)
        self.context = nn.Sequential(
            *[
                nn.Sequential(
                    nn.Conv2d(32, 32, 3, dilation=d, padding=d, bias=False), nn.GroupNorm(4, 32), nn.SiLU()
                )
                for d in (1, 2, 4, 1)
            ]
        )
        self.out = nn.Conv2d(8, 2, 1)

    def fuse(self, x):
        u, v = x.chunk(2)
        r = torch.cat([v, u])
        return torch.cat([x, r, r - x], 1)

    def forward(self, a, b):
        h = self.high(torch.cat([a, b]))
        m = self.middle(F.avg_pool2d(h, 2))
        low = self.low(F.avg_pool2d(m, 2))
        f = self.fuse(low + self.context(low))
        u = self.up1(torch.cat([F.interpolate(f, scale_factor=2), self.fuse(m)], 1))
        pred = self.out(self.up2(torch.cat([F.interpolate(u, scale_factor=2), self.fuse(h)], 1)))
        first, last = pred.chunk(2)
        return torch.stack([0.5 * (first[:, 0] + last[:, 0]), first[:, 1], last[:, 1]], dim=1)


def checked_index(cache):
    raw = (cache / "index.json").read_bytes()
    data = json.loads(raw)
    rows = data["rows"]
    if len(rows) + len(data["excluded"]) != 4509 or data["manifest"] != MANIFEST:
        raise ValueError("Unexpected inventory")
    seen = set()
    for row in rows:
        hashes = set(row["sha256"])
        if seen & hashes or row["split"] not in ("train", "val"):
            raise ValueError("Shared date or reserved partition")
        seen.update(hashes)
    return data, digest(raw)


def samples(cache, rows, source):
    selected = [r for r in rows if r["split"] == "train" and r["source"] == source]
    result = np.empty((len(selected), VIEWS, SIDE, SIDE, 7), np.uint8)
    handles = {}
    try:
        for row, block in zip(selected, result, strict=True):
            path = cache / row["file"]
            if path not in handles:
                handles[path] = path.open("rb")
            f = handles[path]
            f.seek(row["offset"])
            if f.readinto(block) != block.nbytes or digest(block) != row["digest"]:
                raise ValueError("Training cache mismatch")
    finally:
        for handle in handles.values():
            handle.close()
    return result


def schedule(n, rng):
    # One crop from every training image per pass. Six passes consume all six views.
    order = np.stack([rng.permutation(VIEWS) for _ in range(n)])
    for epoch in range(VIEWS):
        ids = rng.permutation(n)
        yield ids, order[ids, epoch]


def fit(model, pool, rng, binary, device):
    opt = torch.optim.AdamW(model.parameters(), lr=0.002, weight_decay=0.01)
    decay = torch.optim.lr_scheduler.CosineAnnealingLR(opt, VIEWS, eta_min=0.00025)
    model.train()
    for epoch, (ids, views) in enumerate(schedule(len(pool), rng)):
        for pos in range(0, len(ids), 8):
            batch = pool[ids[pos : pos + 8], views[pos : pos + 8]]
            batch = np.rot90(batch, int(rng.integers(4)), axes=(1, 2))
            if rng.random() < 0.5:
                batch = batch[:, :, ::-1]
            a, b, y = unpack(batch.copy(), device)
            if rng.random() < 0.25:
                use = torch.from_numpy(rng.uniform(0.88, 1.12, (len(batch), 3, 1, 1))).to(a)
                b = (b * use).clamp(0, 1)
            if len(batch) > 1 and pos % 32 == 0:
                # Extra shifted no-change example. Never replace a screened sample.
                extra = a[:1].roll(int(rng.integers(-2, 3)), dims=3)
                label = torch.zeros_like(y[:1])
                label[:, :, :2] = label[:, :, -2:] = 255
                a, b, y = torch.cat([a, a[:1]]), torch.cat([b, extra]), torch.cat([y, label])
            opt.zero_grad(set_to_none=True)
            loss = objective(model(a, b), y, binary)
            loss.backward()
            opt.step()
        decay.step()
        if not torch.isfinite(loss):
            raise ValueError("Nonfinite loss")
        print(
            "binary" if binary else "direction",
            epoch + 1,
            len(ids),
            round(float(loss.detach()), 5),
            flush=True,
        )


def train(root):
    cache = root / "silver/full"
    data, sha = checked_index(cache)
    rows = data["rows"]
    out = root / "full-training"
    out.mkdir(exist_ok=True)
    summary = {
        "input_sha256": sha,
        "manifest": MANIFEST,
        "excluded": data["excluded"],
        "sizes": dict(Counter(r["source"] + "/" + r["split"] for r in rows)),
        "counts": {},
        "views": VIEWS,
        "torch": torch.__version__,
        "fits": [],
    }
    for split in summary["sizes"]:
        summary["counts"][split] = np.sum(
            [r["counts"] for r in rows if r["source"] + "/" + r["split"] == split], axis=0
        ).tolist()
    print(summary["sizes"], flush=True)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    device = "cuda" if torch.cuda.is_available() else "cpu"
    summary["device"] = torch.cuda.get_device_name() if device == "cuda" else device
    binary = samples(cache, rows, "levir")
    paired = samples(cache, rows, "s2looking")
    print("Training cache verified", len(binary), len(paired), flush=True)
    for seed in (41, 42, 43):
        torch.manual_seed(seed)
        rng = np.random.default_rng(seed)
        if device == "cuda":
            torch.cuda.reset_peak_memory_stats()
        model = DirectedNet().to(device)
        started = time.perf_counter()
        print("Seed", seed, flush=True)
        fit(model, binary, rng, True, device)
        fit(model, paired, rng, False, device)
        file = out / f"building-{seed}.pt"
        torch.save(model.state_dict(), file)
        summary["fits"].append(
            {
                "seed": seed,
                "seconds": time.perf_counter() - started,
                "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
                "peak_cuda_bytes": torch.cuda.max_memory_allocated() if device == "cuda" else None,
            }
        )
        (out / "fit.json").write_text(json.dumps(summary, indent=1) + "\n")
        print(summary["fits"][-1], flush=True)
        del model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    if args.root.resolve().is_relative_to(ROOT):
        parser.error("Use an external training directory")
    train(args.root)
