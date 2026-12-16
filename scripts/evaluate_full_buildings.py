"""Paired evaluation of frozen pilot and full fits, with validation-only input."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from evaluate_building_symmetry import Reversible
from train_full_buildings import ROOT, DirectedNet, UNet, checked_index, digest, unpack
from train_high_resolution_buildings import score

REF = ROOT / "AI/evaluations/2026-12-15"


def eligible(rows, old):
    used = {h for r in old if r["split"] == "train" for h in r["sha256"]}
    blocked = [r["key"] for r in rows if r["split"] == "val" and used.intersection(r["sha256"])]
    return [r for r in rows if r["split"] == "val" and r["key"] not in blocked], blocked


def validation(cache, rows):
    handles = {}
    try:
        for row in rows:
            if row["split"] != "val":
                raise ValueError("Unexpected split")
            file = cache / row["file"]
            if file not in handles:
                handles[file] = file.open("rb")
            f = handles[file]
            f.seek(row["offset"])
            block = np.empty((1024, 1024, 7), np.uint8)
            if f.readinto(block) != block.nbytes or digest(block) != row["digest"]:
                raise ValueError("Validation cache mismatch")
            yield row, block
    finally:
        for handle in handles.values():
            handle.close()


def load(path, sha, model, device):
    if digest(path.read_bytes()) != sha:
        raise ValueError("Wrong checkpoint")
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    return model.to(device).eval()


def interval(matrices):
    # Conditional paired tile resampling, not a region-level confidence interval.
    draws = np.random.default_rng(20261215).integers(len(matrices), size=(2000, len(matrices)))
    totals = np.asarray(matrices, dtype=np.float64)[draws].sum(axis=1)
    changed = totals[:, :, 1:, :].sum(axis=(2, 3))
    flagged = totals[:, :, :, 1:].sum(axis=(2, 3))
    metrics = {
        "directional_f1": 2 * (totals[:, :, 1, 1] + totals[:, :, 2, 2]) / (changed + flagged),
        "loss_recall": totals[:, :, 2, 2] / totals[:, :, 2, :].sum(axis=2),
        "gain_recall": totals[:, :, 1, 1] / totals[:, :, 1, :].sum(axis=2),
        "stable_false_rate": totals[:, :, 0, 1:].sum(axis=2) / totals[:, :, 0, :].sum(axis=2),
    }
    return {key: np.quantile(x[:, 1] - x[:, 0], [0.025, 0.975]).tolist() for key, x in metrics.items()}


def pilot_grid(block):
    from PIL import Image

    rgb = [
        np.asarray(Image.fromarray(block[:, :, i : i + 3]).resize((512, 512), Image.Resampling.BOX))
        for i in (0, 3)
    ]
    return np.dstack([*rgb, block[1::2, 1::2, 6]])


def comparison(root, out):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    cache = root / "silver/full"
    data, sha = checked_index(cache)
    ref = json.loads((REF / "building-fits.json").read_bytes())
    pilot = (root / "silver/processed/index.json").read_bytes()
    if digest(pilot) != ref["index_sha256"]:
        raise ValueError("Pilot data changed")
    old = json.loads(pilot)["rows"]
    previous = {r["key"] for r in old if r["split"] == "val"}
    rows, blocked = eligible(data["rows"], old)
    fits = json.loads((root / "full-training/fit.json").read_bytes())
    if fits["input_sha256"] != sha or [f["seed"] for f in fits["fits"]] != [41, 42, 43]:
        raise ValueError("Missing or mismatched fits")
    models = [
        load(root / f"direction-{r['seed']}.pt", r["weights_sha256"], UNet(True), device)
        for r in ref["results"]
        if r["arm"] == "direction"
    ]
    candidate = [
        load(root / f"full-training/building-{f['seed']}.pt", f["sha256"], DirectedNet(), device)
        for f in fits["fits"]
    ]
    report = {
        "input_sha256": sha,
        "development_only": True,
        "excluded_from_comparison": blocked,
        "sources": {},
    }
    for src in ("s2looking", "levir"):
        selected = [r for r in rows if r["source"] == src]
        # Primary comparison uses the identical 512 grid. Secondary full-resolution evaluation is separate.
        arms = ["pilot_ensemble", "full_ensemble", "seed41", "seed42", "seed43", "full_native"]
        predictions = []
        controls = {key: {"identical": 0, "shift2": 0, "pixels": 0} for key in arms}
        reused = []
        for index, (row, block) in enumerate(validation(cache, selected)):
            a, b, y = unpack(block[None], device)
            reused.append(row["key"] in previous)

            small_a, small_b, small_y = unpack(pilot_grid(block)[None], device)
            matrices = []
            for native in (False, True):
                x, z, truth = (a, b, y) if native else (small_a, small_b, small_y)
                control = index < 20
                if control:
                    right = torch.cat([z, x, x.roll(2, 3)])
                    x = torch.cat([x, x, x])
                else:
                    right = z

                # Keep full-resolution GPU memory bounded, including the controls.
                def run(net, native=native, control=control, x=x, right=right):
                    if native and control:
                        return torch.cat([net(u, v) for u, v in zip(x.split(1), right.split(1), strict=True)])
                    return net(x, right)

                logits = torch.stack([run(net) for net in candidate])
                values = [logits.mean(0)]
                if not native:
                    values = [run(Reversible(models)), *values, *logits.unbind()]
                pred = torch.stack(values).argmax(2).cpu().numpy()
                target = truth[0].cpu().numpy()
                ok = target != 255
                for name, p in zip(arms[-1:] if native else arms[:-1], pred, strict=True):
                    if control:
                        ctrl = controls[name]
                        ctrl["pixels"] += p[1, :, 8:-8].size
                        for j, k in enumerate(["identical", "shift2"], 1):
                            ctrl[k] += int(np.count_nonzero(p[j, :, 8:-8]))
                    matrices.append(np.bincount(3 * target[ok] + p[0][ok], minlength=9).reshape(3, 3))
            predictions.append(matrices)
            if index % 50 == 0:
                print(src, index, "/", len(selected), flush=True)
        stack = np.asarray(predictions)
        source = {"pairs": len(selected), "controls": controls}
        for split, mask in [
            ("all", np.ones(len(stack), bool)),
            ("pilot", np.array(reused)),
            ("additional", ~np.array(reused)),
        ]:
            if not mask.any():
                continue
            sums = stack[mask].sum(0)
            source[split] = {
                "pairs": int(mask.sum()),
                "scores": {name: score(m, src == "levir") for name, m in zip(arms, sums, strict=True)},
            }
            if src == "s2looking":
                source[split]["paired_tile_interval"] = interval(stack[mask, :2])
        report["sources"][src] = source
        print(src, source["all"]["scores"]["full_ensemble"], flush=True)
        out.write_text(json.dumps(report, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with torch.inference_mode():
        comparison(args.root, args.out)
