"""Multipart input contract shared by the demo and reference servers."""

from email import policy
from email.parser import BytesParser
from io import BytesIO

import numpy as np
from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError

try:
    from pillow_heif import register_heif_opener
except ImportError:
    register_heif_opener = None
else:
    register_heif_opener(thumbnails=False, depth_images=False, aux_images=False, decode_threads=1)

ROUTE = "/api/v1/images/predict-change"
MAX_BYTES = 16 * 1024 * 1024
DATE_IMAGES = {"before": "Earlier image", "after": "Later image"}
IMAGE_FORMATS = ("JPEG", "PNG", "WEBP", "TIFF", "GIF", "BMP", "AVIF", "JPEG2000", "ICO", "PPM", "TGA", "PCX")
if register_heif_opener is not None:
    IMAGE_FORMATS += ("HEIF",)


class ChangeUploadError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def orient_date_image(image):
    if image.getexif().get(274, 1) != 1:
        return ImageOps.exif_transpose(image)
    return image


def color_image(image):
    if image.mode.startswith("I;16"):
        # Render unsigned grayscale using the fixed 16-bit display range.
        values = np.asarray(image, dtype=np.uint16)
        return Image.fromarray((values >> 8).astype(np.uint8)).convert("RGB")
    if image.mode in ("I", "F"):
        values = np.asarray(image, dtype=np.float64)
        usable = np.isfinite(values)
        rendered = np.zeros(image.size[::-1], dtype=np.uint8)
        if usable.any():
            low, high = values[usable].min(), values[usable].max()
            rendered[usable] = (1 + (values[usable] - low) / (high - low) * 254
                                if high > low else (128 if high != 0 else 0))
        return Image.fromarray(rendered).convert("RGB")
    if any(band in ("A", "a") for band in image.getbands()) or "transparency" in image.info:
        rgba = image.convert("RGBA")
        opaque = rgba.getchannel("A").point([0] * 255 + [255])
        # The model treats black padding as invalid coverage.
        return Image.composite(rgba.convert("RGB"), Image.new("RGB", rgba.size), opaque)
    return image.convert("RGB")


def read_parts(body, content_type, details=None):
    if not content_type.isascii() or "\r" in content_type or "\n" in content_type:
        raise ValueError("Invalid multipart content type")
    message = BytesParser(policy=policy.default).parsebytes(
        ("Content-Type: " + content_type + "\r\n\r\n").encode("ascii") + body
    )
    if not message.is_multipart() or message.defects:
        raise ValueError("Invalid multipart upload")
    images = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="Content-Disposition")
        if part.get_content_disposition() != "form-data" or name not in ("before", "after", "valid_mask") or name in images:
            raise ValueError("Expected before, after and an optional valid_mask")
        if part.is_multipart() or part.defects:
            raise ValueError("Each field must contain a single image")
        label = DATE_IMAGES.get(name, "Quality mask")
        formats = ("PNG",) if name == "valid_mask" else IMAGE_FORMATS
        try:
            uploaded = Image.open(BytesIO(part.get_payload(decode=True)), formats=formats)
        except UnidentifiedImageError as error:
            raise ValueError(f"{label}: this file could not be decoded. Try a standard image such as PNG, JPEG or TIFF.") from error
        with uploaded as image:
            if max(image.size) > 16384:
                raise ValueError(f"{label}: use an image up to 16,384 pixels per side.")
            if name == "valid_mask":
                if image.mode not in ("1", "L") or getattr(image, "is_animated", False):
                    raise ValueError("Quality mask: use a grayscale PNG with only black and white pixels.")
                mask = orient_date_image(image).convert("L")
                if max(mask.size) > 4096:
                    mask = ImageOps.contain(mask, (2048, 2048), Image.Resampling.NEAREST)
                colors = mask.getcolors(2)
                if colors is None or any(pixel not in (0, 255) for _, pixel in colors):
                    raise ValueError("Quality mask values must be 0 or 255.")
                images[name] = mask
            else:
                if details is not None:
                    details[name] = {
                        "format": image.format,
                        "still_selected": bool(getattr(image, "is_animated", False)),
                        "grayscale": image.mode in ("1", "L", "LA", "I", "F") or image.mode.startswith("I;16"),
                    }
                oriented = orient_date_image(image)
                if max(oriented.size) > 4096:
                    oriented = ImageOps.contain(oriented, (2048, 2048), Image.Resampling.LANCZOS)
                images[name] = color_image(oriented)
    if not {"before", "after"} <= images.keys():
        raise ValueError("Both before and after images are required")
    return images


