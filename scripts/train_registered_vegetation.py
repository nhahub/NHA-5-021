"""Fit a paired vegetation CNN with boundary weighting and unchanged misregistration negatives."""

import argparse
from hashlib import sha256
from pathlib import Path
import json
import cv2
import numpy as np
import torch
from torch.nn import functional as F
from robustness_data import SEED, partition, example
from train_context_change import PairedCover, Scores
from nvip_imagery.registration import warp


def train(root, out, mode, *, shift_observations=True):
    out.mkdir(exist_ok=True, parents=True)
    rng = np.random.default_rng(SEED)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    dataset = [example(root, row) for row in partition("train")]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = PairedCover().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.001)
    negatives = 0
    for step in range(480):
        batch = []
        for _ in range(8):
            imgs, valid, old, new = dataset[rng.integers(len(dataset))]
            y, x = rng.integers(161, size=2)
            cut = np.s_[y : y + 96, x : x + 96]
            a, b = imgs[0][cut], imgs[1][cut]
            ca, cb = old[cut], new[cut]
            mask = valid[cut].copy()
            if rng.random() < 0.35:
                negatives += 1
                cb = ca
                b = a.copy()
                dx, dy = rng.uniform(-3, 3, 2)
                if rng.random() < 0.5:
                    dx, dy = np.round([dx, dy])
                if shift_observations:
                    b = warp(b, dx, dy)
                mask &= warp(mask.astype(np.float32), dx, dy) > 0.999
                if mode != "alignment":
                    from robustness_light import augment

                    b = augment(b, rng)
            if mode == "normalized":
                from nvip_imagery.lighting import normalize

                b = normalize(a, b, mask)
            edge = np.zeros(mask.shape, bool)
            for cover in (ca, cb):
                veg = (cover == 1).astype(np.uint8)
                edge |= cv2.dilate(veg, np.ones((5, 5), np.uint8)) != cv2.erode(
                    veg, np.ones((5, 5), np.uint8)
                )
            batch.append((a, b, ca, cb, mask, edge))
        a, b, ca, cb, mask, edge = [
            torch.as_tensor(np.stack(v), device=device) for v in zip(*batch)
        ]
        cover, logits = model(a.permute(0, 3, 1, 2), b.permute(0, 3, 1, 2))
        target = torch.cat((ca, cb)).long()
        cover_loss = F.cross_entropy(cover, target, reduction="none")
        cm = mask.repeat(2, 1, 1)
        f = (ca != 1) & (cb == 1)
        r = (cb != 1) & (ca == 1)
        t = torch.cat((f, r)).float()
        weight = (1 + edge.float()).repeat(2, 1, 1) * cm * (1 + 3 * t)
        change_loss = F.binary_cross_entropy_with_logits(
            logits[:, 0], t, weight=weight, reduction="sum"
        )
        loss = (cover_loss * cm).sum() / cm.sum().clamp_min(
            1
        ) + change_loss / weight.sum().clamp_min(1)
        opt.zero_grad()
        loss.backward()
        opt.step()
        if step == 319:
            for group in opt.param_groups:
                group["lr"] *= 0.25
    dummy = torch.zeros((1, 3, 256, 256), dtype=torch.uint8, device=device)
    path = out / (mode + ".onnx")
    torch.onnx.export(
        Scores(model).eval(),
        (dummy, dummy),
        path,
        input_names=["before", "after"],
        output_names=["scores"],
        opset_version=17,
    )
    evidence = dict(
        seed=SEED,
        training_pairs=len(dataset),
        steps=480,
        batch_size=8,
        unchanged_augmented_crops=negatives,
        mode=mode,
        shift_observations=shift_observations,
        weights_sha256=sha256(path.read_bytes()).hexdigest(),
    )
    (out / (mode + "-fit.json")).write_text(json.dumps(evidence, indent=2))
    print(evidence, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("mode", choices=["alignment", "augmented", "normalized"])
    a = p.parse_args()
    train(a.root, a.out, a.mode)
