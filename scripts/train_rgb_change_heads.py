"""Fit a paired pixel classifier on fixed RGB encoders and the DynamicEarthNet training locations."""
import argparse
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import timm

from fetch_pair_backbones import TRANSFER_SOURCES
from train_yolo_pair_change import INDEX, ROOT, load_rows, save_json
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.yolo_pairs import digest, reference_pair

ARCH = {"flair": "resnet34", "mobile": "mobilenetv3_large_100", "efficient": "efficientnet_b0"}
INPUT = 512
GRID = 256
SEED = 42


class RGBTransfer(nn.Module):
    """Shared frozen encoder, per-date RGB and multiscale texture, signed temporal difference."""

    def __init__(self, name, weights):
        super().__init__()
        if digest(weights) != TRANSFER_SOURCES[name][3]:
            raise ValueError(f"Unexpected {name} source checksum")
        self.encoder = timm.create_model(ARCH[name], pretrained=False, features_only=True, out_indices=(1, 2, 3))
        state = torch.load(weights, weights_only=True, map_location="cpu")
        state = state.get("state_dict", state)
        # IGN stores the encoder inside its land-cover segmenter. Match the complete
        # feature extractor by name and shape, including batch normalization statistics.
        prefix = "model.seg_model.encoder." if name == "flair" else ""
        self.encoder.load_state_dict({key: state[prefix + key] for key in self.encoder.state_dict()}, strict=True)
        for param in self.encoder.parameters():
            param.requires_grad_(False)
        self.encoder.eval()
        channels = self.encoder.feature_info.channels()
        for level, count in enumerate(channels):
            # Keep up to 40 evenly distributed channels per scale for a small CPU service.
            indices = torch.linspace(0, count - 1, min(count, 40)).round().long()
            self.register_buffer(f"indices_{level}", indices)
        means, stds = ([105.08, 110.87, 101.82], [52.17, 45.38, 44.0]) if name == "flair" else (
            [0.485 * 255, 0.456 * 255, 0.406 * 255], [0.229 * 255, 0.224 * 255, 0.225 * 255])
        self.register_buffer("mean", torch.tensor(means).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(stds).view(1, 3, 1, 1))
        width = 2 * (3 + sum(min(count, 40) for count in channels))
        self.head = nn.Sequential(nn.BatchNorm1d(width), nn.Linear(width, 80), nn.ReLU(),
                                  nn.Linear(80, 48), nn.ReLU(), nn.Linear(48, 3))

    def features(self, pair):
        rgb = (pair.float() - self.mean) / self.std
        levels = self.encoder(rgb.contiguous(memory_format=torch.channels_last))
        size = levels[0].shape[-2:]
        parts = [F.avg_pool2d(rgb, kernel_size=4)]
        for level, tensor in enumerate(levels):
            selected = tensor.index_select(1, getattr(self, f"indices_{level}"))
            parts.append(F.interpolate(selected, size=size, mode="bilinear", align_corners=False))
        return torch.cat(parts, dim=1)

    def classify(self, features):
        first, second = features.unbind(0)
        ordered = torch.stack((torch.cat((first, first - second), dim=-1),
                               torch.cat((second, second - first), dim=-1)))
        return self.head(ordered.flatten(0, 1)).reshape(2, -1, 3)

    def forward(self, pair):
        features = self.features(pair)
        height, width = features.shape[-2:]
        logits = self.classify(features.flatten(2).transpose(1, 2))
        logits = logits.transpose(1, 2).reshape(2, 3, height, width)
        return F.interpolate(logits, size=(GRID, GRID), mode="bilinear", align_corners=False)


def train(sources, output, device):
    rows = [r for r in load_rows() if r["split"] == "train"]
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    rng = np.random.default_rng(SEED)
    models = {k: RGBTransfer(k, sources / (k + ".pth")).eval().to(device) for k in ARCH}
    samples = {k: [] for k in models}
    targets = []
    for i, row in enumerate(rows):
        pair, labels = reference_pair(ROOT, row, INPUT)
        # Pixel centers on the stride-four feature grid coincide with this nearest label.
        labels = labels[:, 2::4, 2::4].reshape(2, -1)
        valid = np.flatnonzero((labels != 255).all(0))
        if not len(valid):
            continue
        changed = valid[labels[0, valid] != labels[1, valid]]
        idx = np.concatenate((rng.choice(valid, 384), rng.choice(changed if len(changed) else valid, 128)))
        targets.append(torch.from_numpy(labels[:, idx].copy()))
        images = torch.from_numpy(pair).to(device)
        with torch.no_grad():
            for name, model in models.items():
                features = model.features(images).flatten(2)[:, :, idx].transpose(1, 2)
                samples[name].append(features.half().cpu())
        if (i + 1) % 100 == 0:
            print(f"Encoded {i + 1}/{len(rows)} training pairs", flush=True)

    target = torch.cat(targets, dim=1).long().to(device)
    for name, model in models.items():
        torch.manual_seed(SEED)
        x = torch.cat(samples.pop(name), dim=1)
        head = model.head.train()
        optimizer = torch.optim.AdamW(head.parameters(), lr=0.001, weight_decay=0.001)
        schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, 16, eta_min=0.0001)
        # Sampling already upweights changed cells. Use an unweighted per-date loss
        # to avoid teaching the model to call every dark patch a rare cover class.
        for epoch in range(16):
            perm = torch.randperm(x.shape[1])
            for indices in perm.split(4096):
                scores = model.classify(x[:, indices].to(device, dtype=torch.float32))
                loss = F.cross_entropy(scores.reshape(-1, 3), target[:, indices].reshape(-1))
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
            schedule.step()
        torch.save(head.cpu().eval().state_dict(), output / f"{name}-head.pt")
        print(f"Fitted {name} on {x.shape[1]} paired samples", flush=True)
    save_json(output / "training.json", dict(seed=SEED, train_pairs=len(rows), train_locations=len({r["aoi"] for r in rows}),
              paired_samples=target.shape[1], input_size=INPUT, epochs=16, index_sha256=digest(INDEX),
              torch=str(torch.__version__), timm=timm.__version__, device=str(device),
              sources={k: dict(repo=v[0], revision=v[1], sha256=v[3], head_sha256=digest(output / f"{k}-head.pt"))
                       for k, v in TRANSFER_SOURCES.items()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--allow-unverified-quality", action="store_true")
    args = parser.parse_args()
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    args.out.mkdir(parents=True, exist_ok=False)
    train(args.sources, args.out, torch.device(args.device))
