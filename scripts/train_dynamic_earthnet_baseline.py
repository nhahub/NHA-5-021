#!/usr/bin/env python3
"""Bounded four-band land-cover baseline; derive annual changes from both dates.

Validation is a fixed 25% spatial sample, reused for checkpoint choice. Test
images and labels are not loaded. Results are exploratory, not production proof.
"""
import argparse
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import platform
import random
import sys
import time

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.dynamic_earthnet import (CLASSES, CHANGE_BITS, read_rgb_infra,
    image_validity, transitions)
from nvip_imagery.input_contracts import encoded_input
from nvip_imagery.spatial_change import SmallChangeUNet


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=16)
def load_image(rgb, infra):
    return read_rgb_infra((resolve_data_path(ROOT, rgb)).read_bytes(), (resolve_data_path(ROOT, infra)).read_bytes())


@lru_cache(maxsize=64)
def load_labels(path):
    labels = np.load(resolve_data_path(ROOT, path), mmap_mode="r", allow_pickle=False)
    if labels.shape != (24, 1024, 1024) or labels.dtype != np.uint8 or np.any(labels > 6):
        raise ValueError("DynamicEarthNet labels must preserve the publisher monthly class schema")
    return labels


def input_tensor(image):
    return encoded_input(image, "dynamic-earthnet-rgbnir")


def sample_batch(rows, batch, crop, rng):
    xs, ys = [], []
    for _ in range(batch):
        row = rows[int(rng.integers(len(rows)))]
        image = load_image(row["rgb_path"], row["infrared_path"])
        labels = load_labels(row["label_array_path"])[row["label_month_index"]]
        y, x = rng.integers(0, 1024 - crop + 1, size=2)
        image = image[y:y + crop, x:x + crop].copy()
        labels = labels[y:y + crop, x:x + crop].astype(np.int64)
        labels[~image_validity(image)] = 255
        angle, flip = int(rng.integers(4)), bool(rng.integers(2))
        image, labels = np.rot90(image, angle), np.rot90(labels, angle)
        if flip: image, labels = np.flip(image, 1), np.flip(labels, 1)
        xs.append(input_tensor(image)); ys.append(np.ascontiguousarray(labels))
    return torch.from_numpy(np.stack(xs)), torch.from_numpy(np.stack(ys))


def ratios(tp, fp, fn):
    def ratio(a, b): return float(a / b) if b else None
    return {"precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
            "iou": ratio(tp, tp + fp + fn), "tp": int(tp), "fp": int(fp), "fn": int(fn)}


