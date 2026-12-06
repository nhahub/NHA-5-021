"""Directional vegetation evidence learned from paired urban Sentinel-2 tiles."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def features(image):
    rgb = image.convert("RGB")
    bands = [np.asarray(rgb, dtype=np.float32)]
    for radius in (2, 7):
        bands.append(
            np.asarray(rgb.filter(ImageFilter.BoxBlur(radius)), dtype=np.float32)
        )
    luminance = np.asarray(rgb.convert("L"), dtype=np.float32)
    variation = Image.fromarray(
        np.abs(luminance - bands[1].mean(axis=2)).clip(0, 255).astype(np.uint8)
    )
    texture = np.asarray(variation.filter(ImageFilter.BoxBlur(3)), dtype=np.float32)
    colors = bands[0]
    total = np.maximum(1, colors.sum(axis=2))
    return np.dstack(
        (*bands, texture, colors[:, :, 1] / total, colors[:, :, 2] / total)
    )


def forest_scores(rows, forest):
    indices = np.arange(len(rows))
    output = np.zeros((len(rows), forest["value"].shape[1]), dtype=np.float64)
    for root in forest["roots"]:
        node = np.full(len(rows), root, dtype=np.int32)
        for _ in range(int(forest["depth"])):
            # Both branches at a leaf loop to the leaf, including shallower trees.
            left = rows[indices, forest["feature"][node]] <= forest["threshold"][node]
            node = np.where(left, forest["left"][node], forest["right"][node])
        output += forest["value"][node]
    return output / len(forest["roots"])


def cover_scores(image, forest):
    rows = features(image).reshape(-1, 12)
    return forest_scores(rows, forest).reshape(image.height, image.width, 3)


def directional_scores(first, second, forest):
    rows = np.concatenate((first, second, second - first), axis=-1)
    return forest_scores(rows.reshape(-1, rows.shape[-1]), forest)[:, 1].reshape(
        first.shape[:2]
    )


def change_flags(before, after, thresholds):
    bits = np.zeros(before.shape[:2], dtype=np.uint8)
    for cover, gain, loss, (high, low) in zip(
        (1, 2), (1, 4), (2, 8), thresholds, strict=True
    ):
        a, b = before[:, :, cover], after[:, :, cover]
        bits[(a <= low) & (b >= high)] |= gain
        bits[(b <= low) & (a >= high)] |= loss
    return bits


V2_ARTIFACT = Path(__file__).resolve().parents[2] / "AI/models/urban-vegetation-v2.npz"
V2_SHA256 = "52b023837f4e4254459f99ba5a0df44419e56676640f24d6d4c2b8f7134af623"


ARTIFACT = V2_ARTIFACT.with_name("urban-vegetation-v3.onnx")
ARTIFACT_SHA256 = "181660c557f22092fe71a9a7c3521bc7ad3e66dbff53cf8f08e057eb5303cdcd"
DECISION_CUT = 0.4099999999999998


class UrbanModelUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_forest():
    try:
        if sha256(V2_ARTIFACT.read_bytes()).hexdigest() != V2_SHA256:
            raise UrbanModelUnavailable("Urban vegetation model checksum mismatch")
        with np.load(V2_ARTIFACT, allow_pickle=False) as archive:
            return dict(archive)
    except (OSError, ValueError) as exc:
        raise UrbanModelUnavailable("Urban vegetation model unavailable") from exc


@lru_cache(maxsize=1)
def load_relative_session():
    from .change_prediction import onnx_session

    try:
        if sha256(ARTIFACT.read_bytes()).hexdigest() != ARTIFACT_SHA256:
            raise UrbanModelUnavailable("Urban vegetation model checksum mismatch")
        return onnx_session(ARTIFACT)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        raise UrbanModelUnavailable("Urban vegetation model unavailable") from exc


def analyze_urban_pair(before, after, valid_mask=None):
    from .change_prediction import draw_overlay, png_uri
    from .yolo_pairs import paired_grid

    from .relative_cover import ambiguity_reason, predict_relative

    session = load_relative_session()
    size = 256
    inputs, valid, box = paired_grid(before, after, size)
    if valid_mask is not None:
        x0, y0, x1, y1 = box
        support = Image.fromarray((np.asarray(valid_mask) == 255).astype(np.float32))
        valid[y0:y1, x0:x1] &= (
            np.asarray(support.resize((x1 - x0, y1 - y0), Image.Resampling.BOX)) >= 1
        )
    observed = valid.copy()
    reason = ambiguity_reason(inputs, observed)
    if reason:
        valid.fill(False)
    # Context features use up to seven neighboring cells. Exclude footprints touching missing observations.
    if valid.any() and not valid.all():
        valid = (
            np.asarray(
                Image.fromarray(valid.astype(np.uint8)).filter(
                    ImageFilter.MinFilter(15)
                )
            )
            > 0
        )
    images = [Image.fromarray(frame.transpose(1, 2, 0)) for frame in inputs]
    bits = (
        predict_relative(session, images, DECISION_CUT, observed)
        if valid.any()
        else np.zeros(valid.shape, np.uint8)
    )
    overlay = draw_overlay(bits, valid)
    scale = min(1, 1024 / max(before.size))
    preview_size = tuple(max(1, round(n * scale)) for n in before.size)
    overlay = overlay.resize(preview_size, Image.Resampling.NEAREST, box=box)
    return dict(
        model_id="urban-vegetation-v3",
        model_sha256=ARTIFACT_SHA256,
        assessment=reason or ("evaluated" if valid.any() else "insufficient_coverage"),
        valid_pixels=int(valid.sum()),
        gain_pixels=int(((bits == 1) & valid).sum()),
        loss_pixels=int(((bits == 2) & valid).sum()),
        overlay_png=png_uri(overlay),
    )
