"""Fit color evidence on labeled training observations, counting each date only once."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter


def fit(cache, catalog):
    rows = [json.loads(line) for line in catalog.read_text().splitlines()]
    train = [
        row
        for row in rows
        if row["split"] == "train"
        and row["status"] == "eligible_for_benchmark_experiment"
    ]
    with np.load(cache, allow_pickle=False) as arrays:
        images, covers = arrays["imgs"], arrays["covs"]
    counts = np.zeros((3, 16, 16, 16), dtype=float)
    seen = set()
    for i, row in enumerate(train):
        for date, key in enumerate(("before", "after")):
            obs = row[key + "_observation_id"]
            if obs in seen:
                continue
            seen.add(obs)
            rgb = images[i, date, :, ::2, ::2].astype(np.int32) // 16
            cover = covers[i, date, ::2, ::2].astype(np.int32)
            valid = cover < 3
            codes = cover * 4096 + rgb[0] * 256 + rgb[1] * 16 + rgb[2]
            counts += np.bincount(codes[valid], minlength=3 * 4096).reshape(
                counts.shape
            )
    counts = gaussian_filter(counts, sigma=(0, 0.85, 0.85, 0.85)) + 1
    probs = counts / counts.sum(axis=0)
    return np.round(255 * probs).astype(np.uint8), len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cache", "catalog", "destination"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    table, dates = fit(args.cache, args.catalog)
    np.save(args.destination, table, allow_pickle=False)
    print(
        "Training observations:",
        dates,
        "artifact SHA256:",
        hashlib.sha256(args.destination.read_bytes()).hexdigest(),
    )
