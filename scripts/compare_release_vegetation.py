"""Offline comparison of archived vegetation weights on fixed, local observations."""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def cases(data, holdout):
    for name, a, b, truth, valid in holdout("enriched"):
        yield "Rennes", name, a, b, truth, valid
    for folder, name, panel in data.files():
        if panel == "real20":
            (a, b), (ma, mb) = data.images(folder, name)
            yield "city", name, a, b, data.flags(ma, mb), np.ones_like(ma)
    control = data.OUT / "paired-vegetation-holdout"
    for name in data.read(control / "selection.json"):
        with Image.open(control / "test" / name) as im:
            a = np.array(im.convert("RGB"))
        tint = np.uint8(np.clip(a * [1.08, .92, 1], 0, 255))
        half = a.copy()
        half[:, :128] = tint[:, :128]
        local = a.copy()
        local[:128] = np.roll(a[:128], 2, axis=1)
        mixed = local.copy()
        mixed[:, :128] = np.uint8(np.clip(mixed[:, :128] * [1.08, .92, 1], 0, 255))
        edit = half.copy()
        edit[76:112, 73:119] = a[8:44, 35:81]
        pairs = {"dim": np.uint8(a * .8), "tint": tint, "shift": np.roll(a, 2, axis=1),
                 "half": half, "local": local, "mixed": mixed,
                 "gradient": np.uint8(a * np.linspace(.72, 1, 256)[None, :, None]),
                 "edit": edit, "identity": a, "shadow": data.shadow(a)}
        null = np.zeros(a.shape[:2], np.uint8)
        observed = np.ones_like(null, bool)
        for kind, b in pairs.items():
            # The pasted patch has no directional vegetation ground truth.
            yield kind, name, a, b, null, observed
        for dx in (.5, 1, 2, 3):
            b = cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, 0]]), (256, 256), borderMode=cv2.BORDER_WRAP)
            yield "shifted", f"{name}/{dx}", a, b, null, observed


def evaluate(args):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import city_round_data as data
    data.OUT = args.cache
    from city_round_holdout import holdout_cases
    import city_round_holdout
    city_round_holdout.STORE = args.cache / "city-round-hrscd"
    from nvip_imagery.translation_inference import TranslationVegetation
    from nvip_imagery.registered_inference import RegisteredVegetation
    from nvip_imagery.registration import warp
    from nvip_imagery.robust_policy import registered_grid, vegetation_flags
    from nvip_imagery.yolo_pairs import paired_grid

    root = args.archive_root or data.ROOT
    archives = root / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx"
    engine = TranslationVegetation(root / "models/rgb-change-v3.1", archives)
    from nvip_imagery.vegetation_change import VegetationChange
    registered_incumbent = VegetationChange(engine.sentinel, engine.manifest)
    rows = []
    for panel, name, a, b, truth, valid in cases(data, holdout_cases):
        source = (Image.fromarray(a), Image.fromarray(b))
        big = paired_grid(*source, 512)[0]
        obs = paired_grid(*source, 256)[1]
        start = time.perf_counter()
        incumbent = engine.sentinel.run(["bits"], {"images": big})[0] & 3
        old_latency = time.perf_counter() - start
        def record(arm, bits, support, reason, elapsed):
            support = support & valid
            values = data.counts(bits[valid], truth[valid], support[valid])
            interior = int(np.count_nonzero(((bits & 3) * support)[8:-8, 8:-8]))
            rows.append(dict(panel=panel, item=name, arm=arm, reason=reason,
                             counts=values, interior=interior, seconds=round(elapsed, 5)))
        record("incumbent/open", incumbent, obs, None, old_latency)
        for label, run in (("registration", RegisteredVegetation.run), ("translation", TranslationVegetation.run)):
            start = time.perf_counter()
            bits, support, _, info, reason = run(engine, *source)
            duration = time.perf_counter() - start
            record(label + "/gated", bits, support, reason, duration)
            if label == "translation":
                record("incumbent/gated", incumbent, obs if not reason else np.zeros_like(obs), reason, duration+old_latency)
            if reason:
                # Bypass abstention, retaining only independently trusted geometry.
                shift = info["shift_px"]
                trusted = shift is not None and info["residual_px"] is not None and info["residual_px"] <= 1.5 and np.hypot(*shift) <= 12
                move = trusted and np.hypot(*shift) >= .2
                second = warp(b, *shift) if move else b
                support = obs & (warp(obs.astype(np.float32), *shift) >= .9999) if move else obs
                prior = engine.sentinel.run(["bits"], {"images": registered_grid(big, info)})[0] if move else incumbent
                tensor = np.stack([a, second]).transpose(0, 3, 1, 2).copy()
                scores = engine.session.run(["scores"], {"before": tensor[:1], "after": tensor[1:]})[0][0]
                bits = vegetation_flags(scores[0], scores[2], engine.manifest["threshold"], prior, engine.manifest["confirm"])
            record(label + "/open", bits, support, None, time.perf_counter()-start)
        for gated in (True, False):
            start = time.perf_counter()
            bits, support, _, _, reason = registered_incumbent.run(*source, abstain=gated)
            record("registered incumbent/" + ("gated" if gated else "open"), bits, support, reason, time.perf_counter() - start)
        if len(rows) % 160 == 0:
            print(len(rows)//8, panel, flush=True)
    summary = defaultdict(dict)
    for arm in sorted({r["arm"] for r in rows}):
        for panel in sorted({r["panel"] for r in rows}):
            group = [r for r in rows if r["arm"] == arm and r["panel"] == panel]
            answered = [r for r in group if r["reason"] is None]
            summary[arm][panel] = dict(n=len(group), answered=len(answered),
                all_pairs=data.metrics([r["counts"] for r in group]) if panel in ("Rennes","city") else None,
                answered_only=data.metrics([r["counts"] for r in answered]) if answered and panel in ("Rennes","city") else None,
                flags=sum(r["counts"][1] for r in group), interior_flags=sum(r["interior"] for r in group))
    args.output.write_text(json.dumps({"summary":summary,"rows":rows},allow_nan=False),encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--archive-root", type=Path, help="Checkout of the archive-before-cleanup tag containing all original weights")
    evaluate(parser.parse_args())

