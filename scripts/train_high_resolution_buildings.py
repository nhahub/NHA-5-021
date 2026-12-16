"""Local development comparison, binary-only supervision for LEVIR-CD."""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch
from evaluate_vegetation_unets import UNet
from torch.nn import functional as F
from train_building_development import reverse, summarize


def objective(logits, target, binary):
    if binary:
        # Marginalize over the two directions. LEVIR-CD contains neither direction.
        logits = torch.stack([logits[:, 0], torch.logsumexp(logits[:, 1:], dim=1)], dim=1)
    n = logits.shape[1]
    flat = logits.movedim(1, -1).reshape(-1, n)
    y = target.flatten()
    ce = F.cross_entropy(flat, y, ignore_index=255, reduction="none")
    valid = y != 255
    focal = (ce * (1 - (-ce).exp()).square()).sum() / valid.sum().clamp_min(1)
    pred = flat.softmax(1)[:, 1:] * valid[:, None]
    truth = (y[:, None] == torch.arange(1, n, device=y.device)).float()
    dice = (2 * (pred * truth).sum(0) + 1) / ((pred + truth).sum(0) + 1)
    return focal + 0.35 * (1 - dice.mean())


def crop(pool, rng, binary):
    batch = []
    for i in range(8):
        data, coords = pool[rng.integers(len(pool))]
        if i < 4 and len(coords):
            point = divmod(int(rng.choice(coords)), 512)
            y, x = np.clip(np.array(point) - rng.integers(24, 104, 2), 0, 384)
        else:
            y, x = rng.integers(385, size=2)
        block = data[y : y + 128, x : x + 128].copy()
        if rng.random() < 0.5:
            block[:, :, :6] = block[:, :, [3, 4, 5, 0, 1, 2]]
            if not binary:
                block[:, :, 6] = reverse(block[:, :, 6])
        if i == 7:
            block[:, :, 3:6] = np.roll(block[:, :, :3], int(rng.integers(-2, 3)), axis=1)
            block[:, :, 6] = 0
            block[:, :2, 6] = block[:, -2:, 6] = 255
        batch.append(np.rot90(block, int(rng.integers(4))))
    return np.stack(batch)


def unpack(batch, device):
    x = torch.from_numpy(batch).to(device)
    a, b = (x[:, :, :, :6].permute(0, 3, 1, 2).float() / 255).chunk(2, dim=1)
    return a, b, x[:, :, :, 6].long()


def score(mat, binary):
    tp = int(mat[1:, 1:].sum())
    detected, changed = int(mat[:, 1:].sum()), int(mat[1:].sum())
    out = {
        "binary_f1": 2 * tp / (detected + changed) if detected + changed else None,
        "stable_false_rate": float(mat[0, 1:].sum() / mat[0].sum()),
        "binary_tp": tp,
        "predicted": detected,
        "changed": changed,
        "stable": int(mat[0].sum()),
    }
    if not binary:
        out.update(summarize(mat))
        out["directional_f1"] = (
            float(2 * (mat[1, 1] + mat[2, 2]) / (detected + changed)) if detected + changed else None
        )
    return out


@torch.inference_mode()
def evaluate(net, pool, device, binary):
    counts = np.zeros((3, 3), dtype=np.int64)
    controls = {"identical": 0, "shift2": 0, "control_pixels": 0}
    for start in range(0, len(pool), 4):
        a, b, y = unpack(np.stack([x[0] for x in pool[start : start + 4]]), device)
        pred = net(a, b).argmax(1).cpu().numpy()
        truth = y.cpu().numpy()
        ok = truth != 255
        counts += np.bincount(3 * truth[ok] + pred[ok], minlength=9).reshape(3, 3)
        if start < 20:
            for key, second in [("identical", a), ("shift2", a.roll(2, 3))]:
                result = net(a, second).argmax(1)[:, :, 8:-8]
                controls[key] += int((result != 0).sum())
            controls["control_pixels"] += result.numel()
    return dict(pairs=len(pool), **score(counts, binary), **controls)


def run(root, output, steps):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cache = root / "silver/processed"
    raw = (cache / "index.json").read_bytes()
    index = json.loads(raw)
    pools = {(k, s): [] for k in ("levir", "s2looking") for s in ("train", "val")}
    for row in index["rows"]:
        data = np.load(cache / (row["key"] + ".npy"), allow_pickle=False)
        coords = np.flatnonzero(np.isin(data[:, :, 6], [1, 2])).astype("int32")
        pools[row["source"], row["split"]].append((data, coords))
    if any(not p for p in pools.values()):
        raise ValueError("Missing source or split")
    report = {
        "development_only": True,
        "torch": torch.__version__,
        "device": device,
        "steps": steps,
        "index_sha256": hashlib.sha256(raw).hexdigest(),
        "excluded": index["excluded"],
        "sizes": {"/".join(k): len(v) for k, v in pools.items()},
        "results": [],
    }
    print(report["sizes"], flush=True)
    for seed in (41, 42, 43):
        for arm in ("direction", "mixed"):
            rng = np.random.default_rng(seed)
            torch.manual_seed(seed)
            net = UNet(True).to(device)
            optimizer = torch.optim.AdamW(net.parameters(), lr=0.002)
            t = time.perf_counter()
            if device == "cuda":
                torch.cuda.reset_peak_memory_stats()
            for i in range(steps):
                binary = arm == "mixed" and i % 4 == 0
                pool = pools["levir" if binary else "s2looking", "train"]
                a, b, y = unpack(crop(pool, rng, binary), device)
                optimizer.zero_grad(set_to_none=True)
                loss = objective(net(a, b), y, binary)
                loss.backward()
                optimizer.step()
                if i % 200 == 0:
                    print(seed, arm, i, float(loss.detach()), flush=True)
            net.eval()
            result = {"seed": seed, "arm": arm}
            for source in ("s2looking", "levir"):
                m = evaluate(net, pools[source, "val"], device, source == "levir")
                result[source] = m
                print(
                    seed,
                    arm,
                    source,
                    m["binary_f1"],
                    m.get("directional_f1"),
                    m["stable_false_rate"],
                    flush=True,
                )
            result["seconds_training_and_scoring"] = time.perf_counter() - t
            if device == "cuda":
                result["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
            out = root / f"{arm}-{seed}.pt"
            torch.save(net.state_dict(), out)
            result["weights_sha256"] = hashlib.sha256(out.read_bytes()).hexdigest()
            report["results"].append(result)
            output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--steps", type=int, default=600)
    args = cli.parse_args()
    if args.steps < 1 or args.root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        cli.error("Use a positive step count and keep weights outside the repository")
    run(args.root, args.output, args.steps)
