"""One-date radiometric perturbations for labeled unchanged training crops."""

import numpy as np


def augment(image, rng):
    h, w = image.shape[:2]
    y, x = np.mgrid[-1 : 1 : complex(h), -1 : 1 : complex(w)]
    rgb = (image.astype(np.float32) / 255) ** rng.uniform(0.80, 1.22)
    rgb *= rng.uniform(0.82, 1.18, (1, 1, 3))
    gradient = 1 + rng.uniform(-0.20, 0.20) * x + rng.uniform(-0.20, 0.20) * y
    shadow = 1 - rng.uniform(0, 0.38) / (
        1 + np.exp(-9 * (x + rng.uniform(-1, 1) * y + rng.uniform(-0.8, 0.8)))
    )
    haze = rng.uniform(0, 0.09)
    return (
        np.rint(
            255
            * (
                (1 - haze) * rgb * gradient[:, :, None] * shadow[:, :, None]
                + haze
                + rng.uniform(-0.06, 0.06)
            )
        )
        .clip(0, 255)
        .astype(np.uint8)
    )
