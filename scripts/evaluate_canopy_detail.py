"""Evaluate local RGB contrast and explicit canopy edges on development cities."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import evaluate_vegetation_unets as base
import numpy as np
import torch
from diagnose_vegetation_coverage import check, errors
from PIL import Image
from torch.nn import functional as F
from train_vegetation_boundaries import Consensus, boundary_loss, train_edge


def features(x):
    # All terms depend on one RGB date only. No fitted statistics or infrared inputs.
    r, g, b = x.split(1, 1)
    norm = x / x.sum(1, keepdim=True).clamp_min(0.06)
    excess = (g - 0.5 * (r + b)) * 6
    contrast = excess - F.avg_pool2d(excess, 7, 1, 3, count_include_pad=False)
    rg = (g - r) / (r + g).clamp_min(0.05)
    return torch.cat([x, norm, excess, contrast, rg], dim=1)


class DetailNet(base.UNet):
    def __init__(self):
        super().__init__(False)
        self.high = base.conv(9, 8)

    def forward(self, a, b):
        return super().forward(features(a), features(b))


def contour_loss(logits, a, b):
    target = torch.cat([a, b]).unsqueeze(1).float()

    def gradient(x):
        return F.max_pool2d(x, 3, 1, 1) + F.max_pool2d(-x, 3, 1, 1)

    return F.l1_loss(gradient(logits.sigmoid()), gradient(target))


def fit(x, y, seed, contour, epochs=24):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = DetailNet().to(x.device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=0.00025)
    for _ in range(epochs):
        order = rng.permutation(len(x))
        for i in range(0, len(x), 8):
            ids = order[i : i + 8].tolist()
            u, v = rng.integers(0, 129, 2)
            a, b = x[ids, ..., u : u + 128, v : v + 128].unbind(1)
            ma, mb = y[ids, ..., u : u + 128, v : v + 128].unbind(1)
            k = int(rng.integers(4))
            a, b, ma, mb = [t.rot90(k, (-2, -1)) for t in (a, b, ma, mb)]
            # Common exposure plus small channel perturbations preserve most color edges.
            jitter = rng.uniform(0.96, 1.04, (len(ids), 3, 1, 1)) * rng.uniform(
                0.85, 1.15, (len(ids), 1, 1, 1)
            )
            b = (b * torch.from_numpy(jitter).to(b)).clamp(0, 1)
            opt.zero_grad(set_to_none=True)
            logits = net(a, b)
            loss = boundary_loss(logits, ma, mb, 0.75, False)
            if contour:
                loss = loss + 0.18 * contour_loss(logits, ma, mb)
            loss.backward()
            opt.step()
        schedule.step()
    return net.eval()


def band(masks):
    kernel = np.ones((5, 5), np.uint8)
    return np.logical_or.reduce(
        [cv2.morphologyEx(m.astype("uint8"), cv2.MORPH_GRADIENT, kernel) > 0 for m in masks]
    )


def vector(bits, truth, valid, support):
    c = base.counts(bits, truth, valid, support)
    return c["gain"] + c["loss"] + c["localization"] + c["stable"]


def run(root, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    device = "cuda" if torch.cuda.is_available() else "cpu"
    data = base.data
    cohort = data.read(root / "cohorts.json")
    names = data.read(root / "expanded-training.json")
    check(cohort, names)
    prior = data.read(data.ROOT / "AI/evaluations/2026-12-15/vegetation-boundaries.json")
    digest = hashlib.sha256()
    for split, files in [("train", names), ("test", cohort["validation"])]:
        for name in files:
            for f in [name, name.replace("_2019_", "_2024_")]:
                path = root / split / f
                digest.update((f + data.sha(path) + data.sha(path.with_name("m_" + f))).encode())
    if digest.hexdigest() != prior["input_sha256"]:
        raise ValueError("Vegetation data changed")
    out.mkdir(exist_ok=True, parents=True)
    rec = [data.images(root / "train", n) for n in names]
    x = base.tensor([img for pair, _ in rec for img in pair], device).view(-1, 2, 3, 256, 256)
    y = torch.from_numpy(np.asarray([m for _, m in rec])).to(device)
    catalog = base.ChangeModelCatalog()
    pipeline = catalog.select(catalog.default).pipeline
    panels = []
    for name, group, a, b, truth in base.cases(root / "test", cohort["validation"]):
        _, valid, _, info, reason = pipeline.run(Image.fromarray(a), Image.fromarray(b))
        shift = info["shift_px"]
        if info["mode_used"] == "registered_predicted" and shift is not None:
            b = base.warp(b, *shift)
        pair = base.tensor([a, np.where(valid[..., None], b, a)], device)
        masks = data.images(root / "test", name)[1] if group == "observed" else None
        panels.append((data.city(name), group, pair, truth, valid, reason, masks))
    report = {
        "input_sha256": digest.hexdigest(),
        "device": device,
        "torch": torch.__version__,
        "development_only": True,
        "results": [],
        "weights": {},
    }
    full, edges = {}, {}

    @torch.inference_mode()
    def score(net, arm, seed):
        rows, near, controls, misses = {}, {}, {}, []
        for city, group, pair, truth, valid, reason, masks in panels:
            bits = np.zeros_like(truth) if reason else base.predict(net, pair)
            if group != "observed":
                ctrl = controls.setdefault(group, [0, 0])
                ctrl[0] += int(reason is None)
                ctrl[1] += int(((bits != 0) & valid).sum())
                continue
            rows[city] = vector(bits, truth, np.ones_like(valid), valid)
            near[city] = vector(bits, truth, band(masks), valid)
            misses.append(errors(bits, truth, valid, masks))
        full.setdefault(arm, []).append(rows)
        edges.setdefault(arm, []).append(near)
        row = {
            "arm": arm,
            "seed": seed,
            "overall": base.metrics(list(rows.values())),
            "boundary": base.metrics(list(near.values())),
            "controls": controls,
            "cities": rows,
            "boundary_cities": near,
            "error_counts": np.sum(misses, axis=0).tolist(),
        }
        report["results"].append(row)
        print(
            arm,
            seed,
            row["overall"]["directional_f1"],
            row["boundary"]["directional_f1"],
            controls,
            flush=True,
        )

    for arm in ("edge", "contrast", "contour"):
        nets = []
        for seed in data.SEEDS:
            net = train_edge(x, y, seed, 8, False) if arm == "edge" else fit(x, y, seed, arm == "contour")
            dest = out / f"{arm}-{seed}.pt"
            torch.save(net.state_dict(), dest)
            report["weights"][dest.name] = data.sha(dest)
            score(net, arm, seed)
            nets.append(net)
        score(Consensus(nets), arm + "_ensemble", None)
        if arm == "edge":
            previous = next(r for r in prior["results"] if r["arm"] == "edge_ensemble")
            if report["results"][-1]["cities"] != previous["cities"]:
                raise ValueError("Baseline replay mismatch")
    for scope, scores in [("overall", full), ("boundary", edges)]:
        report[scope + "_ensemble_delta95"] = base.paired_intervals(
            {
                "production": scores["edge_ensemble"],
                "contrast": scores["contrast_ensemble"],
                "contour": scores["contour_ensemble"],
            }
        )
    (out / "vegetation.json").write_text(json.dumps(report, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if args.out.resolve().is_relative_to(base.data.ROOT):
        p.error("Keep training outputs outside Git")
    run(args.root, args.out)
