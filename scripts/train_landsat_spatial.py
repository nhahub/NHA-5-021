#!/usr/bin/env python3
"""Train a small spatial model locally; choose checkpoints with validation only."""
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import CLASSES, PALETTE, describe_changes
from nvip_imagery.spatial_change import (SmallChangeUNet, paired_input, paired_augmentation,
                                       class_weights, masked_loss, confusion_metrics)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=1500)
def read_image(path):
    with Image.open(resolve_data_path(ROOT, path)) as image:
        return np.asarray(image).copy()


def read_pair(row, margin):
    a, b, labels, valid = [read_image(row[key]) for key in
        ("before_path", "after_path", "label_path", "valid_mask_path")]
    from nvip_imagery.landsat_scd import checked_pair_mask
    valid = checked_pair_mask(a, b, labels, valid)
    if margin:
        valid[:margin] = False; valid[-margin:] = False
        valid[:, :margin] = False; valid[:, -margin:] = False
    return a, b, labels, valid


def sample_batch(rows, batch_size, crop_size, rng, margin):
    xs, ys = [], []
    for _ in range(batch_size):
        row = rows[int(rng.integers(len(rows)))]
        a, b, labels, valid = read_pair(row, margin)
        candidates = np.argwhere(valid)
        if not len(candidates):
            raise ValueError(f"No valid training pixels for {row['pair_id']}")
        y, x = candidates[int(rng.integers(len(candidates)))]
        y = int(np.clip(y - crop_size // 2, 0, labels.shape[0] - crop_size))
        x = int(np.clip(x - crop_size // 2, 0, labels.shape[1] - crop_size))
        arrays = [v[y:y + crop_size, x:x + crop_size] for v in (a, b, labels, valid)]
        a, b, labels, valid = paired_augmentation(*arrays, int(rng.integers(4)), bool(rng.integers(2)))
        target = labels.astype(np.int64); target[~valid] = 255
        xs.append(paired_input(a, b, valid)); ys.append(target)
    return torch.from_numpy(np.stack(xs)), torch.from_numpy(np.stack(ys))


@torch.inference_mode()
def evaluate(model, rows, device, margin):
    model.eval()
    cm = np.zeros((10, 10), dtype=np.int64)
    sampled_cm = np.zeros((10, 10), dtype=np.float64)
    rng = np.random.default_rng(129)
    sampled_pixels = 0
    for start in range(0, len(rows), 4):
        batch = [read_pair(row, margin) for row in rows[start:start + 4]]
        inputs = np.stack([paired_input(a, b, valid) for a, b, _, valid in batch])
        prediction = model(torch.from_numpy(inputs).to(device)).argmax(1).cpu().numpy()
        for predicted, (_, _, labels, valid) in zip(prediction, batch):
            cm += np.bincount(labels[valid].astype(np.int64) * 10 + predicted[valid],
                              minlength=100).reshape(10, 10)
            eligible = np.flatnonzero(valid)
            if not len(eligible):
                raise ValueError("Validation mask contains no valid pixels after border exclusion")
            selected = rng.choice(eligible, min(512, len(eligible)), replace=False)
            sampled_pixels += len(selected)
            sampled_cm += np.bincount(labels.ravel()[selected].astype(np.int64) * 10 + predicted.ravel()[selected],
                minlength=100).reshape(10,10) * (len(eligible) / len(selected))
    return {**confusion_metrics(cm), "matched_sampled_validation": {
                **confusion_metrics(sampled_cm), "sampled_pixels": sampled_pixels,
                "sampling": "Same seed 129, pair order, 512 pixels/pair and valid-area weights as context-control experiment"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "output/landsat-scd-spatial")
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--steps", type=int, default=120)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--crop-size", type=int, default=128)
    parser.add_argument("--margin", type=int, default=32)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    parser.add_argument("--allow-unverified-quality", action="store_true",
                        help="Explicitly accept missing cloud QA for exploratory benchmark training")
    args = parser.parse_args()
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    if min(args.epochs, args.steps, args.batch_size) < 1 or not 32 <= args.crop_size <= 416:
        raise ValueError("Invalid experiment size")
    if not 0 <= args.margin < 128:
        raise ValueError("Margin must leave a useful centre region")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable; select CPU explicitly for a small smoke test")
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    if (out / "metrics.json").exists() or (out / "history.json").exists():
        raise FileExistsError("Choose a new output directory to preserve the existing experiment")
    for source in (Path(__file__), ROOT / "src/nvip_imagery/spatial_change.py"):
        (out / ("executed-" + source.name)).write_bytes(source.read_bytes())
    index = ROOT / "data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl"
    quality = json.loads(index.with_name("landsat-scd-quality-v2.json").read_text())
    audit_path = index.with_name("landsat-scd-spatial-audit-v2.json")
    audit = json.loads(audit_path.read_text())
    if audit["index_sha256"] != digest(index) or quality["cross_split_exact_image_collisions"]:
        raise ValueError("Stale spatial audit or duplicate images across splits")
    if audit["cross_split_verified_overlaps"]:
        raise ValueError("Resolve verified cross-split overlap before spatial model training")
    rows = [json.loads(line) for line in index.read_text().splitlines()]
    train = [r for r in rows if r["split"] == "train"]
    validation = [r for r in rows if r["split"] == "validation"]
    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    torch.set_num_threads(4)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    rng = np.random.default_rng(args.seed)
    model = SmallChangeUNet().to(args.device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0.0001)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, args.epochs, eta_min=0.0001)
    counts = np.zeros(10, dtype=np.int64)
    for row in train:
        _, _, labels, valid = read_pair(row, args.margin)
        counts += np.bincount(labels[valid], minlength=10)
    weights = torch.from_numpy(class_weights(counts)).to(args.device)
    config = {**vars(args), "output": str(out), "architecture": "SmallChangeUNet, width 16",
              "input": "RGB A, RGB B, signed B-A; padding set to zero",
              "parameters": sum(p.numel() for p in model.parameters()),
              "training_pairs": len(train), "validation_pairs": len(validation),
              "training_class_counts_after_margin": counts.tolist(),
              "class_weights": weights.cpu().tolist(),
              "index_sha256": digest(index), "spatial_audit_sha256": digest(audit_path),
              "python": platform.python_version(), "numpy": np.__version__, "torch": torch.__version__,
              "gpu": torch.cuda.get_device_name() if args.device == "cuda" else None,
              "code_sha256": {str(p.relative_to(ROOT)): digest(p) for p in
                  (Path(__file__), ROOT / "src/nvip_imagery/spatial_change.py")}}
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    best, best_epoch, history = -1, None, []
    started = time.monotonic()
    for epoch in range(1, args.epochs + 1):
        model.train(); loss_sum = 0
        for step in range(args.steps):
            x, y = sample_batch(train, args.batch_size, args.crop_size, rng, args.margin)
            optimizer.zero_grad(set_to_none=True)
            loss = masked_loss(model(x.to(args.device)), y.to(args.device), weights)
            if not torch.isfinite(loss):
                raise RuntimeError("Non-finite training loss")
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
            optimizer.step(); loss_sum += loss.item()
            if step % 40 == 0:
                print(f"Epoch {epoch}/{args.epochs}, step {step + 1}/{args.steps}, loss {loss.item():.4f}", flush=True)
        schedule.step()
        metrics = evaluate(model, validation, args.device, args.margin)
        entry = {"epoch": epoch, "training_loss": loss_sum / args.steps,
                 "elapsed_seconds": round(time.monotonic() - started, 2), **metrics}
        history.append(entry)
        (out / "history.json").write_text(json.dumps(history, indent=2) + "\n")
        if metrics["macro_iou"] > best:
            best, best_epoch = metrics["macro_iou"], epoch
            torch.save(model.state_dict(), out / "best-model.pt")
        torch.save({"epoch": epoch, "model": model.state_dict(), "optimizer": optimizer.state_dict(),
                    "scheduler": schedule.state_dict(), "numpy_rng": rng.bit_generator.state,
                    "torch_rng": torch.get_rng_state(),
                    "cuda_rng": torch.cuda.get_rng_state_all() if args.device == "cuda" else []},
                   out / "last-training-state.pt")
        print(json.dumps({k: entry[k] for k in ("epoch", "training_loss", "macro_iou",
                    "binary_change_precision", "binary_change_recall", "elapsed_seconds")}), flush=True)
    model.load_state_dict(torch.load(out / "best-model.pt", map_location=args.device, weights_only=True))
    best_metrics = history[best_epoch - 1]
    diagnostic_ids = np.random.default_rng(73).choice(len(train), min(96,len(train)), replace=False)
    train_diagnostic = evaluate(model, [train[int(i)] for i in diagnostic_ids], args.device, args.margin)
    result = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "best_epoch": best_epoch,
              "selection": "Maximum macro IoU on full validation images; no test evaluation",
              "test_set_evaluated": False, "model_sha256": digest(out / "best-model.pt"),
              "config": config, **best_metrics,
              "training_diagnostic": {"purpose": "Descriptive in-sample fit check, not independent evaluation",
                  "pair_ids": [train[int(i)]["pair_id"] for i in diagnostic_ids], **train_diagnostic},
              "limitations": quality["limitations"] + [
                  f"{args.margin}-pixel border exclusion; compare models on this same region",
                  "One seed and exploratory training budget; no Egypt performance estimate",
                  "Validation reused for checkpoint choice; no independent final score"]}
    (out / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    # Reuse the first experiment's example identities for transparent visual comparison.
    historical_examples = ROOT / "output/landsat-scd-baseline/examples.json"
    if historical_examples.exists():
        examples = json.loads(historical_examples.read_text())
    else:
        selected = {max(validation, key=lambda r: r["class_counts_valid"][c])["pair_id"] for c in (1,3,5,9)}
        examples = [{"pair_id": pair_id} for pair_id in sorted(selected)]
    lookup = {r["pair_id"]: r for r in validation}
    descriptions = []
    model.eval()
    with torch.inference_mode():
        for example in examples:
            row = lookup[example["pair_id"]]
            a, b, labels, valid = read_pair(row, args.margin)
            pred = model(torch.from_numpy(paired_input(a, b, valid)[None]).to(args.device)).argmax(1)[0].cpu().numpy()
            display = PALETTE[pred].copy(); display[~valid] = 110
            Image.fromarray(display).save(out / f"{row['pair_id']}_prediction.png")
            mask = pred.astype(np.uint8); mask[~valid] = 255
            Image.fromarray(mask).save(out / f"{row['pair_id']}_classes.png")
            descriptions.append({"pair_id": row["pair_id"], "valid_pixels": int(valid.sum()),
                "prediction": describe_changes(np.bincount(pred[valid], minlength=10), origin="model prediction"),
                "reference": describe_changes(np.bincount(labels[valid], minlength=10), origin="reference labels")})
    (out / "examples.json").write_text(json.dumps(descriptions, indent=2) + "\n")
    print(f"Completed; best validation epoch {best_epoch}, macro IoU {best:.4f}", flush=True)


if __name__ == "__main__":
    main()
