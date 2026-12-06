"""Label current-model errors on diagnosis cities and probe false positives on known unchanged scenes."""

import argparse
from collections import Counter
from pathlib import Path
import json

import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter, minimum_filter
from train_city_cover import features
from nvip_imagery.city_cover import directional_scores, load_forest

CODES = [
    "stable_correct",
    "correct_gain",
    "correct_loss",
    "false_change_stable_vegetation",
    "false_change_stable_nonvegetation",
    "missed_gain",
    "missed_loss",
    "gain_called_loss",
    "loss_called_gain",
]


# Palette indices retain the numeric error codes when read with NumPy.
PALETTE = [
    20,
    30,
    45,
    48,
    185,
    112,
    78,
    144,
    225,
    244,
    108,
    61,
    250,
    194,
    70,
    207,
    94,
    196,
    151,
    129,
    231,
    213,
    34,
    60,
    90,
    226,
    230,
]


def save_labels(codes, path):
    image = Image.fromarray(codes)
    image.putpalette(PALETTE)
    image.save(path)


def predict(forest, a, b):
    f = directional_scores(a, b, forest)
    r = directional_scores(b, a, forest)
    cut = float(forest["decision_cut"])
    return np.where((f >= cut) & (f > r), 1, np.where((r >= cut) & (r > f), 2, 0))


def bucket(pred, ca, cb):
    gain = ~ca & cb
    loss = ca & ~cb
    return np.select(
        [
            gain & (pred == 1),
            loss & (pred == 2),
            (pred != 0) & ca & cb,
            (pred != 0) & ~ca & ~cb,
            gain & (pred == 0),
            loss & (pred == 0),
            gain & (pred == 2),
            loss & (pred == 1),
        ],
        list(range(1, 9)),
        0,
    ).astype(np.uint8)


def audit(source, out):
    out.mkdir(exist_ok=True)
    folder = source / "test"
    forest = load_forest()
    report = {}
    strata = {}
    probes = Counter()
    expected = Counter()
    for tile in json.loads((source / "selection.json").read_bytes()):
        files = [tile, tile.replace("_2019_", "_2024_")]
        frames = []
        labels = []
        for filename in files:
            with Image.open(folder / filename) as im:
                frames.append(np.array(im.convert("RGB")))
            with Image.open(folder / ("m_" + filename)) as im:
                labels.append(np.array(im) >= 2)
        a, b = [features(Image.fromarray(rgb)) for rgb in frames]
        ca, cb = labels
        pred = predict(forest, a, b)
        labels = bucket(pred, ca, cb)
        save_labels(labels, out / (Path(tile).stem + ".png"))
        row = dict(
            zip(CODES, np.bincount(labels.ravel(), minlength=len(CODES)).tolist())
        )
        report[tile] = row
        boundary = np.zeros(ca.shape, bool)
        for mask in (ca, cb):
            boundary |= maximum_filter(mask, size=5) != minimum_filter(mask, size=5)
        delta = b[:, :, :3].mean(axis=2) - a[:, :, :3].mean(axis=2)
        for group, select in [
            ("boundary_2px", boundary),
            ("interior", ~boundary),
            ("brightness_difference_30plus", abs(delta) >= 30),
            ("brightness_difference_under30", abs(delta) < 30),
        ]:
            dest = strata.setdefault(group, Counter())
            dest.update(
                dict(
                    zip(
                        CODES,
                        np.bincount(labels[select], minlength=len(CODES)).tolist(),
                    )
                )
            )
        # One observational date with controlled perturbations always has zero real land-cover transitions.
        source_rgb = frames[0]
        for key, transformed in [
            ("identity", source_rgb),
            ("dim_20pct", source_rgb * 0.8),
            ("channel_cast", source_rgb * np.array([1.08, 0.92, 1.0])),
            ("shift_2px", np.roll(source_rgb, 2, axis=1)),
        ]:
            candidate = predict(
                forest,
                a,
                features(Image.fromarray(np.uint8(np.clip(transformed, 0, 255)))),
            )
            probes[key] += int((candidate[8:-8, 8:-8] != 0).sum())
            expected[key] += candidate[8:-8, 8:-8].size
    result = dict(
        legend=dict(enumerate(CODES)),
        cities=report,
        strata=strata,
        controlled_probes={
            k: dict(false_flags=probes[k], cells=v) for k, v in expected.items()
        },
    )
    (out / "audit.json").write_text(json.dumps(result, indent=2))
    print("strata", strata, "controlled", result["controlled_probes"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("diagnosis", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    audit(a.diagnosis, a.out)
