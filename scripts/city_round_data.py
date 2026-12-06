"""Shared city registry and pixel count definitions for the December vegetation experiments."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
E = ROOT / "AI/evaluations/2026-12-05"
OUT = ROOT.parents[1] / "output"
CACHE = OUT / "city-round-cache"
SEEDS = (41, 42, 43)


def read(path):
    return json.loads(path.read_bytes())


def save(name, value):
    (E / ("city-round-" + name + ".json")).write_text(
        json.dumps(value, indent=1, allow_nan=False) + "\n", encoding="utf-8"
    )


def city(name):
    return re.sub(r"_[^_]+_2019_\d+\.tif$", "", name)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def files():
    old = OUT / "change-errors-v3"
    rows = [(old / "test", n, "real20") for n in read(old / "selection.json")["test"]]
    for r in read(E / "followup-location-registry.json")["selected"]:
        folder = OUT / "followup-fresh" / r["partition"]
        assert all(sha(folder / f) == digest for f, digest in r["hashes"].items())
        rows.append((folder, r["tile"], "burned7"))
    assert len({city(n) for _, n, _ in rows}) == len(rows) == 27
    return rows


def folds(rows):
    names = sorted(
        {city(n) for _, n, _ in rows},
        key=lambda n: sha256(("city-cv" + n).encode()).hexdigest(),
    )
    return {name: i % 3 for i, name in enumerate(names)}


def images(folder, name):
    imgs, masks = [], []
    for n in (name, name.replace("_2019_", "_2024_")):
        with Image.open(folder / n) as im:
            imgs.append(np.array(im.convert("RGB")))
        with Image.open(folder / ("m_" + n)) as im:
            values = np.asarray(im)
            assert values.shape == (256, 256) and set(np.unique(values)) <= {0, 1, 2, 3}
            masks.append(values >= 2)
    return imgs, masks


def flags(a, b):
    return ((~a) & b).astype("uint8") + 2 * (a & (~b)).astype("uint8")


def counts(pred, truth, valid):
    p = np.where(valid, pred & 3, 0)
    return [
        int(((p == truth) & (truth != 0)).sum()),
        int((p != 0).sum()),
        int((truth != 0).sum()),
        int(((p != 0) & (truth != 0)).sum()),
        int(((p != 0) & (truth == 0)).sum()),
        int((truth == 0).sum()),
    ]


def metrics(rows):
    tp, p, t, hit, fp, stable = np.sum(rows, axis=0)

    def pct(a, b):
        return float(100 * a / b) if b else None

    return dict(f1=pct(2 * tp, p + t), localization=pct(hit, t), stable=pct(fp, stable))


def shadow(a):
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    fac = (1 - 0.30 / (1 + np.exp(-9 * (x + 0.45 * y))))[:, :, None]
    return np.uint8(a * fac)
