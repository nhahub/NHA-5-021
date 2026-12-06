"""Deterministic transit-masked Kepler/TESS preprocessing shared by sample and FITS runs."""

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.stats import binned_statistic
from sklearn.model_selection import GroupShuffleSplit

VERSION = "lc-2026-12-06.1"
VIEWS = {"global": 2001, "local": 201, "odd": 201, "even": 201, "secondary": 201}


def partitions(targets):
    """Reconstruct the shipped model partitions before filtering any signal."""
    resolved = targets[targets.label.isin(["planet", "not_planet"])]
    groups = resolved.split_group.drop_duplicates().to_numpy()
    def split(values, fraction):
        return next(GroupShuffleSplit(n_splits=1, test_size=fraction, random_state=42)
                    .split(values, groups=values))
    train, rest = split(groups, 0.4)
    val, test = split(groups[rest], 0.5)
    result = dict.fromkeys(groups[train], "train")
    result.update(dict.fromkeys(groups[rest][val], "validation"))
    result.update(dict.fromkeys(groups[rest][test], "test"))
    for group in set(targets.split_group) - result.keys():
        result[group] = "unscored"
    return result


def phase(time, period, epoch):
    return (time - epoch + period / 2) % period - period / 2


def biweight(values):
    median = np.median(values)
    mad = np.median(np.abs(values - median))
    if mad <= 1e-12:
        return median
    u = (values - median) / (6 * mad)
    w = np.maximum(1 - u ** 2, 0) ** 2
    return np.average(values, weights=w)


def clean(curve, ephemerides):
    t, f, q, seg = (curve[k].to_numpy() for k in ["time", "flux", "quality", "segment"])
    valid = np.isfinite(t) & np.isfinite(f) & (q == 0) & np.isfinite(seg)
    t, f, seg = t[valid], f[valid], seg[valid]
    stitched = []
    for number in np.unique(seg):
        keep = seg == number
        x, indices = np.unique(t[keep], return_index=True)
        y = np.asarray(f[keep][indices], dtype=float)
        if len(x) < 8 or np.median(y) <= 0:
            continue
        y /= np.median(y)
        outside = np.ones(len(x), dtype=bool)
        for p, e, d in ephemerides:
            if np.all(np.isfinite([p, e, d])) and 0 < d < p:
                outside &= np.abs(phase(x, p, e)) > 0.75 * d
        # Never bridge long observing gaps with a polynomial fit.
        for chunk in np.split(np.arange(len(x)), np.flatnonzero(np.diff(x) > 0.75) + 1):
            anchors = chunk[outside[chunk]]
            if len(anchors) < 8:
                continue
            blocks = np.floor((x[anchors] - x[chunk[0]]) / 0.75).astype(int)
            windows = np.split(anchors, np.flatnonzero(np.diff(blocks)) + 1)
            knots = [(np.median(x[g]), biweight(y[g])) for g in windows if len(g) >= 3]
            if not knots:
                continue
            tx, fy = np.asarray(knots).T
            trend = (PchipInterpolator(tx, fy)(np.clip(x[chunk], tx[0], tx[-1]))
                     if len(tx) > 1 else np.full(len(chunk), fy[0]))
            if np.any(trend <= 0):
                continue
            flux = y[chunk] / trend - 1
            background = flux[outside[chunk]]
            center = np.median(background)
            sigma = max(1.4826 * np.median(abs(background - center)), 1e-8)
            accepted = flux <= center + 7 * sigma
            stitched.append((x[chunk][accepted], flux[accepted]))
    if not stitched:
        raise ValueError("no usable out-of-transit baseline")
    time, flux = (np.concatenate(col) for col in zip(*stitched))
    time, idx = np.unique(time, return_index=True)
    if len(time) < 100:
        raise ValueError("fewer than 100 usable cadences")
    return time, flux[idx]


def binned(x, flux, width, bins):
    keep = np.abs(x) <= width
    if not keep.any():
        return np.zeros(bins, dtype="float32"), np.zeros(bins, dtype=bool)
    med = binned_statistic(x[keep], flux[keep], statistic="median", bins=bins,
                           range=(-width, width)).statistic
    observed = np.isfinite(med)
    y = med[observed]
    middle = np.median(y)
    scale = max(1.4826 * np.median(abs(y - middle)), 1e-8)
    filled = np.interp(np.arange(bins), np.flatnonzero(observed), (y - middle) / scale)
    return filled.astype("float32"), observed


def views(time, flux, p, e, d):
    if not np.all(np.isfinite([p, e, d])) or not 0 < d < p:
        raise ValueError("invalid transit ephemeris")
    x = phase(time, p, e)
    cycle = np.floor((time - e) / p + 0.5).astype("int64")
    local_width = min(3 * d, p / 2)
    data = {}
    for name, bins in VIEWS.items():
        coords = phase(time, p, e + p / 2) if name == "secondary" else x
        select = np.ones(len(x), dtype=bool)
        if name in ("odd", "even"):
            select = cycle % 2 == int(name == "odd")
        data[name], data[name + "_observed"] = binned(
            coords[select], flux[select], p / 2 if name == "global" else local_width, bins)
    if data["global_observed"].mean() < .20:
        raise ValueError("global bin coverage below 20 percent")
    if data["local_observed"].mean() < .20 or np.sum(abs(x) <= d / 2) < 5:
        raise ValueError("insufficient local transit coverage")
    return data
