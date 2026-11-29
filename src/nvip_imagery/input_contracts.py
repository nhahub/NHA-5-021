"""Versioned imagery inputs. Encoded benchmark colour is not reflectance.

No implicit casts, channel selection, resizing, stretching or label interpolation.
Quality eligibility is separate from numeric validity and model compatibility.
"""
import numpy as np

POLICY = "imagery-inputs-v1"
LANDSAT_BANDS = ("blue", "green", "red", "nir08", "swir16", "swir22",
                 "qa_pixel", "qa_radsat", "qa_aerosol")
PROFILES = {
    "landsat-scd-rgb": {"bands": ("red", "green", "blue"), "dtype": "uint8"},
    "dynamic-earthnet-rgbnir": {"bands": ("red", "green", "blue", "nir"), "dtype": "uint8"},
}


def encoded_input(image, profile):
    """HWC encoded pixels -> contiguous float32 CHW in [0,1]."""
    if profile not in PROFILES:
        raise ValueError("Unknown encoded imagery profile")
    channels = len(PROFILES[profile]["bands"])
    if not isinstance(image, np.ndarray) or image.dtype != np.uint8:
        raise ValueError("Encoded benchmark input must be uint8; do not rescale reflectance as RGB")
    if image.ndim != 3 or image.shape[-1] != channels or min(image.shape[:2]) < 1:
        raise ValueError(f"Expected nonempty HWC with {channels} channels for {profile}")
    return np.ascontiguousarray(image.transpose(2, 0, 1), dtype=np.float32) / np.float32(255)


def checked_mask(mask, shape):
    if not isinstance(mask, np.ndarray) or mask.dtype != np.bool_ or mask.shape != tuple(shape):
        raise ValueError("Validity must be a boolean mask on the exact image grid")
    return mask


def checked_labels(labels, shape, classes, ignore=255):
    if (not isinstance(labels, np.ndarray) or labels.dtype != np.uint8 or
            labels.shape != tuple(shape) or np.any((labels >= classes) & (labels != ignore))):
        raise ValueError("Labels must be uint8 class IDs (or ignore=255) on the exact image grid")
    return labels


def paired_rgb_input(before, after, valid):
    a = encoded_input(before, "landsat-scd-rgb")
    b = encoded_input(after, "landsat-scd-rgb")
    if a.shape != b.shape:
        raise ValueError("Before and after images must have identical grids")
    checked_mask(valid, before.shape[:2])
    result = np.concatenate((a, b, b - a), axis=0)
    result[:, ~valid] = 0
    return np.ascontiguousarray(result)


def require_benchmark_acknowledgement(allowed):
    if not allowed:
        raise ValueError("These benchmark images have no per-pixel cloud QA and incomplete geographic "
                         "metadata. Review the input-readiness report, then pass "
                         "--allow-unverified-quality for an exploratory benchmark run. "
                         "This does not authorize website/scientific deployment.")


def landsat_c2_input(stack, bands):
    """Landsat 8/9 C2 L2: native nine-band CHW uint16 -> six-band reflectance.

    Strict screening rejects QA flags/confidence >=2, any saturation, aerosol
    fill/invalid retrieval/interpolation/high opacity, DN fill/out-of-product range.
    QA source: USGS Landsat Collection 2 Quality Assessment Bands. This is a
    conservative project policy, not a USGS guarantee of cloud-free observations.
    Negative/>1 reflectance is retained and reported, not silently clipped.
    """
    if tuple(bands) != LANDSAT_BANDS:
        raise ValueError("Landsat C2 band order does not match the declared input profile")
    if (not isinstance(stack, np.ndarray) or stack.dtype != np.uint16 or
            stack.ndim != 3 or stack.shape[0] != 9 or min(stack.shape[1:]) < 1):
        raise ValueError("Expected nonempty native CHW uint16 Landsat C2 stack with nine bands")
    dn, qa, sat, aerosol = stack[:6], stack[6], stack[7], stack[8]
    if np.any(aerosol > 255):
        raise ValueError("SR_QA_AEROSOL has bits outside its eight-bit schema")
    reasons = {
        "dn_fill_or_out_of_product_range": np.any((dn == 0) | (dn > 65455), axis=0),
        "fill_cloud_cirrus_shadow_snow": (qa & 63) != 0,
        "medium_high_or_reserved_confidence": np.logical_or.reduce(
            [((qa >> bit) & 3) >= 2 for bit in (8, 10, 12, 14)]),
        "saturation_or_terrain_occlusion": sat != 0,
        "aerosol_fill": (aerosol & 1) != 0,
        "aerosol_invalid_retrieval": (aerosol & 2) == 0,
        "aerosol_interpolated": (aerosol & 32) != 0,
        "aerosol_high": ((aerosol >> 6) & 3) == 3,
    }
    valid = ~np.logical_or.reduce(list(reasons.values()))
    reflectance = dn.astype(np.float32) * np.float32(0.0000275) - np.float32(0.2)
    outside = np.any((reflectance < 0) | (reflectance > 1), axis=0)
    reflectance[:, ~valid] = np.nan
    return np.ascontiguousarray(reflectance), valid, {
        "policy": POLICY + "/landsat-c2-strict-qa",
        "total_pixels": int(valid.size), "valid_pixels": int(valid.sum()),
        "excluded_pixels": int((~valid).sum()),
        "exclusion_counts_overlap": {name: int(mask.sum()) for name, mask in reasons.items()},
        "valid_pixels_outside_0_1_reflectance": int((valid & outside).sum()),
        "quality_status": "conservative QA screened; manual review still required",
    }


def require_same_grid(before, after):
    """Compare raster metadata before any paired subtraction; never auto-resample."""
    for key in ("crs", "transform", "height", "width"):
        if key not in before or key not in after or before[key] is None or before[key] != after[key]:
            raise ValueError(f"Paired raster grid mismatch or missing metadata: {key}")