def _gradient_map(rgb_image, size=256):
    gray = np.asarray(rgb_image.convert("L").resize((size, size), Image.Resampling.BILINEAR), dtype=np.float32)
    gx = np.diff(gray, axis=1, prepend=gray[:, :1])
    gy = np.diff(gray, axis=0, prepend=gray[:1, :])
    mag = np.hypot(gx, gy)
    mag -= mag.mean()
    std = mag.std()
    return mag / std if std > 1e-6 else mag


def estimate_translation_shift(before, after, grid=256):
    """Estimate sub-image shift (dx, dy) in `after` pixel coordinates via gradient FFT phase correlation."""
    g1 = _gradient_map(before, grid)
    g2 = _gradient_map(after, grid)
    if float(np.std(g1)) < 1e-4 or float(np.std(g2)) < 1e-4:
        return 0, 0, False
    ncc_before = float(np.mean(g1 * g2))
    f1 = np.fft.rfft2(g1)
    f2 = np.fft.rfft2(g2)
    cross = f2 * np.conj(f1)
    denom = np.abs(cross) + 1e-8
    corr = np.fft.irfft2(cross / denom, s=(grid, grid))
    # Limit candidate shifts to 20% of frame to avoid spurious wrap-around alignment.
    max_shift = grid // 5
    sy, sx = np.unravel_index(np.argmax(corr), corr.shape)
    if sy > grid // 2:
        sy -= grid
    if sx > grid // 2:
        sx -= grid
    if (sx == 0 and sy == 0) or abs(sx) > max_shift or abs(sy) > max_shift:
        return 0, 0, False
    # Compute shifted NCC on overlapping interior only.
    x0_b, x1_b = max(0, -sx), min(grid, grid - sx)
    y0_b, y1_b = max(0, -sy), min(grid, grid - sy)
    x0_a, x1_a = max(0, sx), min(grid, grid + sx)
    y0_a, y1_a = max(0, sy), min(grid, grid + sy)
    if (x1_a - x0_a) < grid // 2 or (y1_a - y0_a) < grid // 2:
        return 0, 0, False
    p1 = g1[y0_b:y1_b, x0_b:x1_b]
    p2 = g2[y0_a:y1_a, x0_a:x1_a]
    s1, s2 = float(np.std(p1)), float(np.std(p2))
    if s1 < 1e-4 or s2 < 1e-4:
        return 0, 0, False
    ncc_after = float(np.mean(((p1 - p1.mean()) / s1) * ((p2 - p2.mean()) / s2)))
    if ncc_after > max(0.28, ncc_before + 0.08):
        dx = int(round(sx * after.width / grid))
        dy = int(round(sy * after.height / grid))
        if dx != 0 or dy != 0:
            return dx, dy, True
    return 0, 0, False


