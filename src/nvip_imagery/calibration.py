"""NVIP Calibrated Surface Reflectance & Quality Assessment Module (F4).

Implements official physical calibration formulas, quality bitmask decoders,
and calibrated spectral index calculations for Landsat Collection 2 and
Harmonized Landsat Sentinel-2 (HLS v2.0).

References:
- USGS Landsat Collection 2 Level-2 Surface Reflectance (L2SP) User Guide
- NASA LP DAAC Harmonized Landsat Sentinel-2 (HLS) v2.0 User Guide
- McFeeters (1996) NDWI & Rouse et al. (1974) NDVI
"""

from typing import Any, Dict, Optional, Tuple
import numpy as np


def scale_landsat_c2_sr(dn: np.ndarray) -> np.ndarray:
    """Scale Landsat Collection 2 Level-2 Surface Reflectance raw DN values.

    Physical scaling formula:
        rho = DN * 0.0000275 - 0.2
    Expected physical reflectance is usually [0.0, 1.0]; retain outliers.
    Product DN range: [1, 65455]; fill=0. Never clip observations.
    Fill value (no-data): 0 -> mapped to NaN
    """
    if not isinstance(dn, np.ndarray):
        raise TypeError(f"Expected numpy ndarray, got {type(dn).__name__}")
    if dn.dtype != np.uint16:
        raise ValueError("Landsat C2 DN requires native uint16")
    dn_float = dn.astype(np.float64)
    # Fill mask
    is_fill = dn == 0
    # Apply official linear transformation
    sr = dn_float * 0.0000275 - 0.2
    sr[is_fill] = np.nan
    return sr


def scale_hls_v2_sr(dn: np.ndarray) -> np.ndarray:
    """Scale Harmonized Landsat Sentinel-2 (HLS v2.0) raw DN values.

    Physical scaling formula:
        rho = DN * 0.0001
    Valid surface reflectance range: [0.0, 1.0]
    Fill value (no-data): -9999 -> mapped to NaN
    """
    if not isinstance(dn, np.ndarray):
        raise TypeError(f"Expected numpy ndarray, got {type(dn).__name__}")
    dn_float = dn.astype(np.float64)
    is_fill = dn == -9999
    sr = dn_float * 0.0001
    sr[is_fill] = np.nan
    return sr


def decode_hls_fmask(fmask: np.ndarray) -> Dict[str, np.ndarray]:
    """Decode HLS v2.0 8-bit Fmask bitmask architecture.

    Bit 0: Cirrus
    Bit 1: Cloud
    Bit 2: Adjacent to Cloud/Shadow
    Bit 3: Cloud Shadow
    Bit 4: Snow/Ice
    Bit 5: Water
    Bits 6-7: Aerosol level (00: Climatology, 01: Low, 10: Moderate, 11: High)

    Clear pixel rule: No cirrus, cloud, cloud-adjacent, or shadow ((Fmask & 0x0F) == 0)
    and aerosol level < 3 (not high opacity).
    """
    if not isinstance(fmask, np.ndarray):
        raise TypeError(f"Expected numpy ndarray, got {type(fmask).__name__}")
    u8 = fmask.astype(np.uint8)
    cirrus = (u8 & (1 << 0)) != 0
    cloud = (u8 & (1 << 1)) != 0
    cloud_adjacent = (u8 & (1 << 2)) != 0
    cloud_shadow = (u8 & (1 << 3)) != 0
    snow_ice = (u8 & (1 << 4)) != 0
    water = (u8 & (1 << 5)) != 0
    aerosol = (u8 >> 6) & 0x03
    aerosol_high = aerosol == 3

    clear_mask = ((u8 & 0x0F) == 0) & (~aerosol_high)

    return {
        "cirrus": cirrus,
        "cloud": cloud,
        "cloud_adjacent": cloud_adjacent,
        "cloud_shadow": cloud_shadow,
        "snow_ice": snow_ice,
        "water": water,
        "aerosol_high": aerosol_high,
        "clear_mask": clear_mask,
    }


def decode_landsat_qa_pixel(qa: np.ndarray) -> Dict[str, np.ndarray]:
    """Decode USGS Landsat Collection 2 16-bit QA_PIXEL bitmask architecture.

    Bit 0: Fill (1 = fill)
    Bit 1: Dilated Cloud
    Bit 2: Cirrus
    Bit 3: Cloud
    Bit 4: Cloud Shadow
    Bit 5: Snow
    Bit 6: Clear (1 = clear)
    Bit 7: Water (1 = water)
    Bits 8-9: Cloud Confidence (00: None, 01: Low, 10: Med, 11: High)
    Bits 10-11: Cloud Shadow Confidence (00: None, 01: Low, 10: Reserved, 11: High)

    Conservative screening: bits 0-5 clear and all confidence pairs < 2.
    Aerosol and saturation screening require the other QA bands.
    """
    if not isinstance(qa, np.ndarray):
        raise TypeError(f"Expected numpy ndarray, got {type(qa).__name__}")
    if qa.dtype != np.uint16:
        raise ValueError("QA_PIXEL requires native uint16 values")
    u16 = qa
    fill = (u16 & (1 << 0)) != 0
    dilated_cloud = (u16 & (1 << 1)) != 0
    cirrus = (u16 & (1 << 2)) != 0
    cloud = (u16 & (1 << 3)) != 0
    cloud_shadow = (u16 & (1 << 4)) != 0
    snow = (u16 & (1 << 5)) != 0
    clear_flag = (u16 & (1 << 6)) != 0
    water = (u16 & (1 << 7)) != 0
    cloud_conf = (u16 >> 8) & 0x03
    shadow_conf = (u16 >> 10) & 0x03

    clear_mask = ((u16 & 63) == 0) & np.logical_and.reduce(
        [((u16 >> bit) & 3) < 2 for bit in (8, 10, 12, 14)])

    return {
        "fill": fill,
        "dilated_cloud": dilated_cloud,
        "cirrus": cirrus,
        "cloud": cloud,
        "cloud_shadow": cloud_shadow,
        "snow": snow,
        "clear_flag": clear_flag,
        "water": water,
        "cloud_confidence_high": cloud_conf == 3,
        "shadow_confidence_high": shadow_conf == 3,
        "clear_mask": clear_mask,
    }


def compute_calibrated_ndvi(
    nir: np.ndarray,
    red: np.ndarray,
    valid_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Compute Normalized Difference Vegetation Index (NDVI) from calibrated reflectance.

    Formula: (NIR - Red) / (NIR + Red)
    Valid output range: [-1.0, 1.0]
    """
    denom = nir + red
    with np.errstate(divide="ignore", invalid="ignore"):
        ndvi = np.where(np.abs(denom) > 1e-6, (nir - red) / denom, np.nan)
    if valid_mask is not None:
        ndvi[~valid_mask] = np.nan
    return ndvi


def compute_calibrated_ndwi(
    green: np.ndarray,
    nir: np.ndarray,
    valid_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Compute McFeeters Normalized Difference Water Index (NDWI) from calibrated reflectance.

    Formula: (Green - NIR) / (Green + NIR)
    Valid output range: [-1.0, 1.0]
    """
    denom = green + nir
    with np.errstate(divide="ignore", invalid="ignore"):
        ndwi = np.where(np.abs(denom) > 1e-6, (green - nir) / denom, np.nan)
    if valid_mask is not None:
        ndwi[~valid_mask] = np.nan
    return ndwi
