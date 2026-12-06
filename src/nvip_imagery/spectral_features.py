"""Feature extraction for the 1024-pixel DynamicEarthNet RGB and infrared JPEG product."""

import numpy as np
from PIL import Image, ImageFilter


def spectral_features(rgb_path, infrared_path):
    with Image.open(rgb_path) as image:
        if image.mode != "RGB" or image.size != (1024, 1024):
            raise ValueError("Expected a 1024 by 1024 RGB observation")
        rgb = image.resize((256, 256), Image.Resampling.BOX)
    with Image.open(infrared_path) as image:
        if image.mode != "L" or image.size != (1024, 1024):
            raise ValueError("Unexpected infrared raster")
        nir = image.resize((256, 256), Image.Resampling.BOX)
    components = []
    for r in (0, 3):
        a = rgb.filter(ImageFilter.BoxBlur(r)) if r else rgb
        components.extend(np.asarray(a, dtype=np.float32).transpose(2, 0, 1))
    red, green, blue = components[:3]
    components.extend(
        [(green - red) / (1 + green + red), (green - blue) / (1 + green + blue)]
    )
    ir = np.asarray(nir, dtype=np.float32)
    components.extend(
        [
            ir,
            np.asarray(nir.filter(ImageFilter.BoxBlur(3)), dtype=np.float32),
            (ir - red) / (1 + ir + red),
            (green - ir) / (1 + green + ir),
        ]
    )
    return np.stack(components, axis=-1)