@torch.inference_mode()
def evaluate(model, rows, device):
    model.eval()
    semantic_cm = np.zeros((7, 7), np.int64)
    change_stats = {name: np.zeros(3, np.int64) for name in CHANGE_BITS}
    change_stats["any_land_cover_change"] = np.zeros(3, np.int64)
    evaluated = 0
    for row in rows:
        a = load_image(row["before_rgb_path"], row["before_infrared_path"])
        b = load_image(row["after_rgb_path"], row["after_infrared_path"])
        labels = load_labels(row["label_array_path"])
        ya, yb = labels[row["before_label_index"]], labels[row["after_label_index"]]
        crops = [(y, x) for y in (128, 640) for x in (128, 640)]
        arrays = [im[y:y + 256, x:x + 256] for im in (a, b) for y, x in crops]
        prediction = model(torch.from_numpy(np.stack([input_tensor(v) for v in arrays])).to(device)).argmax(1).cpu().numpy()
        for j, (y, x) in enumerate(crops):
            true_a, true_b = ya[y:y + 256, x:x + 256], yb[y:y + 256, x:x + 256]
            valid_a, valid_b = image_validity(arrays[j]), image_validity(arrays[j + 4])
            pa, pb = prediction[j], prediction[j + 4]
            for truth, pred, valid in ((true_a, pa, valid_a), (true_b, pb, valid_b)):
                semantic_cm += np.bincount(truth[valid].astype(np.int64) * 7 + pred[valid], minlength=49).reshape(7, 7)
            valid = valid_a & valid_b
            _, true_bits = transitions(true_a, true_b, valid)
            _, pred_bits = transitions(pa, pb, valid)
            for name, bit in CHANGE_BITS.items():
                truth, pred = true_bits[valid] & bit != 0, pred_bits[valid] & bit != 0
                change_stats[name] += [np.sum(truth & pred), np.sum(~truth & pred), np.sum(truth & ~pred)]
            truth, pred = (true_a != true_b)[valid], (pa != pb)[valid]
            change_stats["any_land_cover_change"] += [np.sum(truth & pred), np.sum(~truth & pred), np.sum(truth & ~pred)]
            evaluated += int(valid.sum())
    tp = np.diag(semantic_cm)
    union = semantic_cm.sum(0) + semantic_cm.sum(1) - tp
    iou = np.divide(tp, union, out=np.full(7, np.nan), where=union > 0)
    changes = {name: ratios(*values) for name, values in change_stats.items()}
    return {"land_cover_macro_iou": float(np.nanmean(iou)),
            "land_cover_per_class_iou": {name: float(v) if np.isfinite(v) else None for name, v in zip(CLASSES, iou)},
            "land_cover_confusion_matrix": semantic_cm.tolist(), "changes": changes,
            "four_change_macro_iou": float(np.mean([changes[n]["iou"] for n in CHANGE_BITS if changes[n]["iou"] is not None])),
            "evaluated_pair_pixels": evaluated, "validation_pairs": len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "output/dynamic-earthnet-baseline-v1")
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--steps", type=int, default=80)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--allow-unverified-quality", action="store_true",
                        help="Explicitly accept missing cloud QA for exploratory benchmark training")
    args = parser.parse_args()
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    if min(args.epochs, args.steps, args.batch_size) < 1: raise ValueError("Positive training budget required")
    if args.device == "cuda" and not torch.cuda.is_available(): raise RuntimeError("CUDA unavailable")
    out = args.output.resolve()
    if (out / "config.json").exists(): raise FileExistsError("Use a new output directory to preserve the previous run")
    catalog = ROOT / "data/Imagery_Data/gold/catalogs"
    index = catalog / "dynamic-earthnet-pairs-v1.jsonl"
    quality = json.loads((catalog / "dynamic-earthnet-quality-v1.json").read_text())
    audit = json.loads((catalog / "dynamic-earthnet-spatial-audit-v1.json").read_text())
    if quality["index_sha256"] != sha(index) or audit["index_sha256"] != sha(index): raise ValueError("Stale data audit")
    if quality["cross_split_exact_image_collisions"] or audit["quality_status"] != "sampled_checks_passed":
        raise ValueError("Resolve image audit findings before fitting a model")
    observations = [json.loads(line) for line in (catalog / "dynamic-earthnet-observations-v1.jsonl").read_text().splitlines()]
    train = [r for r in observations if r["split"] == "train"]
    validation = [r for r in map(json.loads, index.read_text().splitlines())
                  if r["split"] == "val" and r["status"] == "eligible_for_benchmark_experiment"]
    counts = np.asarray(quality["valid_monthly_label_counts"]["train"], float)
    weights = np.zeros(7, np.float32)
    present = counts > 0
    weights[present] = np.clip(np.sqrt(np.median(counts[present]) / counts[present]), 0.25, 5)
    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    torch.set_num_threads(4)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    rng = np.random.default_rng(args.seed)
    model = SmallChangeUNet(input_channels=4, num_classes=7).to(args.device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0.0001)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, args.epochs, eta_min=0.0001)
    weights_t = torch.from_numpy(weights).to(args.device)
    sources = [Path(__file__), ROOT / "src/nvip_imagery/dynamic_earthnet.py", ROOT / "src/nvip_imagery/spatial_change.py"]
    config = {**vars(args), "output": str(out), "architecture": "Shared single-date 4-band U-Net, width 16, 7 land-cover classes",
              "change_method": "Compare ordered predictions from the same model at both dates",
              "parameters": sum(p.numel() for p in model.parameters()), "train_monthly_observations": len(train),
              "train_locations": len({r["aoi"] for r in train}), "validation_locations": len({r["aoi"] for r in validation}),
              "weights_from_training_only": weights.tolist(), "training_class_pixel_counts": counts.astype(int).tolist(),
              "index_sha256": sha(index), "archive_sha256": quality["archive"]["sha256"],
              "validation_sampling": "Four nonoverlapping 256x256 crops at (128,128), (128,640), (640,128), (640,640); 25% area",
              "test_set_evaluated": False, "torch": torch.__version__, "numpy": np.__version__,
              "python": platform.python_version(), "code_sha256": {p.relative_to(ROOT).as_posix(): sha(p) for p in sources}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    for path in sources: (out / ("executed-" + path.name)).write_bytes(path.read_bytes())
    history, best, best_epoch = [], -1, None
    started = time.monotonic()
    for epoch in range(1, args.epochs + 1):
        model.train(); losses = []
        for step in range(args.steps):
            x, y = sample_batch(train, args.batch_size, 128, rng)
            if not torch.any(y != 255): raise ValueError("All-invalid training batch")
            optimizer.zero_grad(set_to_none=True)
            loss = F.cross_entropy(model(x.to(args.device)), y.to(args.device), weight=weights_t, ignore_index=255)
            if not torch.isfinite(loss): raise ValueError("Nonfinite loss")
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 5); optimizer.step()
            losses.append(loss.item())
            if step % 20 == 0: print(f"Epoch {epoch}/{args.epochs}; step {step + 1}/{args.steps}; loss {loss.item():.4f}", flush=True)
        scheduler.step()
        metrics = evaluate(model, validation, args.device)
        entry = {"epoch": epoch, "training_loss": float(np.mean(losses)),
                 "elapsed_seconds": round(time.monotonic() - started, 2), **metrics}
        history.append(entry)
        (out / "history.json").write_text(json.dumps(history, indent=2) + "\n")
        if metrics["four_change_macro_iou"] > best:
            best, best_epoch = metrics["four_change_macro_iou"], epoch
            torch.save(model.state_dict(), out / "best-model.pt")
        print(json.dumps({k: entry[k] for k in ("epoch", "training_loss", "land_cover_macro_iou", "four_change_macro_iou", "elapsed_seconds")}), flush=True)
    result = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "config": config,
              "best_epoch": best_epoch, "selection": "Maximum four-change macro IoU on fixed validation crops",
              "best_validation": history[best_epoch - 1], "model_sha256": sha(out / "best-model.pt"),
              "test_set_evaluated": False,
              "limitations": quality["limitations"] + ["One small exploratory run, not a converged benchmark",
                  "Validation crops cover 25% of each area and were reused for checkpoint selection",
                  "Post-classification change can amplify single-date classification errors",
                  "No measured transfer to Landsat, Egypt or an arbitrary user-uploaded image"]}
    (out / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Finished baseline; best epoch {best_epoch}, change macro IoU {best:.4f}", flush=True)


if __name__ == "__main__":
    main()
