"""Combine a trained change score and the existing semantic model on a registered grid."""

import numpy as np
from .registration import warp


def registered_grid(original, info):
    shift = info.get("shift_px")
    if shift is None or np.hypot(*shift) < 0.20:
        return original
    scale = original.shape[-1] / 256
    copy = original.copy()
    copy[1] = warp(
        original[1].transpose(1, 2, 0), shift[0] * scale, shift[1] * scale
    ).transpose(2, 0, 1)
    return copy


def vegetation_flags(forward, reverse, cut, prior=None, confirm=None):
    if confirm is None:
        gain, loss = forward >= cut, reverse >= cut
    else:
        gain = (forward >= cut) | (((prior & 1) != 0) & (forward >= confirm))
        loss = (reverse >= cut) | (((prior & 2) != 0) & (reverse >= confirm))
    # Without a prior favoring a direction, the larger score resolves ties between competing flags.
    if confirm is None:
        gain = gain & (forward > reverse)
        loss = loss & (reverse > forward)
    else:
        both = gain & loss
        gain = gain & (~both | (forward > reverse))
        loss = loss & (~both | (reverse > forward))
    return gain.astype(np.uint8) | (loss.astype(np.uint8) << 1)
