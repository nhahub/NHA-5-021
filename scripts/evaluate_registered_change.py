"""Run validation independently; final evaluation requires frozen gates, thresholds and weights."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image
from robustness_data import ROOT, SEED, partition, example
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.registration import align
from nvip_imagery.robust_policy import registered_grid, vegetation_flags
from nvip_imagery.lighting import normalize, spatial_reason
from nvip_imagery.relative_cover import ambiguity_reason
from nvip_imagery.yolo_pairs import paired_grid

FOLDER = ROOT / "AI/evaluations/2026-12-05"
CUTS = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
# Euclidean radius 2, including the origin.
Y, X = np.ogrid[-2:3, -2:3]
DISK = (X * X + Y * Y <= 4).astype(np.uint8)


def metrics(vec):
    tp, p, t, near_p, near_t, scored, valid = vec

    def div(x, y):
        return float(x / y) if y else None

    return dict(
        precision=div(tp, p),
        recall=div(tp, t),
        f1=div(2 * tp, p + t),
        tolerant_precision=div(near_p, p),
        tolerant_recall=div(near_t, t),
        coverage=div(scored, valid),
    )


def record(bits, ca, cb, valid, support):
    totals = np.zeros(7, np.int64)
    for flag, truth in ((1, (ca != 1) & (cb == 1)), (2, (ca == 1) & (cb != 1))):
        ref = truth & valid
        pred = ((bits & flag) != 0) & support & valid

        def dilate(m):
            return cv2.dilate(m.astype(np.uint8), DISK) != 0

        totals[:5] += [
            (pred & ref).sum(),
            pred.sum(),
            ref.sum(),
            (pred & dilate(ref)).sum(),
            (ref & dilate(pred)).sum(),
        ]
    totals[5:] = [(valid & support).sum(), valid.sum()]
    return totals


def interval(groups):
    values = np.asarray(list(groups.values()))
    rng = np.random.default_rng(SEED)
    draws = [
        metrics(v.sum(0))
        for v in values[rng.integers(len(values), size=(2000, len(values)))]
    ]
    result = {}
    for key in draws[0]:
        finite = [d[key] for d in draws if d[key] is not None]
        result[key] = dict(
            bounds=np.quantile(finite, [0.025, 0.975]).tolist() if finite else None,
            defined=len(finite),
        )
    return result


def compare(root, art, split, dest, lock=None):
    modes = (
        ["alignment", "augmented", "normalized"]
        if split == "val"
        else [lock["candidate"]]
    )
    sessions = {name: onnx_session(art / (name + ".onnx")) for name in modes}
    incumbent = onnx_session(
        ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx"
    )
    by = defaultdict(lambda: defaultdict(lambda: np.zeros(7, np.int64)))
    reasons = defaultdict(int)
    for row in partition(split):
        images, valid, ca, cb = example(root, row)
        ims = []
        for key in ("before_rgb_path", "after_rgb_path"):
            with Image.open(resolve_data_path(root, row[key])) as im:
                ims.append(im.convert("RGB"))
        original, _, _ = paired_grid(*ims, 512)
        _, obs, _ = paired_grid(*ims, 256)
        a, b = images
        legacy = incumbent.run(["bits"], {"images": original})[0]
        group = row["aoi"]
        by["incumbent"][group] += record(legacy, ca, cb, valid, obs)
        reason = ambiguity_reason(images.transpose(0, 3, 1, 2), obs)
        aligned, support, info = align(a, b, obs)
        reason = reason or spatial_reason(a, b, obs) or info["reason"]
        reasons[reason or "evaluated"] += 1
        if reason:
            support = np.zeros_like(obs)
        if support.any():
            moved = registered_grid(original, info)
            prior = (
                legacy
                if moved is original
                else incumbent.run(["bits"], {"images": moved})[0]
            )
        else:
            prior = legacy
        for name, sess in sessions.items():
            second = normalize(a, aligned, support) if name == "normalized" else aligned
            if support.any():
                inputs = {
                    k: np.ascontiguousarray(v.transpose(2, 0, 1)[None])
                    for k, v in (("before", a), ("after", second))
                }
                p = sess.run(["scores"], inputs)[0][0]
                f, r = p[0], p[2]
            else:
                f = r = np.zeros(obs.shape)
            for cut in CUTS if split == "val" else [lock["threshold"]]:
                confirms = (
                    [None, 0.02, 0.08, 0.15] if split == "val" else [lock["confirm"]]
                )
                for confirm in confirms:
                    if confirm is not None and confirm >= cut:
                        continue
                    bits = vegetation_flags(f, r, cut, prior, confirm)
                    key = (
                        f"{name}:{cut:.2f}"
                        if confirm is None
                        else f"{name}:{cut:.2f}:{confirm:.2f}"
                    )
                    by[key][group] += record(bits, ca, cb, valid, support)
    scores = {k: metrics(sum(g.values())) for k, g in by.items()}
    summary = dict(split=split, seed=SEED, pooled=scores, reasons=dict(reasons))
    if split == "val":
        best = {
            n: max(
                [k for k in scores if k.startswith(n + ":")],
                key=lambda k: scores[k]["f1"] or 0,
            )
            for n in modes
        }
        winner = max(best.values(), key=lambda k: scores[k]["f1"] or 0)
        name, cut, *confirmation = winner.split(":")
        summary["policy"] = dict(
            candidate=name,
            threshold=float(cut),
            confirm=float(confirmation[0]) if confirmation else None,
            validation_f1=scores[winner]["f1"],
            validation_pass=scores[winner]["f1"] >= scores["incumbent"]["f1"] - 0.01,
            weights_sha256=sha256((art / (name + ".onnx")).read_bytes()).hexdigest(),
            gates_sha256=sha256((FOLDER / "gates.json").read_bytes()).hexdigest(),
            baseline_sha256=sha256(
                (
                    ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx"
                ).read_bytes()
            ).hexdigest(),
        )
        keys = ["incumbent", *best.values()]
    else:
        keys = list(by)
    summary["location_counts"] = {
        k: {g: v.tolist() for g, v in by[k].items()} for k in keys
    }
    summary["count_fields"] = [
        "strict_hits",
        "predictions",
        "reference_changes",
        "near_predictions",
        "near_reference",
        "evaluated_cells",
        "eligible_cells",
    ]
    summary["intervals"] = {k: interval(by[k]) for k in keys}
    dest.write_text(json.dumps(summary, indent=2) + "\n")
    print({k: scores[k] for k in keys}, reasons, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("art", type=Path)
    p.add_argument("split", choices=["val", "test"])
    p.add_argument("dest", type=Path)
    p.add_argument("--frozen", type=Path)
    a = p.parse_args()
    lock = None
    if a.split == "test":
        if not a.frozen or a.dest.exists():
            p.error("Final evaluation requires a frozen policy and a new result file")
        lock = json.loads(a.frozen.read_bytes())
        for name, expected in lock["code_sha256"].items():
            if sha256((ROOT / name).read_text(encoding="utf8").encode()).hexdigest() != expected:
                raise ValueError("Frozen inference or evaluation code changed")
        for path, key in [
            (FOLDER / "gates.json", "gates_sha256"),
            (a.art / (lock["candidate"] + ".onnx"), "weights_sha256"),
            (
                ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx",
                "baseline_sha256",
            ),
        ]:
            if sha256(path.read_bytes()).hexdigest() != lock[key]:
                raise ValueError("Frozen artifact changed")
    compare(a.root, a.art, a.split, a.dest, lock)
