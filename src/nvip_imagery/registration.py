"""Masked translation registration. Shifts are later-image displacements in analysis pixels."""

import cv2
import numpy as np


def warp(image, dx, dy):
    height, width = image.shape[:2]
    return cv2.warpAffine(
        image,
        np.float32([[1, 0, -dx], [0, 1, -dy]]),
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
    )


def _gray(rgb, valid):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gray[~valid] = np.median(gray[valid]) if valid.any() else 0
    return gray


def _phase(first, second):
    h, w = first.shape
    if min(h, w) < 12 or min(first.std(), second.std()) < 2:
        return None, 0
    window = cv2.createHanningWindow((w, h), cv2.CV_32F)
    shift, response = cv2.phaseCorrelate(first.copy(), second.copy(), window)
    return np.asarray(shift), response


def feature_shifts(first, second, valid):
    a, b = first.astype(np.uint8), second.astype(np.uint8)
    corners = cv2.goodFeaturesToTrack(a, 240, 0.015, 5, mask=valid.astype(np.uint8))
    if corners is None or len(corners) < 6:
        return []
    after, ok, _ = cv2.calcOpticalFlowPyrLK(
        a, b, corners, None, winSize=(15, 15), maxLevel=2
    )
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(
        b, a, after, None, winSize=(15, 15), maxLevel=2
    )
    good = (
        ok.ravel().astype(bool)
        & ok2.ravel().astype(bool)
        & (np.linalg.norm((back - corners)[:, 0], axis=1) < 0.65)
    )
    xy = np.rint(after[:, 0]).astype(int)
    h, w = valid.shape
    good &= (xy[:, 0] >= 0) & (xy[:, 0] < w) & (xy[:, 1] >= 0) & (xy[:, 1] < h)
    good &= valid[xy[:, 1].clip(0, h - 1), xy[:, 0].clip(0, w - 1)]
    return (after - corners)[good, 0]


def estimate(first, second, valid):
    a, b = _gray(first, valid), _gray(second, valid)
    if valid.any() and np.array_equal(first[valid], second[valid]):
        return dict(
            method="identical", shift_px=[0.0, 0.0], residual_px=0.0, reason=None
        )
    global_shift, response = _phase(a, b)
    tiles = []
    for ys in np.array_split(np.arange(len(a)), 4):
        for xs in np.array_split(np.arange(a.shape[1]), 4):
            block = np.s_[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1]
            if valid[block].mean() < 0.80:
                continue
            s, r = _phase(a[block], b[block])
            if s is not None and r > 0.20:
                tiles.append(s)
    method = "phase_correlation"
    if global_shift is None or response < 0.12 or len(tiles) < 5:
        tiles = feature_shifts(a, b, valid)
        method = "tracked_features"
        global_shift = np.median(tiles, axis=0) if len(tiles) >= 6 else None
    if global_shift is None or len(tiles) < 5:
        return dict(
            method=method,
            shift_px=None,
            residual_px=None,
            reason="insufficient_alignment_evidence",
        )
    residual = float(
        np.quantile(np.linalg.norm(np.asarray(tiles) - global_shift, axis=1), 0.65)
    )
    if method == "phase_correlation" and residual > 1.5:
        tracks = feature_shifts(a, b, valid)
        if len(tracks) >= 12:
            median = np.median(tracks, axis=0)
            error = float(np.quantile(np.linalg.norm(tracks - median, axis=1), 0.65))
            if error < residual:
                method, global_shift, residual = "tracked_features", median, error
    reason = (
        "unreliable_alignment"
        if residual > 1.5 or np.linalg.norm(global_shift) > 12
        else None
    )
    return dict(
        method=method,
        shift_px=[round(float(v), 4) for v in global_shift],
        residual_px=round(residual, 4),
        reason=reason,
    )


def align(first, second, valid):
    info = estimate(first, second, valid)
    reason = info["reason"]
    if reason:
        return second, np.zeros_like(valid), info
    dx, dy = info["shift_px"]
    if np.hypot(dx, dy) < 0.20:
        return second, valid.copy(), info
    overlap = valid & (warp(valid.astype(np.float32), dx, dy) >= 0.9999)
    return warp(second, dx, dy), overlap, info