def prepare_comparison(images, *, register=True):
    """Place the earlier image on the later image's grid, preserving aspect ratio when mismatched and registering small shifts."""
    from .yolo_pairs import border_padding_mask

    before, after = images["before"], images["after"]
    resized = before.size != after.size
    ratio_before = before.width / before.height
    ratio_after = after.width / after.height
    ratio_diff = abs(ratio_before - ratio_after) / max(ratio_before, ratio_after)
    metadata = {
        "before_dimensions": list(before.size),
        "after_dimensions": list(after.size),
        "comparison_dimensions": list(after.size),
        "earlier_resized": resized,
        "aspect_ratio_adjusted": before.width * after.height != after.width * before.height,
        "alignment_applied": False,
        "alignment_shift": [0, 0],
    }
    aligned = dict(images)
    mask = images.get("valid_mask")
    if mask is not None and mask.size not in (before.size, after.size):
        raise ValueError("The joint quality mask must match either observation's grid")
    earlier_mask = mask is not None and resized and mask.size == before.size
    if resized:
        usable = ~border_padding_mask(np.asarray(before))
        if ratio_diff > 0.20 and min(before.size) >= 16:
            # Preserve proportions on large aspect mismatches (e.g., 16:9 vs 4:3, portrait vs landscape).
            scale = min(after.width / before.width, after.height / before.height)
            fit_w = max(1, round(before.width * scale))
            fit_h = max(1, round(before.height * scale))
            ox = (after.width - fit_w) // 2
            oy = (after.height - fit_h) // 2
            resized_img = before.resize((fit_w, fit_h), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", after.size)
            if not usable.all():
                cov = Image.fromarray((usable.astype(np.uint8) * 255)).resize((fit_w, fit_h), Image.Resampling.NEAREST)
                canvas.paste(resized_img, (ox, oy), cov)
            else:
                canvas.paste(resized_img, (ox, oy))
            aligned["before"] = canvas
            if earlier_mask:
                coverage = Image.new("L", after.size)
                coverage.paste(mask.resize((fit_w, fit_h), Image.Resampling.NEAREST), (ox, oy))
                aligned["valid_mask"] = coverage
        else:
            if not usable.all():
                coverage = Image.fromarray((usable.astype(np.uint8) * 255)).resize(after.size, Image.Resampling.NEAREST)
                image = before.resize(after.size, Image.Resampling.LANCZOS)
                aligned["before"] = Image.composite(image, Image.new("RGB", after.size), coverage)
            else:
                aligned["before"] = before.resize(after.size, Image.Resampling.LANCZOS)
            if earlier_mask:
                aligned["valid_mask"] = mask.resize(after.size, Image.Resampling.NEAREST)

    # Attempt safe shift registration on real-world shifted frames when dimensions >= 32.
    if register and min(after.size) >= 32 and "valid_mask" not in images:
        dx, dy, shifted = estimate_translation_shift(aligned["before"], after)
        if shifted:
            shifted_canvas = Image.new("RGB", after.size)
            shifted_canvas.paste(aligned["before"], (dx, dy))
            aligned["before"] = shifted_canvas
            metadata["alignment_applied"] = True
            metadata["alignment_shift"] = [dx, dy]

    return aligned, metadata


def upload_length(headers):
    if headers.get("Transfer-Encoding") is not None:
        raise ChangeUploadError(400, "Transfer-Encoding is unsupported for satellite uploads")
    lengths = [value.strip(" \t") for value in headers.get_all("Content-Length", [])]
    if len(lengths) > 1 or (lengths and not (lengths[0].isascii() and lengths[0].isdigit())):
        raise ChangeUploadError(400, "Invalid Content-Length")
    try:
        length = int(lengths[0]) if lengths else 0
    except ValueError as error:
        raise ChangeUploadError(400, "Invalid Content-Length") from error
    if not 0 < length <= MAX_BYTES:
        raise ChangeUploadError(413, "Send at most 16 MiB including multipart framing")
    return length


def check_upload_type(headers):
    content_type = headers.get("Content-Type", "")
    if content_type.split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise ChangeUploadError(415, "Use multipart/form-data")
    return content_type


def read_upload(headers, stream, details=None):
    content_type = check_upload_type(headers)
    length = upload_length(headers)
    body = stream.read(length)
    if len(body) != length:
        raise ChangeUploadError(400, "Incomplete upload")
    return read_parts(body, content_type, details)
