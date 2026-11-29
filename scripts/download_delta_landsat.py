#!/usr/bin/env python3
"""Collect four small, aligned 2018/2026 Landsat-8 Delta comparison pairs.

Reads public USGS Collection 2 Level 2 data via Microsoft's Planetary Computer
mirror. Native DN and QA values are retained in extracted GeoTIFF windows.
Temporary public asset signatures are never saved. This data has no change labels.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import time
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

import numpy as np
from PIL import Image
import rasterio
from rasterio.warp import transform
from rasterio.windows import Window, from_bounds, bounds

ROOT = Path(__file__).resolve().parents[1]
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token"
TOKEN_CACHE = {}
BANDS = ("blue", "green", "red", "nir08", "swir16", "swir22",
         "qa_pixel", "qa_radsat", "qa_aerosol")
AREAS = (
    ("delta_farmland", 30.95, 30.9, "177039"),
    ("burullus_lake", 30.9, 31.5, "177038"),
    ("delta_desert_edge", 30.3, 30.7, "177039"),
    ("cairo_edge", 31.15, 30.1, "177039"),
)
DATES = ((2018, "20180723"), (2026, "20260729"))


def fetch_json(url):
    for attempt in range(5):
        try:
            with urlopen(url, timeout=45) as response:
                return json.loads(response.read(4 * 1024**2))
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 4:
                raise
            retry = exc.headers.get("Retry-After", "")
            if retry.isdigit():
                delay = int(retry)
            elif retry:
                delay = max(0, (parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds())
            else:
                delay = 15 * (attempt + 1)
            print(f"Source temporarily limited ({exc.code}); waiting {delay:.0f} seconds", flush=True)
            time.sleep(delay)


def signed_asset(href):
    parsed = urlsplit(href)
    if not parsed.netloc.endswith(".blob.core.windows.net"):
        raise ValueError("Unexpected public mirror host")
    account = parsed.netloc.split(".")[0]
    container = parsed.path.strip("/").split("/")[0]
    key = (account, container)
    token = TOKEN_CACHE.get(key)
    if token is None or (datetime.fromisoformat(token["msft:expiry"].replace("Z", "+00:00")) -
                         datetime.now(timezone.utc)).total_seconds() < 120:
        token = fetch_json(f"{TOKEN}/{account}/{container}")
        TOKEN_CACHE[key] = token
    return href + "?" + token["token"]


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def write_native_window(path, stack, profile, *, source_item, acquisition_datetime):
    """Override the last QA band's profile dtype and verify lossless DN storage."""
    if stack.dtype != np.uint16 or stack.ndim != 3 or stack.shape[0] != len(BANDS):
        raise ValueError("Expected a nine-band native uint16 stack")
    profile = profile.copy()
    profile.update(driver="GTiff", dtype="uint16", count=len(BANDS),
                   width=stack.shape[2], height=stack.shape[1], compress="deflate", nodata=None)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(stack)
        dst.descriptions = BANDS
        dst.scales = (0.0000275,) * 6 + (1,) * 3
        dst.offsets = (-0.2,) * 6 + (0,) * 3
        dst.update_tags(source_item=source_item, source_kind="unaltered native DN window",
                        acquisition_datetime=acquisition_datetime)
    with rasterio.open(path) as verified:
        if verified.dtypes != ("uint16",) * len(BANDS) or not np.array_equal(verified.read(), stack):
            raise ValueError("Stored source window differs from the original source arrays")


