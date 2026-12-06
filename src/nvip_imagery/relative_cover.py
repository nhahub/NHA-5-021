"""Scene-relative vegetation scores for paired, registered RGB observations."""

import numpy as np

from .city_cover import features


def relative_features(image, observed=None):
    raw = features(image)
    ranks = []
    for band in np.moveaxis(raw[:, :, :3], -1, 0):
        values = band.astype(np.uint8)
        samples = values.ravel() if observed is None else values[observed]
        hist = np.bincount(samples, minlength=256)
        midranks = (hist.cumsum() - 0.5 * hist) / samples.size
        ranks.append(midranks[values])
    return np.dstack((raw, *ranks)).astype(np.float32)


def vector(first, second):
    return np.concatenate((first, second, second - first), axis=-1).reshape(
        -1, 3 * first.shape[-1]
    )


def _global_tone_curve(first, second):
    """Every observed byte value must map to one ordered output value in each band."""
    for source, target in zip(first.T, second.T, strict=True):
        pairs = np.bincount(
            source.astype(np.int32) * 256 + target, minlength=65536
        ).reshape(256, 256)
        occupied = pairs.any(axis=1)
        if occupied.sum() < 2:
            if np.unique(target).size != 1:
                return False
            continue
        rows = pairs[occupied]
        if (np.count_nonzero(rows, axis=1) != 1).any() or (
            np.diff(rows.argmax(1)) < 0
        ).any():
            return False
    return True


def ambiguity_reason(inputs, observed):
    """Recognize exact alternative explanations on the comparable 256-cell grid."""
    a, b = inputs.transpose(0, 2, 3, 1)
    first, second = a[observed], b[observed]
    if not first.size or np.array_equal(first, second):
        return None
    if _global_tone_curve(first, second) or _global_tone_curve(second, first):
        return "global_color_transform"
    h, w = observed.shape
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dx == dy == 0:
                continue
            y0, y1 = max(0, -dy), min(h, h - dy)
            x0, x1 = max(0, -dx), min(w, w - dx)
            source = a[y0:y1, x0:x1]
            target = b[y0 + dy : y1 + dy, x0 + dx : x1 + dx]
            joint = (
                observed[y0:y1, x0:x1] & observed[y0 + dy : y1 + dy, x0 + dx : x1 + dx]
            )
            # A tiny common strip in a sparse mask cannot establish translation.
            if joint.sum() < 0.95 * first.shape[0]:
                continue
            if not np.any(np.any(source != target, axis=2) & joint):
                return "grid_translation"
    return None


def predict_relative(session, images, threshold, observed=None):
    first, second = (relative_features(image, observed) for image in images)

    def score(a, b):
        return session.run(["probability_tensor"], {"features": vector(a, b)})[0][
            :, 1
        ].reshape(a.shape[:2])

    forward = score(first, second)
    reverse = score(second, first)
    return np.where(
        (forward >= threshold) & (forward > reverse),
        1,
        np.where((reverse >= threshold) & (reverse > forward), 2, 0),
    ).astype(np.uint8)
