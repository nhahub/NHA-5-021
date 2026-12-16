"""Frozen-weight checks on the 27 previously reported cities, never a final test."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from evaluate_canopy_detail import Consensus, DetailNet, band, base, vector
from PIL import Image
from train_high_resolution_buildings import UNet


def exposure_only(early, late):
    """Does per-pixel, channel-neutral exposure explain virtually the whole image?"""
    a, b = early.astype(np.float32), late.astype(np.float32)
    if a.shape != b.shape or min(a.shape[:2]) < 32:
        return False
    # Estimate a bounded scale factor independently at each cell. The small
    # residual allows the rounding error of RGB quantization in either image.
    energy = (a * a).sum(axis=-1)
    scale = ((a * b).sum(axis=-1) / np.maximum(energy, 1)).clip(0.5, 2)
    err = np.abs(a * scale[..., None] - b).max(axis=-1)
    visible = np.abs(a - b).max(axis=-1) >= 4
    return bool(visible.mean() >= 0.05 and (err <= 1.5).mean() >= 0.999)


def guarded_flags(logits):
    """Retain a sign crossing only with a sufficient logit swing or a 2/3 vote."""
    early, late = logits[:, :, 0].unbind(1)
    mean_a, mean_b = early.mean(0), late.mean(0)
    gain = (early < 0) & (late >= 0)
    loss = (early >= 0) & (late < 0)
    hard = base.data.flags((mean_a >= 0).numpy(), (mean_b >= 0).numpy())
    swing = (mean_a - mean_b).abs().numpy()
    vote = ((hard == 1) & (gain.sum(0) >= 2).numpy()) | ((hard == 2) & (loss.sum(0) >= 2).numpy())
    return {"contour": hard, "swing": hard * (swing >= 0.20), "vote": hard * vote}


def replay(archive, out, same_cities=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    device = "cpu"
    data = base.data
    report = data.read(out / "vegetation.json")
    models = {}
    for arm in ("edge", "contrast", "contour"):
        nets = []
        for seed in data.SEEDS:
            path = out / f"{arm}-{seed}.pt"
            if data.sha(path) != report["weights"][path.name]:
                raise ValueError("Checkpoint mismatch")
            net = UNet(False) if arm == "edge" else DetailNet()
            net.load_state_dict(torch.load(path, map_location=device, weights_only=True))
            nets.append(net.eval())
        models[arm] = Consensus(nets)
    data.OUT = archive
    others = data.files()
    city_root = archive / "city-cover-78"
    if same_cities:
        others = [
            (city_root / "test", name, "dev") for name in data.read(city_root / "cohorts.json")["validation"]
        ]
    sites = {data.city(name) for names in data.read(city_root / "cohorts.json").values() for name in names}
    if same_cities:
        sites -= {data.city(name) for _, name, _ in others}
    hashes = set()
    for name in data.read(city_root / "expanded-training.json"):
        for date in (name, name.replace("_2019_", "_2024_")):
            hashes.add(data.sha(city_root / "train" / date))
    catalog = base.ChangeModelCatalog()
    pipeline = catalog.select(catalog.default).pipeline
    checks = {arm: {} for arm in [*models, "swing", "vote", "guarded_vote"]}
    scores = {scope: {arm: {} for arm in checks} for scope in ["overall", "boundary"]}
    answered = 0
    withheld = []
    digest = {}
    for folder, name, _ in others:
        city = data.city(name)
        digest[city] = [
            data.sha(folder / f)
            for date in (name, name.replace("_2019_", "_2024_"))
            for f in [date, "m_" + date]
        ]
        if city in sites or hashes.intersection(digest[city]):
            raise ValueError("City or date overlap")
        (a, b), masks = data.images(folder, name)
        truth = data.flags(*masks)
        boundary = band(masks)
        for kind, late in [
            ("observed", b),
            ("shift2", np.roll(a, 2, axis=1)),
            ("shadow", data.shadow(a)),
            ("tint", np.clip(a * np.array([0.92, 1.08, 0.93]), 0, 255).astype("uint8")),
        ]:
            _, valid, _, info, reason = pipeline.run(Image.fromarray(a), Image.fromarray(late))
            if kind == "observed":
                answered += int(reason is None)
            guard = reason is None and exposure_only(a, late)
            if guard:
                withheld.append([city, kind])
            if info["mode_used"] == "registered_predicted" and info["shift_px"] is not None:
                late = base.warp(late, *info["shift_px"])
            pair = base.tensor([a, np.where(valid[..., None], late, a)], device)
            if reason is None:
                values = {arm: base.predict(net, pair) for arm, net in models.items() if arm != "contour"}
                values.update(
                    guarded_flags(torch.stack([net(*pair.chunk(2)) for net in models["contour"].models]))
                )
            else:
                values = {arm: np.zeros_like(truth) for arm in checks}
            values["guarded_vote"] = np.zeros_like(truth) if guard else values["vote"]
            for arm, pred in values.items():
                if kind == "observed":
                    scores["overall"][arm][city] = vector(pred, truth, np.ones_like(valid), valid)
                    scores["boundary"][arm][city] = vector(pred, truth, boundary, valid)
                else:
                    ctrl = checks[arm].setdefault(kind, {"answered": 0, "false_pixels": 0})
                    ctrl["answered"] += int(reason is None and not (arm == "guarded_vote" and guard))
                    ctrl["false_pixels"] += int(((pred != 0) & valid).sum())
    result = {
        "development_only": True,
        "pairs": len(others),
        "answered": answered,
        "additional_exposure_abstentions": withheld,
        "guarded_answered": answered - sum(kind == "observed" for _, kind in withheld),
        "controls": checks,
        "hashes": digest,
    }
    for scope, arms in scores.items():
        result[scope] = {name: base.metrics(list(rows.values())) for name, rows in arms.items()}
        result[scope]["paired_95_vs_edge"] = base.paired_intervals(
            {"production": [arms["edge"]], **{k: [v] for k, v in arms.items() if k != "edge"}}
        )
        result[scope]["cities"] = arms
        print(scope, [(k, base.metrics(list(v.values()))["directional_f1"]) for k, v in arms.items()])
    (out / ("replay-ten.json" if same_cities else "replay-27.json")).write_text(
        json.dumps(result, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    with torch.inference_mode():
        replay(args.archive, args.out, True)
        replay(args.archive, args.out)