def save_previews(stack, directory, area, year):
    """Regenerate derived displays and QA masks from verified cached or new data."""
    qa, sat, aerosol = stack[6:]
    valid = ((qa & 0b111111) == 0) & (sat == 0) & ((aerosol >> 6) < 3)
    valid &= (aerosol & 1) == 0
    valid &= np.all(stack[:6] != 0, axis=0)
    sr = stack[:6].astype(np.float32) * 0.0000275 - 0.2
    rgb = np.moveaxis(sr[[2, 1, 0]], 0, -1)
    rgb = (np.clip(rgb / 0.3, 0, 1) ** (1 / 1.5) * 255).astype(np.uint8)
    Image.fromarray(rgb).save(directory / f"{area}_{year}_rgb.png")
    Image.fromarray(valid.astype(np.uint8) * 255).save(directory / f"{area}_{year}_valid.png")
    return valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data/Imagery_Data")
    args = parser.parse_args()
    raw = args.data.resolve() / "bronze/raw/landsat-c2-delta"
    derived = args.data.resolve() / "silver/processed/landsat-c2-delta"
    raw.mkdir(parents=True, exist_ok=True)
    derived.mkdir(parents=True, exist_ok=True)
    records = []
    items = {}
    for area, lon, lat, pathrow in AREAS:
        target_bounds = None
        reference_transform = None
        for year, date in DATES:
            item_id = f"LC08_L2SP_{pathrow}_{date}_02_T1"
            if item_id not in items:
                meta_path = raw / (item_id + ".json")
                item = json.loads(meta_path.read_text()) if meta_path.exists() else fetch_json(
                    f"{STAC}/collections/landsat-c2-l2/items/{item_id}")
                if item["properties"]["platform"] != "landsat-8":
                    raise ValueError("Unexpected sensor")
                save_json(meta_path, item)
                items[item_id] = item
            item = items[item_id]
            dest = raw / f"{area}_{year}.tif"
            record_path = raw / f"{area}_{year}.json"
            if dest.exists():
                if not record_path.exists():
                    raise ValueError("Existing source window has no verification record")
                record = json.loads(record_path.read_text())
                if hashlib.sha256(dest.read_bytes()).hexdigest() != record["sha256"]:
                    raise ValueError("Existing source window checksum mismatch")
                with rasterio.open(dest) as src:
                    if src.dtypes != ("uint16",) * len(BANDS) or src.count != len(BANDS):
                        raise ValueError("Cached file is not a native uint16 stack; quarantine and recollect it")
                    stack = src.read(); profile = src.profile
                    target_bounds = src.bounds; reference_transform = src.transform
                save_previews(stack, derived, area, year)
                records.append(record)
                print(f"Verified cached {area}, {year}", flush=True)
                continue
            arrays, assets = [], []
            for key in BANDS:
                href = item["assets"][key]["href"]
                signed = signed_asset(href)
                # Range reads retrieve the source blocks needed by this fixed window.
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                                  CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".TIF,.tif",
                                  GDAL_HTTP_TIMEOUT="45", GDAL_HTTP_MAX_RETRY="2",
                                  GDAL_HTTP_RETRY_DELAY="2", VSI_CACHE="TRUE"):
                    with rasterio.open(signed) as src:
                        if src.crs.to_epsg() != 32636 or src.res != (30, 30):
                            raise ValueError("Unexpected source grid")
                        if target_bounds is None:
                            x, y = transform("EPSG:4326", src.crs, [lon], [lat])
                            row, col = src.index(x[0], y[0])
                            window = Window(col - 256, row - 256, 512, 512)
                            target_bounds = bounds(window, src.transform)
                        else:
                            window = from_bounds(*target_bounds, transform=src.transform).round_offsets().round_lengths()
                        if (window.width != 512 or window.height != 512 or
                                window.col_off < 0 or window.row_off < 0 or
                                window.col_off + 512 > src.width or window.row_off + 512 > src.height):
                            raise ValueError("Requested window leaves source image")
                        grid = src.window_transform(window)
                        if reference_transform is None:
                            reference_transform = grid
                        if not grid.almost_equals(reference_transform):
                            raise ValueError("Source grids are not aligned; explicit registration required")
                        arrays.append(src.read(1, window=window))
                        profile = src.profile.copy()
                        assets.append({"band": key, "url": href,
                                       "source_window": [window.col_off, window.row_off, 512, 512]})
                print(f"Read {area} {year}: {key}", flush=True)
            stack = np.stack(arrays)
            if stack.dtype != np.uint16:
                raise ValueError("Expected native uint16 source values")
            profile["transform"] = reference_transform
            write_native_window(dest, stack, profile, source_item=item_id,
                                acquisition_datetime=item["properties"]["datetime"])
            valid = save_previews(stack, derived, area, year)
            record = {"area": area, "year": year, "source_item": item_id,
                      "acquisition_datetime": item["properties"]["datetime"],
                      "path": dest.relative_to(ROOT).as_posix(), "bands": list(BANDS),
                      "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
                      "bytes": dest.stat().st_size, "shape": list(stack.shape),
                      "dtype": "uint16", "crs": "EPSG:32636", "pixel_size_m": 30,
                      "transform": list(reference_transform)[:6], "assets": assets,
                      "valid_pixels": int(valid.sum()), "total_pixels": int(valid.size),
                      "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                      "ground_truth_change_labels": False,
                      "native_dn_roundtrip_verified": True,
                      "qa_policy": "Exclude QA_PIXEL bits 0-5, any saturation, aerosol fill/high aerosol, DN fill",
                      "processing": "Native source pixels extracted to aligned window, no resampling",
                      "display_only": "RGB uses fixed 0..0.3 reflectance stretch and gamma 1.5"}
            save_json(record_path, record)
            records.append(record)
    save_json(args.data / "gold/catalogs/nile-delta-landsat-pairs.json", {
        "purpose": "Unlabelled application-domain review, never benchmark ground truth",
        "provider": "USGS Landsat Collection 2 L2 via Microsoft Planetary Computer",
        "pairs": len(AREAS), "records": records,
        "limitations": ["Same season is not proof of equal crop stage or water conditions",
                        "Provider QA filtering is not perfect cloud removal",
                        "Pixel grids agree; ground registration accuracy remains unmeasured",
                        "No independent change labels or Nile Delta model validation"]})
    print(f"Collected {len(records)} georeferenced windows, {len(AREAS)} pairs", flush=True)


if __name__ == "__main__":
    main()
