"""Replay documented city controls and fixed spatial perturbations on the validation-selected policy."""

import argparse, json
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
from robustness_data import ROOT
from nvip_imagery.registration import align
from nvip_imagery.relative_cover import ambiguity_reason
from nvip_imagery.lighting import spatial_reason
from nvip_imagery.robust_policy import registered_grid, vegetation_flags
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.yolo_pairs import paired_grid


def run(city, real, art, policy, out):
    lock = json.loads(policy.read_bytes())["policy"]
    model = onnx_session(art / (lock["candidate"] + ".onnx"))
    sentinel = onnx_session(
        ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx"
    )
    report = defaultdict(list)

    def check(kind, name, a, b):
        ims = list(map(Image.fromarray, (a, b)))
        grid, obs, _ = paired_grid(*ims, 256)
        a, b = grid.transpose(0, 2, 3, 1)
        aligned, support, info = align(a, b, obs)
        reason = (
            ambiguity_reason(grid, obs) or spatial_reason(a, b, obs) or info["reason"]
        )
        count = 0
        if not reason and support.any():
            feeds = {
                k: np.ascontiguousarray(v.transpose(2, 0, 1)[None])
                for k, v in [("before", a), ("after", aligned)]
            }
            p = model.run(["scores"], feeds)[0][0]
            original = paired_grid(*ims, 512)[0]
            prior = sentinel.run(["bits"], {"images": registered_grid(original, info)})[
                0
            ]
            flags = vegetation_flags(
                p[0], p[2], lock["threshold"], prior, lock["confirm"]
            )
            count = int(((flags != 0) & support)[8:-8, 8:-8].sum())
        report[kind].append(
            dict(
                city=name,
                reason=reason,
                shift=info["shift_px"],
                residual=info["residual_px"],
                evaluated=int(support.sum()) if not reason else 0,
                flags=count,
                interior=int(obs[8:-8, 8:-8].sum()),
            )
        )

    for name in json.loads((city / "selection.json").read_bytes()):
        with Image.open(city / "test" / name) as im:
            a = np.array(im.convert("RGB"))
        tint = np.uint8(np.clip(a * np.array([1.08, 0.92, 1]), 0, 255))
        half = a.copy()
        half[:, :128] = tint[:, :128]
        local = a.copy()
        local[:128] = np.roll(a[:128], 2, axis=1)
        mixed = local.copy()
        mixed[:, :128] = np.uint8(
            np.clip(mixed[:, :128] * np.array([1.08, 0.92, 1]), 0, 255)
        )
        positive = half.copy()
        positive[76:112, 73:119] = a[8:44, 35:81]
        x = np.linspace(0.72, 1.0, 256)[None, :, None]
        cases = {
            "identity": a,
            "shift": np.roll(a, 2, axis=1),
            "tint": tint,
            "dim": np.uint8(a * 0.8),
            "half_tint": half,
            "local_shift": local,
            "mixed": mixed,
            "gradient": np.uint8(a * x),
            "localized_edit": positive,
        }
        for kind, b in cases.items():
            check(kind, name, a, b)
    for name in json.loads((real / "selection.json").read_bytes())["test"]:
        with Image.open(real / "test" / name) as im:
            a = np.array(im.convert("RGB"))
        with Image.open(real / "test" / name.replace("_2019_", "_2024_")) as im:
            b = np.array(im.convert("RGB"))
        check("real", name, a, b)
    summary = {}
    for k, rows in report.items():
        summary[k] = dict(
            total=len(rows),
            evaluated=sum(bool(v["evaluated"]) for v in rows),
            below_5pct_or_withheld=sum(v["flags"] < 0.05 * v["interior"] for v in rows),
            flags=sum(v["flags"] for v in rows),
            interior=sum(v["interior"] for v in rows),
        )
    out.write_text(json.dumps(dict(summary=summary, per_scene=report), indent=2))
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("city", "real", "art", "policy", "out"):
        p.add_argument(k, type=Path)
    run(**vars(p.parse_args()))
