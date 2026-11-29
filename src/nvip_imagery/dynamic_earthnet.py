"""Explicit label/date contracts for the compressed DynamicEarthNet release.

JPEG values are learning features, not physical reflectance. Missing original
georeferencing, capture times and acquisition QA are not synthesized here.
"""
from datetime import date
import hashlib
import io
import json
from pathlib import PurePosixPath

import numpy as np
from PIL import Image

CLASSES = ("impervious_surface", "agriculture", "forest_other_vegetation",
           "wetlands", "soil", "water", "snow_ice")
PALETTE = np.array([[150, 150, 150], [232, 190, 80], [38, 137, 64],
                    [155, 107, 175], [155, 106, 58], [35, 128, 220], [235, 245, 255]], np.uint8)
CHANGE_BITS = {"vegetation_gain": 1, "vegetation_loss": 2, "water_gain": 4, "water_loss": 8}
IGNORE = 255
MONTHS = [date(year, month, 1) for year in (2018, 2019) for month in range(1, 13)]
DAYS = [(value - date(2018, 1, 1)).days for value in MONTHS]


def checked_splits(value, expected_counts=None):
    if set(value) != {"train", "val", "test"}:
        raise ValueError("Expected exactly train, val and test location lists")
    owners = {}
    for split, locations in value.items():
        if not isinstance(locations, list) or not locations:
            raise ValueError("Empty or invalid location split")
        for location in locations:
            if not isinstance(location, str) or len(location.split("_")) != 3 or not all(
                    part.isdigit() for part in location.split("_")):
                raise ValueError("Unexpected location ID")
            if location in owners:
                raise ValueError("Repeated location within/across splits")
            owners[location] = split
    if expected_counts and {k: len(v) for k, v in value.items()} != expected_counts:
        raise ValueError("Location counts differ from the inspected release")
    return owners


def safe_member(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError("Unsafe archive path")
    if not path.parts or path.parts[0] != "DynamicEarthNet":
        raise ValueError("Unexpected archive root")
    return path


def read_rgb_infra(rgb_bytes, infrared_bytes, size=1024):
    arrays = []
    for body, mode in ((rgb_bytes, "RGB"), (infrared_bytes, "L")):
        with Image.open(io.BytesIO(body)) as image:
            if image.size != (size, size) or image.mode != mode:
                raise ValueError("Unexpected image size or band layout")
            image.load()
            array = np.asarray(image).copy()
        if array.dtype != np.uint8:
            raise ValueError("Compressed release must decode to uint8")
        arrays.append(array)
    return np.concatenate((arrays[0], arrays[1][..., None]), axis=-1)


def checked_labels(body, size=1024):
    labels = np.load(io.BytesIO(body), allow_pickle=False)
    if labels.shape != (24, size, size) or labels.dtype != np.uint8:
        raise ValueError("Unexpected monthly label shape/type")
    if np.any(labels >= len(CLASSES)):
        raise ValueError("Unknown land-cover label; do not silently remap")
    return labels


def transitions(before, after, valid=None):
    a, b = np.asarray(before), np.asarray(after)
    if a.shape != b.shape or a.ndim != 2:
        raise ValueError("Label maps must have the same two-dimensional shape")
    if not (np.issubdtype(a.dtype, np.integer) and np.issubdtype(b.dtype, np.integer)):
        raise ValueError("Class labels must be integers")
    if np.any(a < 0) or np.any(a >= 7) or np.any(b < 0) or np.any(b >= 7):
        raise ValueError("Unknown land-cover class")
    mask = np.ones(a.shape, bool) if valid is None else np.asarray(valid)
    if mask.shape != a.shape or mask.dtype != bool:
        raise ValueError("Valid-pixel mask must be aligned and boolean")
    # Keep all 49 from/to combinations, including seven unchanged cover types.
    semantic = (a.astype(np.uint16) * 7 + b).astype(np.uint8)
    va, vb = np.isin(a, (1, 2)), np.isin(b, (1, 2))
    wa, wb = a == 5, b == 5
    bits = ((~va & vb).astype(np.uint8) | ((va & ~vb).astype(np.uint8) << 1)
            | ((~wa & wb).astype(np.uint8) << 2) | ((wa & ~wb).astype(np.uint8) << 3))
    semantic[~mask] = IGNORE
    bits[~mask] = IGNORE
    return semantic, bits


def change_counts(bits):
    valid = bits != IGNORE
    return {name: int(((bits & bit != 0) & valid).sum()) for name, bit in CHANGE_BITS.items()}


def array_digest(array):
    digest = hashlib.sha256()
    digest.update(json.dumps([array.shape, str(array.dtype)]).encode())
    digest.update(np.ascontiguousarray(array).tobytes())
    return digest.hexdigest()


def image_validity(image):
    if image.ndim != 3 or image.shape[2] != 4 or image.dtype != np.uint8:
        raise ValueError("Expected RGB+infrared uint8 image")
    # Conservative encoded-padding exclusion, not a cloud/shadow quality mask.
    return np.any(image != 0, axis=-1)
