"""Landsat-SCD label semantics and a conservative preparation contract.

Labels describe land-cover transitions only. Class zero does not tell us the
land-cover class of unchanged pixels, so total water/vegetation cover is unknown.
"""
import re
import numpy as np

CLASSES = (
    "unchanged", "farmland_to_desert", "farmland_to_building",
    "desert_to_farmland", "desert_to_building", "desert_to_water",
    "building_to_farmland", "building_to_desert", "water_to_farmland",
    "water_to_desert",
)
PALETTE = np.array([
    [255, 255, 255], [255, 165, 0], [230, 30, 100], [70, 140, 0],
    [218, 112, 214], [0, 170, 240], [127, 235, 170], [230, 80, 0],
    [205, 220, 57], [218, 165, 32],
], dtype=np.uint8)
ORIGINAL = re.compile(r"From(?P<before>\d{4})To(?P<after>\d{4})_(?P<tile>\d+)\.png$")


def parse_original(name):
    match = ORIGINAL.fullmatch(name)
    if not match:
        return None
    before, after = int(match["before"]), int(match["after"])
    if before >= after:
        raise ValueError(f"Non-chronological pair: {name}")
    return {"year_before": before, "year_after": after,
            "spatial_group": match["tile"], "time_precision": "year"}


def validate_arrays(before, after, labels):
    if before.shape != after.shape or before.ndim != 3 or before.shape[-1] != 3:
        raise ValueError("Expected matching H x W x 3 image arrays")
    if labels.shape != before.shape[:2] or labels.dtype != np.uint8:
        raise ValueError("Expected an aligned uint8 label raster")
    if before.dtype != np.uint8 or after.dtype != np.uint8:
        raise ValueError("The benchmark inputs must be uint8 rendered RGB")
    if np.any(labels >= len(CLASSES)):
        raise ValueError("Unknown transition label")


def valid_pixels(before, after):
    """Exclude exact white/black padding; this is NOT a cloud-quality mask."""
    valid = np.ones(before.shape[:2], dtype=bool)
    for data in (before, after):
        valid &= ~np.all(data == 255, axis=-1)
        valid &= ~np.all(data == 0, axis=-1)
    return valid


def summarize(counts):
    counts = np.asarray(counts, dtype=np.int64)
    if counts.shape != (len(CLASSES),) or np.any(counts < 0):
        raise ValueError("Expected ten nonnegative transition counts")
    valid = int(counts.sum())
    def entry(gain, loss):
        return {"gain_pixels": int(gain), "loss_pixels": int(loss),
                "net_pixels": int(gain - loss),
                "net_percentage_points_of_valid_area":
                    round(100 * float(gain - loss) / valid, 5) if valid else None}
    return {
        "valid_pixels": valid, "changed_pixels": int(counts[1:].sum()),
        "water": entry(counts[5], counts[8] + counts[9]),
        "farmland": entry(counts[3] + counts[6] + counts[8], counts[1] + counts[2]),
        "scope": "Transitions within valid pixels; total cover and all vegetation are unknown",
    }


def describe_changes(counts, *, origin):
    """Produce grounded statements without inventing causes or total cover."""
    if origin not in {"reference labels", "model prediction"}:
        raise ValueError("Explicit reference/prediction origin is required")
    summary = summarize(counts)
    if not summary["valid_pixels"]:
        return [f"{origin.capitalize()}: no valid pixels are available for comparison."]
    sentences = []
    for name in ("water", "farmland"):
        change = summary[name]
        direction = "increased" if change["net_pixels"] > 0 else "decreased" if change["net_pixels"] < 0 else "had no net change"
        sentences.append(
            f"{origin.capitalize()}: {name} area {direction}; "
            f"{change['gain_pixels']:,} pixels gained and {change['loss_pixels']:,} lost "
            f"({change['net_percentage_points_of_valid_area']:+.2f} percentage points of the valid comparison area)."
        )
    return sentences


def provisional_split(group):
    """Hold tile identities together; geographic independence remains unverified."""
    if group in {"00", "01", "02"}:
        return "validation"
    if group in {"30", "31", "32"}:
        return "test"
    if group in {"10", "11", "12", "20", "21", "22"}:
        return "train"
    raise ValueError(f"Unknown spatial group: {group}")


def checked_pair_mask(before, after, labels, mask):
    """Validate a stored benchmark record before training or evaluation."""
    validate_arrays(before, after, labels)
    if mask.dtype != np.uint8 or mask.shape != labels.shape or not np.isin(mask, [0, 255]).all():
        raise ValueError("Malformed stored validity mask")
    valid = mask > 0
    if not np.array_equal(valid, valid_pixels(before, after)):
        raise ValueError("Stored mask differs from the padding policy")
    return valid


def pixel_features(before, after):
    """Rendered-color features for an exploratory baseline, not spectral indices."""
    from .input_contracts import encoded_input
    a = encoded_input(before, "landsat-scd-rgb").transpose(1, 2, 0)
    b = encoded_input(after, "landsat-scd-rgb").transpose(1, 2, 0)
    if a.shape != b.shape:
        raise ValueError("Mismatched before/after grids")
    delta = b - a
    # ExG is a visible-color feature. It is deliberately not named NDVI.
    exg_a = 2 * a[..., 1] - a[..., 0] - a[..., 2]
    exg_b = 2 * b[..., 1] - b[..., 0] - b[..., 2]
    return np.concatenate((a, b, delta, np.abs(delta),
                           exg_a[..., None], exg_b[..., None]), axis=-1)
