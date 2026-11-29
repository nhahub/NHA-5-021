"""Fine-tune YOLO26n semantic segmentation on ordered DynamicEarthNet RGB pairs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch.nn import functional as F
import ultralytics
from ultralytics.nn.tasks import SemanticSegmentationModel, load_checkpoint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.yolo_pairs import CONFIG_NAME, NAMES, SOURCE_SHA, digest, reference_pair
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.paired_resnet import PairedResNet
from fetch_pair_backbones import SOURCES, TRANSFER_SOURCES

CATALOG = ROOT / "data/Imagery_Data/gold/catalogs"
INDEX = CATALOG / "dynamic-earthnet-pairs-v1.jsonl"


def save_json(path, obj):
    temp = path.with_suffix(".partial")
    temp.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def load_rows():
    index_sha = digest(INDEX)
    quality = json.loads((CATALOG / "dynamic-earthnet-quality-v1.json").read_text())
    audit = json.loads((CATALOG / "dynamic-earthnet-spatial-audit-v1.json").read_text())
    if (index_sha != quality["index_sha256"] or index_sha != audit["index_sha256"] or
            quality["cross_split_exact_image_collisions"] or audit["quality_status"] != "sampled_checks_passed"):
        raise ValueError("Benchmark index or spatial audit changed")
    rows = [json.loads(line) for line in INDEX.read_text().splitlines()]
    owners = {}
    for row in rows:
        if owners.setdefault(row["aoi"], row["split"]) != row["split"]:
            raise ValueError("Location appears in multiple splits")
    if len({r["pair_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate pair ID")
    return [r for r in rows if r["status"] == "eligible_for_benchmark_experiment"]


def load_split(rows, split, size):
    selected = [r for r in rows if r["split"] == split]
    if not selected:
        raise ValueError(f"Empty {split} split")
    inputs = np.empty((len(selected), 2, 3, size, size), np.uint8)
    labels = np.empty((len(selected), 2, size, size), np.uint8)
    for i, row in enumerate(selected):
        inputs[i], labels[i] = reference_pair(ROOT, row, size)
    print(f"Loaded {len(selected)} {split} pairs", flush=True)
    return torch.from_numpy(inputs), torch.from_numpy(labels)


def new_model(weights=None):
    model = SemanticSegmentationModel(CONFIG_NAME, ch=6, nc=3, verbose=False)
    if weights:
        if digest(weights) != SOURCE_SHA:
            raise ValueError("Unexpected official YOLO26n-sem initialization checksum")
        base, _ = load_checkpoint(str(weights), device="cpu")
        source = base.float().state_dict()
        target = model.state_dict()
        compatible = {k: v for k, v in source.items() if k in target and v.shape == target[k].shape}
        # Begin with the pretrained RGB feature extractor on the date being labelled.
        # Paired context can be learned through the other three channels from step one.
        key = "model.0.conv.weight"
        first = torch.zeros_like(target[key])
        first[:, :3] = source[key]
        compatible[key] = first
        model.load_state_dict(compatible, strict=False)
        print(f"Transferred {len(compatible)}/{len(target)} tensors from YOLO26n-sem", flush=True)
    return model


def date_scores(model, x):
    if isinstance(model, PairedResNet):
        return model(x), None
    # One shared network, evaluated in both temporal orders. Swapping inputs must
    # swap the outputs, and equal input dates must produce equal cover maps.
    features = torch.cat((x.flatten(1, 2), x.flip(1).flatten(1, 2))).contiguous(memory_format=torch.channels_last)
    outputs = model(features)
    def unpack(scores):
        scores = F.interpolate(scores.float(), size=x.shape[-2:], mode="bilinear", align_corners=False)
        return torch.stack(scores.chunk(2), dim=1)
    if isinstance(outputs, tuple):
        return unpack(outputs[0]), unpack(outputs[1])
    return unpack(outputs), None


def training_loss(scores, aux, targets, class_weights):
    valid = targets[:, 0] != 255
    changed = (targets[:, 0] != targets[:, 1]) & valid
    importance = valid.float() + 2 * changed.float()
    def cover_loss(logits):
        losses = F.cross_entropy(logits.flatten(0, 1), targets.flatten(0, 1), class_weights,
                                 ignore_index=255, reduction="none").reshape_as(targets)
        return (losses * importance[:, None]).sum() / (2 * importance.sum().clamp_min(1))
    # Soft directional Dice supervises the requested differences in addition to the two date labels.
    p = scores.softmax(2)[:, :, 1:]
    delta = (p[:, 1] - p[:, 0])
    soft = torch.stack((delta.relu(), (-delta).relu()), 2).flatten(1, 2)
    truth = change_channels(targets)
    soft = soft * valid[:, None]
    positives = truth.sum((0, 2, 3))
    overlap = (soft * truth).sum((0, 2, 3))
    dice = (2 * overlap + 1) / (soft.sum((0, 2, 3)) + positives + 1)
    present = positives > 0
    change_loss = ((1 - dice) * present).sum() / present.sum().clamp_min(1)
    cover = cover_loss(scores)
    if aux is not None:
        cover = cover + 0.25 * cover_loss(aux)
    return cover + 0.6 * change_loss


def change_channels(covers):
    a, b = covers.unbind(1)
    return torch.stack(((a != 1) & (b == 1), (a == 1) & (b != 1),
                        (a != 2) & (b == 2), (a == 2) & (b != 2)), 1)


@torch.inference_mode()
def evaluate(model, data, device, batch):
    model.eval()
    images, labels = data
    # All counts are at model-grid resolution; overlap classes retain separate counts.
    counts = torch.zeros((4, 3), dtype=torch.int64, device=device)
    valid_total = 0
    for start in range(0, len(images), batch):
        x = images[start:start+batch].to(device).float().div_(255)
        target = labels[start:start+batch].to(device)
        scores, _ = date_scores(model, x)
        pred = change_channels(scores.argmax(2))
        truth = change_channels(target)
        valid = target[:, :1] != 255
        for j, matches in enumerate((pred & truth, pred & ~truth, ~pred & truth)):
            counts[:, j] += (matches & valid).sum((0, 2, 3))
        valid_total += int(valid.sum())
    metrics = {}
    def ratio(n, d):
        return n / d if d else None
    for name, (tp, fp, fn) in zip(NAMES, counts.cpu().tolist()):
        metrics[name] = dict(tp=tp, fp=fp, fn=fn, iou=ratio(tp, tp+fp+fn),
                             precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn))
    ious = [m["iou"] for m in metrics.values() if m["iou"] is not None]
    return dict(pairs=len(images), valid_pixels=valid_total, classes=metrics, macro_iou=float(np.mean(ious)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--backbone", choices=("yolo", *SOURCES, "flair"), default="yolo")
    parser.add_argument("--validation-only", action="store_true", help="Leave test data for the frozen comparison")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch", type=int, default=6)
    parser.add_argument("--size", type=int, default=256)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--allow-unverified-quality", action="store_true")
    args = parser.parse_args()
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    if min(args.epochs, args.batch) <= 0 or args.size < 64 or args.size % 32:
        parser.error("Use positive epochs/batch and a grid size divisible by 32")
    device = torch.device(args.device)
    torch.set_num_threads(4)
    torch.manual_seed(42)
    rng = np.random.default_rng(42)
    rows = load_rows()
    if args.backbone == "yolo":
        architecture, source, checksum = CONFIG_NAME, "Ultralytics YOLO26n-sem Cityscapes", SOURCE_SHA
        model = new_model(args.weights)
    else:
        flair = args.backbone == "flair"
        repo, revision, _, checksum = (TRANSFER_SOURCES if flair else SOURCES)[args.backbone]
        architecture = "paired-flair-resnet34-v1" if flair else "paired-resnet18-v1"
        source = f"https://huggingface.co/{repo}/tree/{revision}"
        if digest(args.weights) != checksum:
            raise ValueError("Pretrained backbone checksum mismatch")
        model = PairedResNet(flair=flair)
        state = torch.load(args.weights, map_location="cpu", weights_only=True)
        state = state.get("state_dict", state)
        prefix = "model.seg_model.encoder." if flair else ""
        model.encoder.load_state_dict({k:state[prefix + k] for k in model.encoder.state_dict()}, strict=True)
    model.to(device, memory_format=torch.channels_last)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    save_json(out / "config.json", dict(architecture=architecture, channels=["R","G","B"]*2,
        classes=["other","vegetation","water"], seed=42, input_size=args.size, batch=args.batch, epochs=args.epochs,
        weights_sha256=checksum, pretrained_source=source, backbone=args.backbone,
        learning_rate=0.0008, optimizer="AdamW + cosine", source_index_sha256=digest(INDEX),
        ultralytics=ultralytics.__version__, torch=str(torch.__version__), device=str(device),
        hardware=torch.cuda.get_device_name(device) if device.type=="cuda" else "CPU",
        splits=dict(Counter(r["split"] for r in rows)), allow_unverified_quality=args.allow_unverified_quality,
        resolution="Full scene resized to model grid, BOX for RGB, nearest for reference classes",
        code_sha256={p.name:digest(p) for p in (Path(__file__), ROOT / "src/nvip_imagery/yolo_pairs.py",
                                                ROOT / "src/nvip_imagery/paired_resnet.py")}))
    train = load_split(rows, "train", args.size)
    val = load_split(rows, "val", args.size)
    y = train[1].numpy()
    frequencies = np.array([np.count_nonzero(y == c) for c in range(3)])
    weights = torch.tensor(np.sqrt(frequencies.max()/frequencies).clip(1,4), dtype=torch.float32, device=device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.0008, weight_decay=0.001)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, args.epochs, eta_min=0.00005)
    best, history = -1, []
    for epoch in range(1, args.epochs+1):
        tick = time.perf_counter()
        model.train()
        perm = torch.randperm(len(y))
        running = torch.zeros((), device=device)
        for batch_ids in perm.split(args.batch):
            x = train[0][batch_ids].to(device).float().div_(255)
            target = train[1][batch_ids].to(device).long()
            k = int(rng.integers(4))
            x, target = x.rot90(k, (-2,-1)), target.rot90(k, (-2,-1))
            if rng.random() < 0.5:
                x, target = x.flip((-1,)), target.flip((-1,))
            opt.zero_grad(set_to_none=True)
            scores, aux = date_scores(model, x)
            loss = training_loss(scores, aux, target, weights)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5, error_if_nonfinite=True)
            opt.step()
            running += loss.detach() * len(batch_ids)
        schedule.step()
        val_metrics = evaluate(model, val, device, args.batch)
        row = dict(epoch=epoch, loss=float(running)/len(y), validation=val_metrics, seconds=time.perf_counter()-tick)
        history.append(row)
        save_json(out / "history.json", history)
        if val_metrics["macro_iou"] > best:
            best = val_metrics["macro_iou"]
            tmp = out / "checkpoint.partial"
            torch.save(dict(model=model.state_dict(), size=args.size, epoch=epoch, architecture=architecture), tmp)
            tmp.replace(out / "best.pt")
        print(f"Epoch {epoch}/{args.epochs} loss {row['loss']:.3f} val change mIoU {val_metrics['macro_iou']:.4f} ({row['seconds']:.1f}s)", flush=True)
    if args.validation_only:
        return
    state = torch.load(out / "best.pt", map_location=device, weights_only=True)
    model.load_state_dict(state["model"])
    test = load_split(rows, "test", args.size)
    result = evaluate(model, test, device, args.batch)
    save_json(out / "results.json", dict(best_epoch=state["epoch"], checkpoint_sha256=digest(out/"best.pt"),
        validation=history[state["epoch"]-1]["validation"], held_out_test=result))
    print(f"Held-out change mIoU {result['macro_iou']:.4f}", flush=True)


if __name__ == "__main__":
    main()
