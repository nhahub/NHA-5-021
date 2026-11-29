"""Prepare aligned RGB date pairs and directional change labels on one model grid."""
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

from .data_paths import resolve_data_path

NAMES = ("Vegetation gain", "Vegetation loss", "Water gain", "Water loss")
COLORS = ("#3bd46d", "#ef9c42", "#28b8ff", "#cc66ff")
COVER = np.array([0, 1, 1, 0, 0, 2, 0], dtype=np.uint8)
SOURCE_SHA = "f3f293cca764de1f93044030d8d5612de9c5ffbf37c9c8ea1b69418b73038999"
CONFIG_NAME = "yolo26n-sem.yaml"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def paired_grid(before, after, size):
    """Preserve aspect ratio with centered padding. Both dates must already be registered."""
    if before.size != after.size or before.mode != "RGB" or after.mode != "RGB":
        raise ValueError("Provide two co-registered RGB images on the same grid")
    w, h = before.size
    scale = size / max(w, h)
    rw, rh = max(1, round(w * scale)), max(1, round(h * scale))
    x, y = (size - rw) // 2, (size - rh) // 2
    box = (x, y, x + rw, y + rh)
    grid = np.zeros((2, 3, size, size), dtype=np.uint8)
    valid = np.zeros((size, size), dtype=bool)
    valid[y:y+rh, x:x+rw] = True
    for i, im in enumerate((before, after)):
        pixels = np.array(im)
        footprint = Image.fromarray(np.any(pixels != 0, axis=-1).astype(np.float32))
        valid[y:y+rh, x:x+rw] &= np.asarray(footprint.resize((rw, rh), Image.Resampling.BOX)) >= 1
        grid[i, :, y:y+rh, x:x+rw] = np.asarray(im.resize((rw, rh), Image.Resampling.BOX)).transpose(2, 0, 1)
    return grid, valid, box


def reference_pair(root, row, size):
    path = resolve_data_path(root, row["transition_path"])
    if digest(path) != row["transition_sha256"]:
        raise ValueError(f"Reference mask changed for {row['pair_id']}")
    with Image.open(resolve_data_path(root, row["before_rgb_path"])) as a, \
         Image.open(resolve_data_path(root, row["after_rgb_path"])) as b, Image.open(path) as mask:
        if a.size != (1024, 1024) or mask.size != a.size or mask.mode != "L":
            raise ValueError("Unexpected benchmark raster dimensions or labels")
        inputs, valid, _ = paired_grid(a, b, size)
        native = np.asarray(mask)
        if np.any((native >= 49) & (native != 255)):
            raise ValueError("Unknown transition code")
        support = Image.fromarray((native != 255).astype(np.float32))
        valid &= np.asarray(support.resize((size, size), Image.Resampling.BOX)) >= 1
        trans = np.array(mask.resize((size, size), Image.Resampling.NEAREST))
    trans[~valid] = 0
    labels = np.stack((COVER[trans // 7], COVER[trans % 7]))
    labels[:, ~valid] = 255
    return inputs, labels


def bits_from_cover(a, b):
    """Preserve both labels when vegetation changes directly to water or back."""
    return ((a != 1) & (b == 1)).astype(np.uint8) | (((a == 1) & (b != 1)) << 1).astype(np.uint8) | (
        ((a != 2) & (b == 2)) << 2).astype(np.uint8) | (((a == 2) & (b != 2)) << 3).astype(np.uint8)
