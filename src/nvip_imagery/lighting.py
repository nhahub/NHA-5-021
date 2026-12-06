"""Estimate whether shared structure is explained by spatial tone and displacement fields."""

import cv2
import numpy as np
from .registration import _phase


def normalize(a, b, mask):
    if mask.sum() < 32:
        return b
    first, second = a[mask], b[mask]
    scale = (first.std(0) / np.maximum(second.std(0), 1)).clip(0.5, 2)
    return (
        np.rint((b - second.mean(0)) * scale + first.mean(0))
        .clip(0, 255)
        .astype(np.uint8)
    )


def field_explains(a, b, valid, local_warp=False):
    # Fit on one spatial lattice and check disjoint pixels, including local patches.
    # Each quadrant permits smooth exposure gradients and an independent displacement.
    if valid.sum() < 256:
        return False
    h, w = valid.shape
    explained = 0
    checked = 0
    for ys in np.array_split(np.arange(h), 2):
        for xs in np.array_split(np.arange(w), 2):
            sl = np.s_[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1]
            first = a[sl]
            second = b[sl]
            mask = valid[sl].copy()
            if mask.sum() < 96:
                continue
            y, x = np.indices(mask.shape, dtype=np.float32)
            if local_warp:
                ga, gb = [
                    cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32)
                    for im in (first, second)
                ]
                ga[~mask] = 0
                gb[~mask] = 0
                shift, response = _phase(ga, gb)
                if shift is None or response < 0.16 or np.max(np.abs(shift)) > 4:
                    return False
                shift = np.where(
                    abs(shift - np.rint(shift)) < 0.2, np.rint(shift), shift
                )
                mx = (x + shift[0]).astype(np.float32)
                my = (y + shift[1]).astype(np.float32)
                second = cv2.remap(second, mx, my, cv2.INTER_LINEAR)
                mask &= (
                    cv2.remap(valid[sl].astype(np.float32), mx, my, cv2.INTER_LINEAR)
                    > 0.999
                )
            fit = mask & ((x.astype(int) % 3 == 1) & (y.astype(int) % 3 == 1))
            check = mask & ~fit
            if fit.sum() < 24:
                continue
            u = x / max(1, x.shape[1] - 1)
            v = y / max(1, y.shape[0] - 1)
            bad = np.zeros(mask.shape, bool)
            for band in range(3):
                c = first[:, :, band].astype(np.float32) / 255
                design = np.stack(
                    (
                        c,
                        c * u,
                        c * v,
                        c * u * v,
                        c * u * u,
                        c * v * v,
                        c * c,
                        np.ones_like(c),
                        u,
                        v,
                    ),
                    axis=-1,
                )
                # Saturated output values are censored observations of the tone curve.
                target = second[:, :, band]
                interior = fit & (target > 1) & (target < 254)
                fit_band = interior if interior.sum() >= 24 else fit
                coef = np.linalg.lstsq(
                    design[fit_band], target[fit_band] / 255, rcond=1e-5
                )[0]
                err = abs(np.clip(design @ coef, 0, 1) * 255 - second[:, :, band])
                bad |= err > 4
            bad &= check
            patch = cv2.boxFilter(bad.astype(np.float32), -1, (12, 12), normalize=False)
            if patch.max() > 5 or bad.sum() > max(2, 0.002 * check.sum()):
                return False
            explained += mask.sum()
            checked += check.sum()
    return bool(explained >= 0.92 * valid.sum() and checked >= 128)


def spatial_reason(first, second, valid):
    if np.array_equal(first[valid], second[valid]):
        return None
    if field_explains(first, second, valid):
        return "spatial_lighting"
    if field_explains(first, second, valid, local_warp=True):
        return "local_warp_and_lighting"
    return None
