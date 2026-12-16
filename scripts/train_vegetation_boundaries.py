"""Boundary-weighted, per-date training for the city development benchmark."""

import numpy as np
import torch
from evaluate_vegetation_unets import UNet, objective
from torch.nn import functional as F


def edge_band(mask):
    truth = mask.float().unsqueeze(1)
    return F.max_pool2d(truth, 5, 1, 2) + F.max_pool2d(-truth, 5, 1, 2)


def boundary_loss(logits, ma, mb, weight, temporal):
    full = objective(logits, ma, mb, False)
    y = torch.cat([ma, mb], dim=0)
    band = edge_band(y)
    target = y.float().unsqueeze(1)
    ce = F.binary_cross_entropy_with_logits(logits, target, reduction="none")
    focus = (ce * (1 - (-ce).exp()).square() * band).sum() / band.sum().clamp_min(1)
    result = full + weight * focus
    if temporal:
        # Penalize signed date discrepancies, emphasizing true direction on changed cells.
        early, late = logits[:, 0].sigmoid().chunk(2)
        delta = mb.float() - ma.float()
        residual = (late - early - delta).square()
        result = result + 0.18 * (residual * (1 + 3 * delta.abs())).mean()
    return result


def train_edge(images, masks, seed, epochs, temporal):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = UNet(False).to(images.device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002)
    for _ in range(epochs):
        order = rng.permutation(len(images))
        for start in range(0, len(images), 8):
            ids = order[start : start + 8].tolist()
            x, y = rng.integers(0, 161, 2)
            pair = images[ids, ..., y : y + 96, x : x + 96]
            labels = masks[ids, ..., y : y + 96, x : x + 96]
            for axis in (1, -1):
                if rng.random() < 0.5:
                    pair, labels = pair.flip(axis), labels.flip(axis)
            a, b = pair.unbind(1)
            ma, mb = labels.unbind(1)
            b, mb = b.clone(), mb.clone()
            b[:2], mb[:2] = a[:2], ma[:2]
            gains = torch.from_numpy(rng.uniform(0.83, 1.14, (len(ids), 3, 1, 1))).to(b)
            optimizer.zero_grad(set_to_none=True)
            loss = boundary_loss(model(a, (b * gains).clamp(0, 1)), ma, mb, 0.75, temporal)
            loss.backward()
            optimizer.step()
    return model.eval()


class Consensus(torch.nn.Module):
    """Logit averaging with optional horizontal and vertical flip inference."""

    paired = False

    def __init__(self, models, augment=False):
        super().__init__()
        self.models = torch.nn.ModuleList(models)
        self.augment = augment

    def forward(self, a, b):
        def average(x, y):
            return torch.stack([m(x, y) for m in self.models]).mean(0)

        logits = average(a, b)
        if not self.augment:
            return logits
        return (logits + sum(average(a.flip(axis), b.flip(axis)).flip(axis) for axis in (-2, -1))) / 3
