"""Development only. Fit two small RGB U-Net heads on the existing training cities.

No holdout files, production weights, or deployment configuration are modified.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F

import city_round_data as data
from evaluate_vegetation_regions import counts
from nvip_imagery.change_prediction import ChangeModelCatalog
from nvip_imagery.registration import warp


def conv(inputs, width):
    return nn.Sequential(
        nn.Conv2d(inputs, width, 3, padding=1, bias=False),
        nn.GroupNorm(4, width), nn.SiLU(),
        nn.Conv2d(width, width, 3, padding=1, bias=False),
        nn.GroupNorm(4, width), nn.SiLU(),
    )


class UNet(nn.Module):
    """Shared encoder, separate-date or Siamese decoder. Outputs date or direction logits."""

    def __init__(self, paired):
        super().__init__()
        self.paired = paired
        mult = 3 if paired else 1
        self.high = conv(3, 8)
        self.middle = conv(8, 16)
        self.low = conv(16, 32)
        self.up1 = conv(48 * mult, 16)
        self.up2 = conv(16 + 8 * mult, 8)
        self.out = nn.Conv2d(8, 3 if paired else 1, 1)

    def fuse(self, x):
        if not self.paired:
            return x
        a, b = x.chunk(2)
        return torch.cat([a, b, b - a], dim=1)

    def forward(self, a, b):
        h = self.high(torch.cat([a, b], dim=0))
        m = self.middle(F.avg_pool2d(h, 2))
        low = self.fuse(self.low(F.avg_pool2d(m, 2)))
        u = self.up1(torch.cat([F.interpolate(low, scale_factor=2), self.fuse(m)], 1))
        return self.out(self.up2(torch.cat([F.interpolate(u, scale_factor=2), self.fuse(h)], 1)))


def objective(logits, a, b, paired):
    if paired:
        labels = ((~a & b).long() + 2 * (a & ~b).long())
        nll = F.cross_entropy(logits, labels, reduction="none")
        prob = logits.softmax(1)[:, 1:]
        target = torch.stack([labels == 1, labels == 2], dim=1).float()
    else:
        target = torch.cat([a, b], dim=0).unsqueeze(1).float()
        nll = F.binary_cross_entropy_with_logits(logits, target, reduction="none")
        prob = logits.sigmoid()
    axes = (0, 2, 3)
    dice = (2 * (prob * target).sum(axes) + 1) / ((prob + target).sum(axes) + 1)
    return (nll * (1 - (-nll).exp()).square()).mean() + 0.25 * (1 - dice.mean())


def tensor(images, device):
    return torch.from_numpy(np.stack(images)).permute(0, 3, 1, 2).to(device).float() / 255


def train(images, masks, paired, seed, epochs):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = UNet(paired).to(images.device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002)
    for _ in range(epochs):
        order = rng.permutation(len(images))
        for start in range(0, len(images), 8):
            i = order[start:start + 8].tolist()
            x, y = rng.integers(0, 161, 2)
            pair = images[i, ..., y:y + 96, x:x + 96]
            target = masks[i, ..., y:y + 96, x:x + 96]
            if rng.random() < 0.5:
                pair, target = pair.flip(1), target.flip(1)
            if rng.random() < 0.5:
                pair, target = pair.flip(-1), target.flip(-1)
            a, b = pair.unbind(1)
            ma, mb = target.unbind(1)
            # A subset of unchanged observations receives one-date lighting perturbation.
            b, mb = b.clone(), mb.clone()
            b[:2], mb[:2] = a[:2], ma[:2]
            gains = torch.from_numpy(rng.uniform(.83, 1.14, (len(i), 3, 1, 1))).to(b)
            b = (b * gains).clamp(0, 1)
            optimizer.zero_grad(set_to_none=True)
            loss = objective(model(a, b), ma, mb, paired)
            loss.backward()
            optimizer.step()
    return model.eval()


@torch.inference_mode()
def predict(model, pair):
    logits = model(*pair.chunk(2))
    if model.paired:
        return logits.argmax(1)[0].cpu().numpy().astype("uint8")
    return data.flags(*(logits[:, 0] >= 0).cpu().numpy())


def metrics(rows):
    if not rows:
        return None
    c = np.array(rows, dtype=np.int64).sum(0).tolist()
    a, b, g, d, e, l, hit, changed, fp, stable = c

    def ratio(num, den):
        return num / den if den else None

    return dict(counts=c, gain_precision=ratio(a, b), gain_recall=ratio(a, g),
                loss_precision=ratio(d, e), loss_recall=ratio(d, l),
                directional_f1=ratio(2 * (a + d), b + g + e + l),
                localization_recall=ratio(hit, changed), stable_false_rate=ratio(fp, stable))


def inspect_groups(cohorts):
    train, val = (set(map(data.city, cohorts[k])) for k in ("train", "validation"))
    if not train or not val or train & val:
        raise ValueError("Empty or overlapping development cities")
    return len(train), len(val)


def cases(folder, names):
    for name in names:
        (a, b), (ma, mb) = data.images(folder, name)
        yield name, "observed", a, b, data.flags(ma, mb)
        for tag, shifted in (("shadow", data.shadow(a)), ("shift2", np.roll(a, 2, axis=1))):
            yield name, tag, a, shifted, np.zeros_like(ma, dtype=np.uint8)


def paired_intervals(city_rows):
    """Paired 95% intervals, resampling cities together across all seeds."""
    arms = {}
    order = sorted(city_rows["production"][0])
    indices = np.random.default_rng(20261215).integers(len(order), size=(2000, len(order)))
    for arm, seeds in city_rows.items():
        samples = []
        for cities in seeds:
            if sorted(cities) != order:
                raise ValueError("Different validation cities")
            totals = np.array([cities[k] for k in order])[indices].sum(axis=1)
            samples.append(2 * (totals[:, 0] + totals[:, 3]) / totals[:, [1, 2, 4, 5]].sum(axis=1))
        arms[arm] = np.mean(samples, axis=0)
    return {k: np.quantile(v - arms["production"], [.025, .975]).tolist()
            for k, v in arms.items() if k != "production"}


def run(args):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    device = "cuda" if torch.cuda.is_available() else "cpu"
    root = args.archive / "city-cover-78"
    cohorts = data.read(root / "cohorts.json")
    cities = inspect_groups(cohorts)
    records = [data.images(root / "train", n) for n in cohorts["train"]]
    images = tensor([a for pair, _ in records for a in pair], device).view(-1, 2, 3, 256, 256)
    masks = torch.from_numpy(np.asarray([m for _, m in records])).to(device)
    summary = dict(development_only=True, torch=torch.__version__, device=device, cities=cities,
                   epochs=args.epochs, seed_list=list(data.SEEDS), cohort_sha256=data.sha(root / "cohorts.json"),
                   arrays_sha256=hashlib.sha256(np.asarray([x for x, _ in records]).tobytes() +
                   np.asarray([m for _, m in records]).tobytes()).hexdigest(), metrics=[])
    catalog = ChangeModelCatalog()
    model = catalog.select(catalog.default).pipeline
    prepared = []
    print("Preparing common registration and gate", flush=True)
    # The archive stores validation and test assets together. Use only the validation list.
    for name, panel, a, b, truth in cases(root / "test", cohorts["validation"]):
        tic = time.perf_counter()
        prod, valid, _, info, reason = model.run(Image.fromarray(a), Image.fromarray(b))
        ms = (time.perf_counter() - tic) * 1e3
        shift = info["shift_px"]
        second = warp(b, *shift) if info["mode_used"] == "registered_predicted" and shift is not None else b
        # A convolution can otherwise propagate outside-footprint disagreement
        # into supported pixels. Equalize only pixels excluded from scoring.
        common = np.where(valid[..., None], second, a)
        prepared.append((name, panel, tensor([a, second], device), tensor([a, common], device),
                         truth, valid, reason, prod, ms))

    city_rows = {}

    def evaluate(arm, seed, net):
        for group in ("observed", "shift2", "shadow"):
            rows, answered, times = [], [], []
            cities = {}
            for name, panel, raw, common, truth, valid, reason, prod, ms in prepared:
                pair = common if arm.endswith("_common") else raw
                if group != panel:
                    continue
                tic = time.perf_counter()
                bits = np.zeros_like(truth) if reason else (predict(net, pair) if net else prod)
                times.append(ms + 1000 * (time.perf_counter() - tic))
                c = counts(bits, truth, np.ones_like(valid, bool), valid)
                row = c["gain"] + c["loss"] + c["localization"] + c["stable"]
                city = data.city(name)
                cities[city] = cities.get(city, np.zeros(len(row), dtype=np.int64)) + row
                rows.append(row)
                if reason is None:
                    answered.append(row)
            if group == "observed":
                city_rows.setdefault(arm, []).append(cities)
            summary["metrics"].append(dict(arm=arm, seed=seed, group=group, pairs=len(rows),
                answered=len(answered), all_pairs=metrics(rows), answered_only=metrics(answered),
                median_replay_ms=float(np.median(times))))
        print(arm, seed, summary["metrics"][-3]["all_pairs"], flush=True)

    evaluate("production", None, None)
    for seed in data.SEEDS:
        for paired in (False, True):
            net = train(images, masks, paired, seed, args.epochs)
            arm = "siamese" if paired else "per_date"
            evaluate(arm, seed, net)
            evaluate(arm + "_common", seed, net)
    summary["paired_directional_f1_gain_95"] = paired_intervals(city_rows)
    args.output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--epochs", type=int, default=24)
    run(parser.parse_args())
