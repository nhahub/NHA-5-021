"""Shared tabular and image feature contracts; no labels are inference inputs."""
import math
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw

WIDTH, HEIGHT = 96, 64
TABULAR_FIELDS = ("period_days", "duration_hr", "depth_ppm")


def numeric_features(mission, period_days, duration_hr, depth_ppm):
    if mission not in ("Kepler", "TESS"):
        raise ValueError("Mission must be Kepler or TESS.")
    values = [float(period_days), float(duration_hr), float(depth_ppm)]
    if not all(math.isfinite(v) and v > 0 for v in values):
        raise ValueError("Period, duration and depth must be finite positive numbers.")
    period, duration, depth = values
    if depth > 1_000_000 or period > 200_000 or duration > 10_000:
        raise ValueError("Values are outside the accepted physical/input range.")
    return np.array([np.log10(period), np.log10(duration), np.log10(depth),
                     np.log10(duration / (24 * period)), float(mission == "TESS")])


def transit_image(time, flux, quality, segment, period, epoch, duration_hours):
    """Produce a 96x64 grayscale plot of normalized folded flux within +/- 3 durations."""
    period, epoch, duration_hours = map(float, (period, epoch, duration_hours))
    if not all(math.isfinite(v) for v in (period, epoch, duration_hours)) or period <= 0 or duration_hours <= 0:
        raise ValueError("Invalid ephemeris.")
    time, flux = np.asarray(time, dtype=float), np.asarray(flux, dtype=float)
    quality, segment = np.asarray(quality), np.asarray(segment)
    valid = np.isfinite(time) & np.isfinite(flux) & (quality == 0)
    time, flux, segment = time[valid], flux[valid], segment[valid]
    if len(time) < 100:
        raise ValueError("Insufficient usable cadences.")
    normalized = np.full(flux.shape, np.nan)
    for group in np.unique(segment):
        subset = segment == group
        median = np.median(flux[subset])
        if median > 0:
            normalized[subset] = flux[subset] / median
    phase = ((time - epoch + period / 2) % period - period / 2) / (duration_hours / 24)
    valid = np.isfinite(normalized) & (np.abs(phase) <= 3)
    x, f = phase[valid], normalized[valid]
    if len(f) < 80 or np.count_nonzero(np.abs(x) <= .5) < 5:
        raise ValueError("Insufficient phase coverage near the catalog transit.")
    bins = np.linspace(-3, 3, WIDTH+1)
    bins_idx = np.clip(np.searchsorted(bins, x, side="right") - 1, 0, WIDTH-1)
    med = np.array([np.median(f[bins_idx == i]) if np.any(bins_idx == i) else np.nan for i in range(WIDTH)])
    observed = np.isfinite(med)
    if observed.sum() < 30 or observed[40:56].sum() < 5:
        raise ValueError("Insufficient populated transit bins.")
    low, high = np.percentile(med[observed], [2, 98])
    if high - low < 1e-8:
        raise ValueError("Degenerate flux range.")
    y = np.clip((high-med)/(high-low), 0, 1)*(HEIGHT-5)+2
    im = Image.new("L", (WIDTH, HEIGHT), 255)
    draw = ImageDraw.Draw(im)
    prev = None
    for i in np.flatnonzero(observed):
        point = (int(i), int(round(y[i])))
        if prev is not None and point[0] - prev[0] <= 3:
            draw.line((prev, point), fill=0, width=1)
        draw.point(point, fill=0)
        prev = point
    return im


def visual_features(image):
    """Downsample a standardized monochrome transit image to spatial occupancy features."""
    if image.size != (WIDTH, HEIGHT):
        raise ValueError(f"Upload a {WIDTH}×{HEIGHT} standardized transit plot PNG.")
    gray = image.convert("L")
    pixels = (255 - np.asarray(gray.resize((48, 32), Image.Resampling.BOX), dtype=float)) / 255
    if pixels.max() < .05 or pixels.mean() > .5:
        raise ValueError("Image is not a sparse dark transit curve on a white background.")
    return pixels.ravel()
