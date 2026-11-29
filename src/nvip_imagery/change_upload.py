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
            if max(image.size) > 4096:
                raise ValueError(f"{label}: use an image up to 4,096 pixels per side.")
            if name == "valid_mask":
                if image.mode not in ("1", "L") or getattr(image, "is_animated", False):
                    raise ValueError("Quality mask: use a grayscale PNG with only black and white pixels.")
                mask = orient_date_image(image).convert("L")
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
                images[name] = color_image(orient_date_image(image))
    if not {"before", "after"} <= images.keys():
        raise ValueError("Both before and after images are required")
    return images


def prepare_comparison(images):
    """Place the earlier image on the later image's grid without spatial registration."""
    before, after = images["before"], images["after"]
    resized = before.size != after.size
    metadata = {
        "before_dimensions": list(before.size),
        "after_dimensions": list(after.size),
        "comparison_dimensions": list(after.size),
        "earlier_resized": resized,
        "aspect_ratio_adjusted": before.width * after.height != after.width * before.height,
    }
    aligned = dict(images)
    if resized:
        r, g, b = before.split()
        coverage = ImageChops.lighter(ImageChops.lighter(r, g), b).point([0] + [255] * 255)
        coverage = coverage.resize(after.size, Image.Resampling.NEAREST)
        image = before.resize(after.size, Image.Resampling.LANCZOS)
        aligned["before"] = Image.composite(image, Image.new("RGB", after.size), coverage)

    if "valid_mask" in images:
        mask = images["valid_mask"]
        if mask.size not in (before.size, after.size):
            raise ValueError("The quality mask must match the original earlier or later image dimensions.")
        if mask.size != after.size:
            aligned["valid_mask"] = mask.resize(after.size, Image.Resampling.NEAREST)
    return aligned, metadata


def read_upload(headers, stream, details=None):
    content_type = headers.get("Content-Type", "")
    if content_type.split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise ChangeUploadError(415, "Use multipart/form-data")
    try:
        length = int(headers.get("Content-Length", "0"))
    except ValueError as error:
        raise ChangeUploadError(400, "Invalid Content-Length") from error
    if not 0 < length <= MAX_BYTES:
        raise ChangeUploadError(413, "Send at most 16 MiB including multipart framing")
    body = stream.read(length)
    if len(body) != length:
        raise ChangeUploadError(400, "Incomplete upload")
    return read_parts(body, content_type, details)
