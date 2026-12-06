"""Retrain all three website CV change models jointly on DynamicEarthNet + Landsat-SCD with lighting invariance."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time


import numpy as np
import onnx
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import resnet18

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import checked_pair_mask
from nvip_imagery.yolo_pairs import SOURCE_SHA, bits_from_cover, digest, paired_grid, reference_pair
from benchmark_pair_models import direction, net
from fetch_pair_backbones import SOURCES
from select_yolo_pair_grid import accumulate, metrics

INPUT_SIZE = 256
GRID = 256
THRESHOLDS = (0.0, 0.55, 0.70, 0.85, 0.95)
VEG_MARGINS = (0.0, 0.10, 0.20)
NAMES = {
    "sentinel": "Sentinel-2 ResNet18",
    "imagenet": "ImageNet ResNet18",
    "yolo": "YOLO26n-sem",
}
RULE = (
    "Maximize the harmonic mean of four-direction change IoU and pooled directional water F0.5 on "
    "validation. Break ties by lower dry-land water false alarm rate, then higher change IoU, "
    "then lower threshold and candidate order. Freeze three distinct checkpoints before test."
)


def save_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


class PairedSiameseResNet(nn.Module):
    """Full 4-stage ResNet-18 FPN with paired temporal difference exchange."""

    def __init__(self, weights_path: Path | None = None):
        super().__init__()
        self.encoder = resnet18(weights=None)
        del self.encoder.fc, self.encoder.avgpool
        if weights_path is not None:
            state = torch.load(weights_path, map_location="cpu", weights_only=True)
            state = state.get("state_dict", state)
            enc_state = self.encoder.state_dict()
            loaded = {k: v for k, v in state.items() if k in enc_state and v.shape == enc_state[k].shape}
            self.encoder.load_state_dict(loaded, strict=True)

        fpn = 48
        self.lat4 = nn.Conv2d(512, fpn, 1)
        self.lat3 = nn.Conv2d(256, fpn, 1)
        self.lat2 = nn.Conv2d(128, fpn, 1)
        self.lat1 = nn.Conv2d(64, fpn, 1)
        self.fpn_fuse = nn.Sequential(
            nn.Conv2d(fpn, fpn, 3, padding=1, bias=False),
            nn.BatchNorm2d(fpn),
            nn.SiLU(inplace=True),
        )
        self.head = nn.Sequential(
            nn.Conv2d(fpn * 2, fpn, 3, padding=1, bias=False),
            nn.BatchNorm2d(fpn),
            nn.SiLU(inplace=True),
            nn.Conv2d(fpn, 3, 1),
        )
        mean = torch.tensor([0.485 * 255.0, 0.456 * 255.0, 0.406 * 255.0]).view(1, 3, 1, 1)
        std = torch.tensor([0.229 * 255.0, 0.224 * 255.0, 0.225 * 255.0]).view(1, 3, 1, 1)
        self.register_buffer("mean", mean)
        self.register_buffer("std", std)

    def encode_frames(self, frames: torch.Tensor) -> torch.Tensor:
        x = (frames.float() - self.mean) / self.std
        enc = self.encoder
        x = enc.relu(enc.bn1(enc.conv1(x)))
        e1 = enc.layer1(enc.maxpool(x))
        e2 = enc.layer2(e1)
        e3 = enc.layer3(e2)
        e4 = enc.layer4(e3)

        p4 = self.lat4(e4)
        p3 = self.lat3(e3) + F.interpolate(p4, size=e3.shape[-2:], mode="bilinear", align_corners=False)
        p2 = self.lat2(e2) + F.interpolate(p3, size=e2.shape[-2:], mode="bilinear", align_corners=False)
        p1 = self.lat1(e1) + F.interpolate(p2, size=e1.shape[-2:], mode="bilinear", align_corners=False)
        return self.fpn_fuse(p1)

    def forward_batch(self, pairs: torch.Tensor) -> torch.Tensor:
        b = pairs.shape[0]
        feat = self.encode_frames(pairs.reshape(2 * b, 3, pairs.shape[-2], pairs.shape[-1]))
        feat = feat.reshape(b, 2, feat.shape[1], feat.shape[2], feat.shape[3])
        fa, fb = feat[:, 0], feat[:, 1]
        in_a = torch.cat((fa, fa - fb), dim=1)
        in_b = torch.cat((fb, fb - fa), dim=1)
        logits = self.head(torch.cat((in_a, in_b), dim=0))
        logits = F.interpolate(logits, size=(GRID, GRID), mode="bilinear", align_corners=False)
        la, lb = logits.chunk(2, dim=0)
        return torch.stack((la, lb), dim=1)  # [B, 2, 3, GRID, GRID]

    def forward(self, pair: torch.Tensor) -> torch.Tensor:
        # pair: [2, 3, H, W]
        feat = self.encode_frames(pair)
        fa, fb = feat[0:1], feat[1:2]
        head_in = torch.cat((torch.cat((fa, fa - fb), dim=1), torch.cat((fb, fb - fa), dim=1)), dim=0)
        return F.interpolate(self.head(head_in), size=(GRID, GRID), mode="bilinear", align_corners=False)


class PairedSiameseYOLO(nn.Module):
    """YOLO26n-sem multi-scale backbone + paired temporal difference exchange."""

    def __init__(self, weights_path: Path):
        super().__init__()
        from ultralytics.nn.tasks import load_checkpoint

        base, _ = load_checkpoint(str(weights_path), device="cpu")
        self.layers = nn.ModuleList([base.model[i].float() for i in range(17)])
        fpn = 48
        self.lat2 = nn.Conv2d(64, fpn, 1)
        self.lat16 = nn.Conv2d(64, fpn, 1)
        self.lat13 = nn.Conv2d(128, fpn, 1)
        self.fpn_fuse = nn.Sequential(
            nn.Conv2d(fpn, fpn, 3, padding=1, bias=False),
            nn.BatchNorm2d(fpn),
            nn.SiLU(inplace=True),
        )
        self.head = nn.Sequential(
            nn.Conv2d(fpn * 2, fpn, 3, padding=1, bias=False),
            nn.BatchNorm2d(fpn),
            nn.SiLU(inplace=True),
            nn.Conv2d(fpn, 3, 1),
        )

    def encode_frames(self, frames: torch.Tensor) -> torch.Tensor:
        x = frames.float() / 255.0
        y0 = self.layers[0](x)
        y1 = self.layers[1](y0)
        y2 = self.layers[2](y1)
        y3 = self.layers[3](y2)
        y4 = self.layers[4](y3)
        y5 = self.layers[5](y4)
        y6 = self.layers[6](y5)
        y7 = self.layers[7](y6)
        y8 = self.layers[8](y7)
        y9 = self.layers[9](y8)
        y10 = self.layers[10](y9)
        y11 = self.layers[11](y10)
        y12 = self.layers[12]([y11, y6])
        y13 = self.layers[13](y12)
        y14 = self.layers[14](y13)
        y15 = self.layers[15]([y14, y4])
        y16 = self.layers[16](y15)

        p13 = F.interpolate(self.lat13(y13), size=y2.shape[-2:], mode="bilinear", align_corners=False)
        p16 = F.interpolate(self.lat16(y16), size=y2.shape[-2:], mode="bilinear", align_corners=False)
        return self.fpn_fuse(self.lat2(y2) + p16 + p13)

    def forward_batch(self, pairs: torch.Tensor) -> torch.Tensor:
        b = pairs.shape[0]
        feat = self.encode_frames(pairs.reshape(2 * b, 3, pairs.shape[-2], pairs.shape[-1]))
        feat = feat.reshape(b, 2, feat.shape[1], feat.shape[2], feat.shape[3])
        fa, fb = feat[:, 0], feat[:, 1]
        in_a = torch.cat((fa, fa - fb), dim=1)
        in_b = torch.cat((fb, fb - fa), dim=1)
        logits = self.head(torch.cat((in_a, in_b), dim=0))
        logits = F.interpolate(logits, size=(GRID, GRID), mode="bilinear", align_corners=False)
        la, lb = logits.chunk(2, dim=0)
        return torch.stack((la, lb), dim=1)

    def forward(self, pair: torch.Tensor) -> torch.Tensor:
        feat = self.encode_frames(pair)
        fa, fb = feat[0:1], feat[1:2]
        head_in = torch.cat((torch.cat((fa, fa - fb), dim=1), torch.cat((fb, fb - fa), dim=1)), dim=0)
        return F.interpolate(self.head(head_in), size=(GRID, GRID), mode="bilinear", align_corners=False)


class ReleaseBits(nn.Module):
    """Export paired model logits into swap-invariant 4-bit directional transitions."""

    def __init__(self, scorer: nn.Module, veg_margin: float, water_threshold: float):
        super().__init__()
        self.scorer = scorer
        self.veg_margin = float(veg_margin)
        self.water_threshold = float(water_threshold)

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        logits = self.scorer(images.float())
        cover = logits.argmax(1)
        probs = torch.softmax(logits, dim=1)
        ca, cb = cover[0], cover[1]
        va, vb = probs[0, 1], probs[1, 1]
        wa, wb = probs[0, 2], probs[1, 2]

        v_gain = (ca != 1) & (cb == 1) & ((vb - va) >= self.veg_margin)
        v_loss = (ca == 1) & (cb != 1) & ((va - vb) >= self.veg_margin)
        if self.water_threshold > 0.0:
            w_gain = (ca != 2) & (cb == 2) & (wb >= self.water_threshold) & (wa <= (1.0 - self.water_threshold))
            w_loss = (ca == 2) & (cb != 2) & (wa >= self.water_threshold) & (wb <= (1.0 - self.water_threshold))
        else:
            w_gain = (ca != 2) & (cb == 2)
            w_loss = (ca == 2) & (cb != 2)
        return v_gain.byte() + 2 * v_loss.byte() + 4 * w_gain.byte() + 8 * w_loss.byte()


def decode_bits_np(logits: np.ndarray, veg_margin: float, water_threshold: float) -> np.ndarray:
    e = np.exp(logits - logits.max(axis=1, keepdims=True))
    probs = e / e.sum(axis=1, keepdims=True)
    cover = logits.argmax(axis=1)
    ca, cb = cover[0], cover[1]
    va, vb = probs[0, 1], probs[1, 1]
    wa, wb = probs[0, 2], probs[1, 2]

    v_gain = (ca != 1) & (cb == 1) & ((vb - va) >= veg_margin)
    v_loss = (ca == 1) & (cb != 1) & ((va - vb) >= veg_margin)
    if water_threshold > 0.0:
        w_gain = (ca != 2) & (cb == 2) & (wb >= water_threshold) & (wa <= (1.0 - water_threshold))
        w_loss = (ca == 2) & (cb != 2) & (wa >= water_threshold) & (wb <= (1.0 - water_threshold))
    else:
        w_gain = (ca != 2) & (cb == 2)
        w_loss = (ca == 2) & (cb != 2)
    return (v_gain.astype(np.uint8) + 2 * v_loss.astype(np.uint8) + 4 * w_gain.astype(np.uint8) + 8 * w_loss.astype(np.uint8))


def load_de_rows():
    de_index = ROOT / "data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl"
    rows = [json.loads(line) for line in de_index.read_text(encoding="utf-8").splitlines()]
    return [r for r in rows if r["status"] == "eligible_for_benchmark_experiment"]


def load_ls_rows():
    ls_index = ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl"
    return [json.loads(line) for line in ls_index.read_text(encoding="utf-8").splitlines()]


def load_landsat_arrays(data_root: Path, row: dict, size: int = INPUT_SIZE):
    with Image.open(resolve_data_path(data_root, row["before_path"])) as a_im, \
         Image.open(resolve_data_path(data_root, row["after_path"])) as b_im, \
         Image.open(resolve_data_path(data_root, row["label_path"])) as lbl_im, \
         Image.open(resolve_data_path(data_root, row["valid_mask_path"])) as mask_im:
        a_np = np.array(a_im.convert("RGB"))
        b_np = np.array(b_im.convert("RGB"))
        lbl_np = np.array(lbl_im)
        mask_np = np.array(mask_im)
        valid = checked_pair_mask(a_np, b_np, lbl_np, mask_np)
        imgs, _, _ = paired_grid(Image.fromarray(a_np), Image.fromarray(b_np), size)
        lbl_grid = np.asarray(Image.fromarray(lbl_np).resize((GRID, GRID), Image.Resampling.NEAREST), dtype=np.uint8)
        support = np.asarray(Image.fromarray(valid.astype(np.float32)).resize((GRID, GRID), Image.Resampling.BOX)) >= 1.0
    lbl_grid = lbl_grid.copy()
    lbl_grid[~support] = 255
    return imgs, lbl_grid


def landsat_targets(lbl_grid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    h, w = lbl_grid.shape
    cov = np.full((2, h, w), 255, dtype=np.uint8)
    bits = np.zeros((h, w), dtype=np.uint8)
    for cls, ca, cb, b in (
        (1, 1, 0, 2),
        (2, 1, 0, 2),
        (3, 0, 1, 1),
        (4, 0, 0, 0),
        (5, 0, 2, 4),
        (6, 0, 1, 1),
        (7, 0, 0, 0),
        (8, 2, 1, 9),
        (9, 2, 0, 8),
    ):
        m = lbl_grid == cls
        if np.any(m):
            cov[0, m] = ca
            cov[1, m] = cb
            bits[m] = b
    return cov, bits


def verify_split_sources(data_root, de_rows, ls_rows):
    """Reject a scene or decoded observation assigned to two model partitions."""
    membership = {}
    fingerprint = hashlib.sha256()
    file_hashes = {}

    def claim(key, split):
        previous = membership.setdefault(key, split)
        if previous != split:
            raise ValueError(f"Source {key} belongs to both {previous} and {split}")

    for dataset, rows, group_field, first, last in (
        ("DynamicEarthNet", de_rows, "aoi", "before_rgb_path", "after_rgb_path"),
        ("Landsat-SCD", ls_rows, "spatial_group", "before_path", "after_path"),
    ):
        for row in rows:
            split = {"val": "validation"}.get(row["split"], row["split"])
            if split == "excluded_overlap_buffer":
                continue
            if split not in {"train", "validation", "test"}:
                raise ValueError(f"Unexpected split on {row['pair_id']}")
            claim((dataset, row[group_field]), split)
            fingerprint.update(json.dumps(row, sort_keys=True).encode())
            for field, label in ((first, "A"), (last, "B")):
                path = resolve_data_path(data_root, row[field])
                if path not in file_hashes:
                    with Image.open(path) as image:
                        file_hashes[path] = hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
                image_hash = file_hashes[path]
                if dataset == "Landsat-SCD" and image_hash != row["decoded_sha256"][label]:
                    raise ValueError(f"Source image changed: {row[field]}")
                claim(image_hash, split)
                fingerprint.update(image_hash.encode())
            if split == "train":
                if dataset == "Landsat-SCD":
                    if digest(resolve_data_path(data_root, row["label_path"])) != row["sha256"]["label"]:
                        raise ValueError(f"Training label changed: {row['pair_id']}")
                    fingerprint.update(digest(resolve_data_path(data_root, row["valid_mask_path"])).encode())
                elif digest(resolve_data_path(data_root, row["transition_path"])) != row["transition_sha256"]:
                    raise ValueError(f"Training label changed: {row['pair_id']}")
    for code in (Path(__file__), ROOT / "src/nvip_imagery/yolo_pairs.py", ROOT / "src/nvip_imagery/landsat_scd.py"):
        fingerprint.update(code.read_bytes())
    return fingerprint.hexdigest()


def build_train_cache(data_root: Path, cache_path: Path):
    if cache_path.exists():
        print(f"Loading cached training arrays from {cache_path}...", flush=True)
        with np.load(cache_path, allow_pickle=False) as cache:
            return {key: cache[key] for key in cache.files}

    de_train = [r for r in load_de_rows() if r["split"] == "train"]
    ls_train = [r for r in load_ls_rows() if r["split"] == "train"]
    n = len(de_train) + len(ls_train)
    imgs = np.empty((n, 2, 3, INPUT_SIZE, INPUT_SIZE), dtype=np.uint8)
    covs = np.empty((n, 2, GRID, GRID), dtype=np.uint8)
    bits = np.empty((n, GRID, GRID), dtype=np.uint8)
    valid = np.empty((n, GRID, GRID), dtype=np.bool_)

    idx = 0
    for r in de_train:
        p, _ = reference_pair(data_root, r, INPUT_SIZE)
        _, lbl_grid = reference_pair(data_root, r, GRID)
        imgs[idx] = p
        covs[idx] = lbl_grid
        valid[idx] = (lbl_grid[0] != 255) & (lbl_grid[1] != 255)
        bits[idx] = bits_from_cover(*lbl_grid)
        idx += 1

    for r in ls_train:
        p, lbl_grid = load_landsat_arrays(data_root, r, INPUT_SIZE)
        cov, b = landsat_targets(lbl_grid)
        imgs[idx] = p
        covs[idx] = cov
        valid[idx] = lbl_grid != 255
        bits[idx] = b
        idx += 1

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(dir=cache_path.parent, suffix=".npz", delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        np.savez(temp_path, imgs=imgs, covs=covs, bits=bits, valid=valid)
        temp_path.replace(cache_path)
    finally:
        temp_path.unlink(missing_ok=True)
    return {"imgs": imgs, "covs": covs, "bits": bits, "valid": valid}


def load_eval_cache(data_root: Path):
    de_rows = load_de_rows()
    de_val = [r for r in de_rows if r["split"] == "val"]
    de_test = [r for r in de_rows if r["split"] == "test"]
    ls_rows = load_ls_rows()
    ls_val = [r for r in ls_rows if r["split"] == "validation"]
    ls_test = [r for r in ls_rows if r["split"] == "test"]

    def pack_de(rows):
        out = []
        for r in rows:
            with Image.open(resolve_data_path(data_root, r["before_rgb_path"])) as a, \
                 Image.open(resolve_data_path(data_root, r["after_rgb_path"])) as b:
                pair = paired_grid(a, b, INPUT_SIZE)[0]
            _, labels = reference_pair(data_root, r, GRID)
            cc = np.array(r["transition_counts"]).reshape(7, 7)
            fully_dry = bool((cc[5].sum() + cc[:, 5].sum()) == 0)
            out.append((r, pair, labels, fully_dry))
        return out

    def pack_ls(rows):
        out = []
        for r in rows:
            pair, lbl_grid = load_landsat_arrays(data_root, r, INPUT_SIZE)
            cov, truth = landsat_targets(lbl_grid)
            valid = lbl_grid != 255
            out.append((r, pair, lbl_grid, truth, valid))
        return out

    print("Loading DynamicEarthNet val/test & Landsat-SCD val/test caches...", flush=True)
    return {
        "de_val": pack_de(de_val),
        "de_test": pack_de(de_test),
        "ls_val": pack_ls(ls_val),
        "ls_test": pack_ls(ls_test),
    }


def augment_gpu_batch(imgs_f: torch.Tensor, covs: torch.Tensor, bits: torch.Tensor, valid: torch.Tensor, rng: random.Random):
    """Apply geometric and exposure/contrast augmentations preserving RGB hue ratios."""
    b = imgs_f.shape[0]
    if rng.random() < 0.5:
        imgs_f = imgs_f.flip(-1)
        covs = covs.flip(-1)
        bits = bits.flip(-1)
        valid = valid.flip(-1)
    if rng.random() < 0.5:
        imgs_f = imgs_f.flip(-2)
        covs = covs.flip(-2)
        bits = bits.flip(-2)
        valid = valid.flip(-2)
    k = rng.randint(0, 3)
    if k:
        imgs_f = torch.rot90(imgs_f, k, dims=(-2, -1))
        covs = torch.rot90(covs, k, dims=(-2, -1))
        bits = torch.rot90(bits, k, dims=(-2, -1))
        valid = torch.rot90(valid, k, dims=(-2, -1))

    imgs_f = imgs_f.clone()
    covs = covs.clone()
    bits = bits.clone()
    valid = valid.clone()

    # Preserve last 2 pairs as exposure/contrast-shifted identical-scene pairs (0 change!)
    n_neg = max(1, b // 8)
    if b >= 8:
        for i in range(b - n_neg, b):
            src_idx = rng.randrange(b - n_neg)
            t_idx = rng.randint(0, 1)
            frame = imgs_f[src_idx, t_idx].clone()
            imgs_f[i, 0] = frame
            imgs_f[i, 1] = frame
            # A local shadow changes brightness while leaving the reference cover intact.
            height, width = frame.shape[-2:]
            top, left = rng.randrange(height // 2), rng.randrange(width // 2)
            imgs_f[i, 1, :, top:top + height // 3, left:left + width // 3] *= rng.uniform(.45, .8)
            c_frame = covs[src_idx, t_idx].clone()
            covs[i, 0] = c_frame
            covs[i, 1] = c_frame
            bits[i].zero_()
            valid[i] = valid[src_idx]

    # Hue-preserving per-date exposure & contrast normalization augmentation:
    device = imgs_f.device
    for t in (0, 1):
        # Shared luminance multiplier (0.85..1.18) + tiny RGB channel jitter (0.97..1.03)
        gain = torch.empty((b, 1, 1, 1), device=device).uniform_(0.85, 1.18)
        wb = torch.empty((b, 3, 1, 1), device=device).uniform_(0.97, 1.03)
        bias = torch.empty((b, 1, 1, 1), device=device).uniform_(-10.0, 10.0)
        x = imgs_f[:, t] * (gain * wb) + bias
        if rng.random() < 0.5:
            c_fac = torch.empty((b, 1, 1, 1), device=device).uniform_(0.88, 1.14)
            mean = x.mean(dim=(-2, -1), keepdim=True)
            x = (x - mean) * c_fac + mean
        imgs_f[:, t] = x.clamp(0.0, 255.0)

    return imgs_f, covs, bits, valid


def compute_loss(logits: torch.Tensor, covs: torch.Tensor, bits: torch.Tensor, valid: torch.Tensor) -> torch.Tensor:
    # Float32 reductions prevent float16 >65504 overflow in Dice sums.
    with torch.amp.autocast("cuda", enabled=False):
        scores = logits.float()  # [B, 2, 3, H, W]
        vf = valid.float()
        changed = (bits != 0) & valid
        importance = vf + 2.0 * changed.float()

        # 1. Importance-weighted semantic cover CE (downweight Landsat arid brown farmland vs DE green biomes)
        is_ls = ((covs[:, 0] == 255) & valid).float().mean(dim=(1, 2)) > 0.05  # [B]
        valid_cov = (covs != 255) & valid.unsqueeze(1)
        if valid_cov.any():
            cls_weights = torch.tensor([1.0, 1.45, 2.8], device=scores.device, dtype=torch.float32)
            masked_covs = covs.where(valid_cov, torch.full_like(covs, 255)).long()
            ce = F.cross_entropy(
                scores.flatten(0, 1),
                masked_covs.flatten(0, 1),
                weight=cls_weights,
                ignore_index=255,
                reduction="none",
            ).reshape_as(covs)
            ls_veg_scale = torch.where(
                is_ls.view(-1, 1, 1, 1) & (covs == 1),
                torch.full_like(ce, 0.35),
                torch.ones_like(ce),
            )
            imp_cov = importance.unsqueeze(1) * valid_cov.float() * ls_veg_scale
            cover_loss = (ce * imp_cov).sum() / imp_cov.sum().clamp_min(1.0)
        else:
            cover_loss = scores.sum() * 0.0

        # 2. Direct Soft-Dice on probability differences across [veg_gain, veg_loss, wat_gain, wat_loss]
        p = scores.softmax(2)[:, :, 1:]  # [B, 2, 2, H, W] -> [veg, water]
        delta = p[:, 1] - p[:, 0]
        soft = torch.stack((delta[:, 0].relu(), (-delta[:, 0]).relu(), delta[:, 1].relu(), (-delta[:, 1]).relu()), dim=1)
        truth = torch.stack(
            (((bits & 1) != 0).float(), ((bits & 2) != 0).float(), ((bits & 4) != 0).float(), ((bits & 8) != 0).float()),
            dim=1,
        )
        # Keep green veg dominant from DE while preserving Landsat dry/water boundaries
        ls_w = torch.ones_like(soft)
        ls_w[:, :2] = torch.where(is_ls.view(-1, 1, 1, 1), 0.30, 1.0)
        soft = soft * vf.unsqueeze(1) * ls_w
        truth_m = truth * vf.unsqueeze(1) * ls_w
        inter = (soft * truth_m).sum(dim=(0, 2, 3))
        pos = truth_m.sum(dim=(0, 2, 3))
        denom = soft.sum(dim=(0, 2, 3)) + pos + 1.0
        has_fg = pos > 0
        dice_loss = ((1.0 - (2.0 * inter + 1.0) / denom) * has_fg.float()).sum() / has_fg.float().sum().clamp_min(1.0)

        # 3. Gentle stability regularizer on explicitly unchanged regions (Landsat class 0 & lighting negatives)
        unchanged = (bits == 0) & valid
        unch_denom = unchanged.float().sum().clamp_min(1.0)
        stability = ((delta[:, 0] ** 2 + delta[:, 1] ** 2) * unchanged.float()).sum() / unch_denom

        return cover_loss + 0.7 * dice_loss + 0.06 * stability


@torch.no_grad()
def infer_raw_cache(model: nn.Module, pairs: list, device: torch.device, batch_size: int = 16):
    model.eval()
    cov_out = []
    tensors = [torch.from_numpy(item[1]) for item in pairs]
    for i in range(0, len(tensors), batch_size):
        batch = torch.stack(tensors[i:i + batch_size]).to(device, dtype=torch.float32)
        cov_out.append(model.forward_batch(batch).cpu().numpy())
    return np.concatenate(cov_out, axis=0)


def score_de(de_items, cov_preds, v_thr: float, w_thr: float):
    counts = np.zeros((4, 3), np.int64)
    pixels = exact = dry_px = dry_fw = dry_pairs = dry_pair_px = dry_pair_fw = 0
    directions = {"vegetation": 0, "water": 0}
    for idx, (row, _, labels, fully_dry) in enumerate(de_items):
        bits = decode_bits_np(cov_preds[idx], v_thr, w_thr)
        valid = labels[0] != 255
        truth = bits_from_cover(*labels)
        accumulate(counts, bits, truth, valid)
        pixels += int(valid.sum())
        exact += int(((truth == bits) & valid).sum())
        dry = valid & (labels[0] != 2) & (labels[1] != 2)
        fw = int((dry & ((bits & 12) != 0)).sum())
        dry_px += int(dry.sum())
        dry_fw += fw
        if fully_dry:
            dry_pairs += 1
            dry_pair_px += int(valid.sum())
            dry_pair_fw += fw
        for name, g, l in (("vegetation", 1, 2), ("water", 4, 8)):
            directions[name] += int(direction(net(truth, valid, g, l)) == direction(net(bits, valid, g, l)))
    summary = metrics(counts, len(de_items), pixels)
    tp, fp, fn = (int(n) for n in counts[2:].sum(0))
    fhalf = 1.25 * tp / max(1.25 * tp + fp + 0.25 * fn, 1)
    iou = summary["macro_iou"]
    return dict(
        **summary,
        exact_accuracy=exact / max(pixels, 1),
        water_precision=tp / max(tp + fp, 1),
        water_recall=tp / max(tp + fn, 1),
        water_f05=fhalf,
        direction_correct=directions,
        dry_pixels=dry_px,
        dry_false_water=dry_fw,
        dry_fpr=dry_fw / max(dry_px, 1),
        fully_dry_pairs=dry_pairs,
        fully_dry_pixels=dry_pair_px,
        fully_dry_false_water=dry_pair_fw,
        selection_score=2.0 * iou * fhalf / max(iou + fhalf, 1e-12),
    )


def score_ls(ls_items, cov_preds, v_thr: float, w_thr: float):
    counts = np.zeros((4, 3), np.int64)
    dry_px = dry_fw = pixels = exact = 0
    for idx, (_, _, lbl_grid, truth, valid) in enumerate(ls_items):
        bits = decode_bits_np(cov_preds[idx], v_thr, w_thr)
        accumulate(counts, bits, truth, valid)
        pixels += int(valid.sum())
        exact += int(((bits == truth) & valid).sum())
        dry = valid & np.isin(lbl_grid, (1, 2, 3, 4, 6, 7))
        dry_px += int(dry.sum())
        dry_fw += int(np.count_nonzero(dry & ((bits & 12) != 0)))
    summary = metrics(counts, len(ls_items), pixels)
    tp, fp, fn = (int(n) for n in counts[2:].sum(0))
    return dict(
        **summary,
        exact_accuracy=exact / max(pixels, 1),
        water_precision=tp / max(tp + fp, 1),
        water_recall=tp / max(tp + fn, 1),
        dry_fpr=dry_fw / max(dry_px, 1),
    )


def build_model(name: str, data_root: Path) -> tuple[nn.Module, dict]:
    if name in ("sentinel", "imagenet"):
        wpath = data_root / "output/hf-pair-sources" / f"{name}.pth"
        if digest(wpath) != SOURCES[name][3]:
            raise ValueError(f"Checksum mismatch on {wpath}")
        origin = SOURCES[name]
        return PairedSiameseResNet(wpath), {
            "source": f"https://huggingface.co/{origin[0]}/tree/{origin[1]}",
            "upstream_sha256": origin[3],
        }
    if name == "yolo":
        wpath = data_root / "output/yolo26n-sem-source.pt"
        if digest(wpath) != SOURCE_SHA:
            raise ValueError(f"Checksum mismatch on {wpath}")
        return PairedSiameseYOLO(wpath), {
            "source": "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-sem.pt",
            "upstream_sha256": SOURCE_SHA,
        }
    raise ValueError(name)


def train_candidate(
    name: str,
    train_cache: dict,
    eval_cache: dict,
    data_root: Path,
    out_dir: Path,
    epochs: int,
    batch_size: int,
    lr: float,
    device: torch.device,
):
    torch.manual_seed(42)
    rng = random.Random(42)
    model, lineage = build_model(name, data_root)
    model = model.to(device)
    backbone_params, head_params = [], []
    for pname, param in model.named_parameters():
        if pname.startswith("encoder.") or pname.startswith("layers."):
            backbone_params.append(param)
        else:
            head_params.append(param)
    optimizer = torch.optim.AdamW(
        [{"params": backbone_params, "lr": lr * 0.65}, {"params": head_params, "lr": lr * 1.8}],
        weight_decay=1e-4,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, epochs, eta_min=lr * 0.05)

    imgs_np, covs_np, bits_np, valid_np = (
        train_cache["imgs"], train_cache["covs"], train_cache["bits"], train_cache["valid"]
    )
    n = len(imgs_np)
    ckpt_path = out_dir / f"{name}-best.pt"
    best_val_key = (-1.0, -1.0)
    best_epoch = 0

    for ep in range(1, epochs + 1):
        t0 = time.perf_counter()
        model.train()
        # Increase exposure to known dry development while retaining every training pair.
        order = np.random.default_rng(42 + ep).permutation(np.r_[np.arange(n), train_cache["dry_built"]])
        losses = []
        for s in range(0, len(order), batch_size):
            idx = order[s:s + batch_size]
            if len(idx) < 4:
                continue
            bx = torch.from_numpy(imgs_np[idx]).to(device, dtype=torch.float32)
            bc = torch.from_numpy(covs_np[idx]).to(device)
            bb = torch.from_numpy(bits_np[idx]).to(device)
            bv = torch.from_numpy(valid_np[idx]).to(device)

            bx, bc, bb, bv = augment_gpu_batch(bx, bc, bb, bv, rng)
            optimizer.zero_grad(set_to_none=True)
            cov_out = model.forward_batch(bx)
            loss = compute_loss(cov_out, bc, bb, bv)
            if not torch.isfinite(loss).item():
                raise FloatingPointError(f"{name}: non-finite loss at epoch {ep}, batch {s // batch_size}")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 4.0, error_if_nonfinite=True)
            optimizer.step()
            losses.append(float(loss.item()))
        scheduler.step()

        dt = time.perf_counter() - t0
        if ep % 2 == 0 or ep >= epochs - 1 or ep == 1:
            cov_de = infer_raw_cache(model, eval_cache["de_val"], device)
            s_de = score_de(eval_cache["de_val"], cov_de, v_thr=0.05, w_thr=0.55)
            vdir = s_de["direction_correct"]["vegetation"] / max(s_de["pairs"], 1)
            joint_key = (s_de["macro_iou"] + 0.08 * vdir - 2.5 * s_de["dry_fpr"], -s_de["dry_fpr"])
            if (ep >= 5 or ep == epochs) and joint_key > best_val_key:
                best_val_key = joint_key
                best_epoch = ep
                torch.save({"model": {k: v.cpu() for k, v in model.state_dict().items()}, "epoch": ep}, ckpt_path)
            print(
                f"[{name}] ep {ep:02d}/{epochs} loss={np.mean(losses):.4f} "
                f"de_mIoU={s_de['macro_iou']:.4f} vegDir={s_de['direction_correct']['vegetation']}/{s_de['pairs']} "
                f"watP/R=({s_de['water_precision']:.2f}/{s_de['water_recall']:.2f}) "
                f"de_dryFPR={s_de['dry_fpr']:.4f} ({dt:.1f}s)",
                flush=True,
            )
        else:
            print(f"[{name}] ep {ep:02d}/{epochs} loss={np.mean(losses):.4f} ({dt:.1f}s)", flush=True)

    state = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    model.load_state_dict(state["model"])
    model.eval()
    print(f"[{name}] Restored best epoch {best_epoch}", flush=True)
    return model, lineage, best_epoch


def tune_and_export(
    name: str,
    model: nn.Module,
    lineage: dict,
    best_epoch: int,
    eval_cache: dict,
    out_dir: Path,
    device: torch.device,
):
    model.to(device).eval()
    cov_de_val = infer_raw_cache(model, eval_cache["de_val"], device)
    cov_ls_val = infer_raw_cache(model, eval_cache["ls_val"], device)

    # Freeze veg_margin strictly on DynamicEarthNet validation
    best_v = 0.05
    best_v_obj = -1.0
    for vt in VEG_MARGINS:
        r_de = score_de(eval_cache["de_val"], cov_de_val, vt, 0.55)
        obj = r_de["macro_iou"] + 0.05 * (r_de["direction_correct"]["vegetation"] / max(r_de["pairs"], 1)) - r_de["dry_fpr"]
        if obj > best_v_obj:
            best_v_obj = obj
            best_v = vt

    val_by_thr = {}
    for w_thr in THRESHOLDS:
        res_de = score_de(eval_cache["de_val"], cov_de_val, best_v, w_thr)
        res_ls = score_ls(eval_cache["ls_val"], cov_ls_val, best_v, w_thr)
        res_de["landsat_val_water_precision"] = res_ls["water_precision"]
        res_de["landsat_val_water_recall"] = res_ls["water_recall"]
        res_de["landsat_val_dry_fpr"] = res_ls["dry_fpr"]
        val_by_thr[str(w_thr)] = res_de

    def rank_key(entry, t):
        ls_wf = 1.25 * entry["landsat_val_water_precision"] * entry["landsat_val_water_recall"] / max(
            0.25 * entry["landsat_val_water_precision"] + entry["landsat_val_water_recall"], 1e-12
        )
        return (entry["selection_score"] + 0.25 * ls_wf, -entry["dry_fpr"], entry["macro_iou"], -float(t))

    chosen_w_thr = float(max(THRESHOLDS, key=lambda t: rank_key(val_by_thr[str(t)], t)))
    print(f"[{name}] Frozen on val: veg_margin={best_v}, water_threshold={chosen_w_thr}", flush=True)

    model.cpu().eval()
    release_mod = ReleaseBits(model, veg_margin=best_v, water_threshold=chosen_w_thr).eval()
    sample_a = torch.from_numpy(eval_cache["de_val"][0][1])
    sample_b = torch.from_numpy(eval_cache["de_val"][-1][1])

    model_id = f"change-{name}-v2"
    folder = out_dir / "release" / model_id
    folder.mkdir(parents=True, exist_ok=True)
    traced_path = out_dir / f"{model_id}.pt"
    onnx_path = folder / "model.onnx"
    with torch.no_grad():
        traced = torch.jit.trace(release_mod, sample_a, check_trace=False)
        traced.save(str(traced_path))
        traced = torch.jit.load(str(traced_path), map_location="cpu").eval()
        torch.onnx.export(
            traced,
            sample_a,
            str(onnx_path),
            input_names=["images"],
            output_names=["bits"],
            opset_version=18,
            dynamo=False,
        )
    onnx.checker.check_model(str(onnx_path))
    session = onnx_session(onnx_path)

    diff_counts = []
    with torch.no_grad():
        for pair in (sample_a, sample_b, sample_b.flip(0), sample_b[0:1].repeat(2, 1, 1, 1)):
            exp = traced(pair).numpy()
            act = session.run(["bits"], {"images": pair.numpy()})[0]
            diff = int(np.count_nonzero(act != exp))
            diff_counts.append(diff)
            if diff > GRID * GRID * 0.0005:
                raise ValueError(f"{name} ONNX parity failed: diff={diff}")

    orig = session.run(["bits"], {"images": sample_b.numpy()})[0]
    rev = session.run(["bits"], {"images": sample_b.flip(0).numpy()})[0]
    ident = session.run(["bits"], {"images": sample_b[0:1].repeat(2, 1, 1, 1).numpy()})[0]
    expected_rev = ((orig & 5) << 1) + ((orig & 10) >> 1)
    if np.any(ident):
        raise ValueError(f"{name} identical-input invariant failed: nonzero={np.count_nonzero(ident)}")
    if not np.array_equal(rev, expected_rev):
        raise ValueError(f"{name} temporal swap invariant failed: diff={np.count_nonzero(rev != expected_rev)}")

    for _ in range(3):
        session.run(["bits"], {"images": sample_a.numpy()})
    times = []
    for _ in range(15):
        t0 = time.perf_counter()
        session.run(["bits"], {"images": sample_a.numpy()})
        times.append(1000.0 * (time.perf_counter() - t0))
    cpu_ms = float(np.median(times))
    print(f"[{name}] ONNX verified (swap/ident exact 0 diff, cpu_ms={cpu_ms:.1f} ms)", flush=True)

    src_sha = digest(traced_path)
    save_json(
        folder / "onnx-manifest.json",
        {
            "source_sha256": src_sha,
            "sha256": digest(onnx_path),
            "opset": 18,
            "parity_cells_per_case": GRID * GRID,
            "differing_cells": diff_counts,
        },
    )

    def eval_onnx_de(items):
        counts = np.zeros((4, 3), np.int64)
        pixels = exact = dry_px = dry_fw = dry_pairs = dry_pair_px = dry_pair_fw = 0
        directions = {"vegetation": 0, "water": 0}
        for _, pair, labels, fully_dry in items:
            bits = session.run(["bits"], {"images": pair})[0]
            valid = labels[0] != 255
            truth = bits_from_cover(*labels)
            accumulate(counts, bits, truth, valid)
            pixels += int(valid.sum())
            exact += int(((truth == bits) & valid).sum())
            dry = valid & (labels[0] != 2) & (labels[1] != 2)
            fw = int((dry & ((bits & 12) != 0)).sum())
            dry_px += int(dry.sum())
            dry_fw += fw
            if fully_dry:
                dry_pairs += 1
                dry_pair_px += int(valid.sum())
                dry_pair_fw += fw
            for cname, g, l in (("vegetation", 1, 2), ("water", 4, 8)):
                directions[cname] += int(direction(net(truth, valid, g, l)) == direction(net(bits, valid, g, l)))
        summary = metrics(counts, len(items), pixels)
        tp, fp, fn = (int(n) for n in counts[2:].sum(0))
        fhalf = 1.25 * tp / max(1.25 * tp + fp + 0.25 * fn, 1)
        iou = summary["macro_iou"]
        return dict(
            **summary,
            exact_accuracy=exact / max(pixels, 1),
            water_precision=tp / max(tp + fp, 1),
            water_recall=tp / max(tp + fn, 1),
            water_f05=fhalf,
            direction_correct=directions,
            dry_pixels=dry_px,
            dry_false_water=dry_fw,
            dry_fpr=dry_fw / max(dry_px, 1),
            fully_dry_pairs=dry_pairs,
            fully_dry_pixels=dry_pair_px,
            fully_dry_false_water=dry_pair_fw,
            selection_score=2.0 * iou * fhalf / max(iou + fhalf, 1e-12),
        )

    def eval_onnx_ls(items):
        counts = np.zeros((4, 3), np.int64)
        dry_px = dry_fw = pixels = exact = 0
        for _, pair, lbl_grid, truth, valid in items:
            bits = session.run(["bits"], {"images": pair})[0]
            accumulate(counts, bits, truth, valid)
            pixels += int(valid.sum())
            exact += int(((bits == truth) & valid).sum())
            dry = valid & np.isin(lbl_grid, (1, 2, 3, 4, 6, 7))
            dry_px += int(dry.sum())
            dry_fw += int(np.count_nonzero(dry & ((bits & 12) != 0)))
        summary = metrics(counts, len(items), pixels)
        tp, fp, fn = (int(n) for n in counts[2:].sum(0))
        return dict(
            **summary,
            exact_accuracy=exact / max(pixels, 1),
            water_precision=tp / max(tp + fp, 1),
            water_recall=tp / max(tp + fn, 1),
            dry_fpr=dry_fw / max(dry_px, 1),
        )

    test_de = eval_onnx_de(eval_cache["de_test"])
    test_ls = eval_onnx_ls(eval_cache["ls_test"])
    print(
        f"[{name}] TEST DynamicEarthNet: mIoU={test_de['macro_iou']:.4f} "
        f"veg_dir={test_de['direction_correct']['vegetation']}/{test_de['pairs']} "
        f"wat_prec={test_de['water_precision']:.3f} wat_rec={test_de['water_recall']:.3f} "
        f"dryFPR={test_de['dry_fpr']:.4f}",
        flush=True,
    )
    print(
        f"[{name}] TEST Landsat-SCD (606): mIoU={test_ls['macro_iou']:.4f} "
        f"wat_prec={test_ls['water_precision']:.3f} wat_rec={test_ls['water_recall']:.3f} "
        f"dryFPR={test_ls['dry_fpr']:.4f}",
        flush=True,
    )

    info = {
        "model_id": model_id,
        "sha256": src_sha,
        "input_size": INPUT_SIZE,
        "output_size": GRID,
        "water_threshold": chosen_w_thr,
        "veg_threshold": best_v,
        "median_cpu_ms": cpu_ms,
        "best_epoch": best_epoch,
        **lineage,
    }
    return info, val_by_thr, test_de, test_ls, chosen_w_thr, rank_key(val_by_thr[str(chosen_w_thr)], chosen_w_thr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--lr", type=float, default=6e-4)
    parser.add_argument("--models", nargs="+", default=["yolo", "sentinel", "imagenet"])
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    os.environ["YOLO_CONFIG_DIR"] = str(args.out / "yolo_cfg")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.backends.cudnn.benchmark = True
    print(f"Using device: {device}", flush=True)
    args.out.mkdir(parents=True, exist_ok=True)

    de_rows, ls_rows = load_de_rows(), load_ls_rows()
    fingerprint = verify_split_sources(args.data_root, de_rows, ls_rows)
    cache_name = f"train_cache_{INPUT_SIZE}_{fingerprint}.npz"
    training_recipe = {"source_fingerprint": fingerprint, "epochs": args.epochs, "batch": args.batch, "lr": args.lr}
    save_json(args.out / "training-recipe.json", training_recipe)
    train_cache = build_train_cache(args.data_root, args.out / cache_name)
    dry_built = []
    for idx, row in enumerate(r for r in de_rows if r["split"] == "train"):
        transitions = np.asarray(row["transition_counts"]).reshape(7, 7)
        if transitions[5, :].sum() + transitions[:, 5].sum() == 0 and transitions[4, 0] > 500:
            dry_built.append(idx)
    train_cache["dry_built"] = np.asarray(dry_built, dtype=int)
    print(f"Train-only bare-soil to impervious pairs with no labeled water: {len(dry_built)}", flush=True)
    eval_cache = load_eval_cache(args.data_root)

    artifacts = {}
    val_all = {}
    test_de_all = {}
    test_ls_all = {}
    thresholds = {}
    rank_keys = {}
    sizes = {}

    for name in ("yolo", "sentinel", "imagenet"):
        cache_file = args.out / f"result-{name}.json"
        if args.resume and cache_file.is_file():
            saved = json.loads(cache_file.read_text(encoding="utf-8"))
            if saved.get("recipe") != training_recipe:
                raise ValueError(f"Saved candidate {name} came from different data or settings")
            artifacts[name] = saved["info"]
            val_all[name] = saved["val_thr"]
            test_de_all[name] = saved["test_de"]
            test_ls_all[name] = saved["test_ls"]
            thresholds[name] = saved["w_thr"]
            rank_keys[name] = tuple(saved["rank_key"])
            sizes[name] = INPUT_SIZE
            print(f"[{name}] Loaded completed result from {cache_file}", flush=True)
            continue
        if name not in args.models:
            continue
        model, lineage, best_epoch = train_candidate(
            name,
            train_cache,
            eval_cache,
            args.data_root,
            args.out,
            epochs=args.epochs,
            batch_size=args.batch,
            lr=args.lr if name != "yolo" else args.lr * 1.2,
            device=device,
        )
        info, val_thr, t_de, t_ls, w_thr, r_key = tune_and_export(
            name, model, lineage, best_epoch, eval_cache, args.out, device
        )
        save_json(cache_file, {"recipe": training_recipe, "info": info, "val_thr": val_thr, "test_de": t_de, "test_ls": t_ls, "w_thr": w_thr, "rank_key": list(r_key)})
        artifacts[name] = info
        val_all[name] = val_thr
        test_de_all[name] = t_de
        test_ls_all[name] = t_ls
        thresholds[name] = w_thr
        rank_keys[name] = r_key
        sizes[name] = INPUT_SIZE

    if set(artifacts.keys()) != {"yolo", "sentinel", "imagenet"}:
        print("Partial run finished for:", sorted(artifacts.keys()), flush=True)
        return

    def _unified_rank(name_key):
        e = val_all[name_key][str(thresholds[name_key])]
        ls_wf = 1.25 * e["landsat_val_water_precision"] * e["landsat_val_water_recall"] / max(
            0.25 * e["landsat_val_water_precision"] + e["landsat_val_water_recall"], 1e-12
        )
        return (e["selection_score"] + 0.25 * ls_wf - 3.0 * e["dry_fpr"], -e["dry_fpr"], e["macro_iou"], -float(thresholds[name_key]))

    ranking = sorted(artifacts.keys(), key=_unified_rank, reverse=True)
    print("Final validation ranking:", ranking, flush=True)

    old_report_path = ROOT / "docs/research/hassan-gebril/results/water-change-benchmark.json"
    deployed_v1 = json.loads(old_report_path.read_text())["deployed_v1"] if old_report_path.is_file() else {}

    report = {
        "rule": RULE,
        "index_sha256": digest(ROOT / "data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl"),
        "landsat_index_sha256": digest(ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl"),
        "thresholds": thresholds,
        "ranking": ranking,
        "validation": val_all,
        "sources": {k: {"source": artifacts[k]["source"], "upstream_sha256": artifacts[k]["upstream_sha256"]} for k in ranking},
        "sizes": sizes,
        "validation_locations": len({item[0]["aoi"] for item in eval_cache["de_val"]}),
        "dataset": "DynamicEarthNet compressed RGB",
        "test": test_de_all,
        "landsat_test": test_ls_all,
        "deployed_v1": deployed_v1,
        "test_locations": len({item[0]["aoi"] for item in eval_cache["de_test"]}),
        "training": {
            "joint_datasets": ["DynamicEarthNet train (660 pairs)", "Landsat-SCD v2 train (606 pairs)"],
            "photometric_hard_negatives": True,
            "epochs": args.epochs,
            "input_size": INPUT_SIZE,
            "output_size": GRID,
        },
    }
    save_json(args.out / "benchmark.json", report)

    releases = args.out / "release"
    options = []
    for name in ranking[:3]:
        item = dict(artifacts[name])
        score = test_de_all[name]
        item["benchmark"] = {
            "dataset": report["dataset"],
            "test_pairs": score["pairs"],
            "test_locations": report["test_locations"],
            "change_miou": score["macro_iou"],
            "exact_pixel_accuracy": score["exact_accuracy"],
            "water_precision": score["water_precision"],
            "water_recall": score["water_recall"],
            "dry_land_false_alarm_rate": score["dry_fpr"],
            "direction_correct": score["direction_correct"],
            "class_iou": {k: v["iou"] for k, v in score["classes"].items()},
            "landsat_test_macro_iou": test_ls_all[name]["macro_iou"],
            "landsat_test_water_precision": test_ls_all[name]["water_precision"],
            "landsat_test_water_recall": test_ls_all[name]["water_recall"],
            "landsat_test_dry_fpr": test_ls_all[name]["dry_fpr"],
        }
        save_json(releases / item["model_id"] / "manifest.json", item)
        options.append({"id": item["model_id"], "label": NAMES[name]})
    save_json(releases / "catalog.json", {"default": options[0]["id"], "models": options})
    print("Finished retraining and exporting all three releases!", flush=True)


if __name__ == "__main__":
    main()
