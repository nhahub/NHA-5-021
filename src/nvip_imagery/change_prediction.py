"""CPU inference and website responses for the paired satellite change models."""
import base64
from io import BytesIO
import json
import os
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image, ImageColor

from .change_upload import prepare_comparison
from .yolo_pairs import COLORS, NAMES, digest, paired_grid

DEFAULT_RELEASE = Path(__file__).resolve().parents[2] / "models/paired-land-cover-v1"
MODEL_CATALOG = Path(__file__).resolve().parents[2] / "AI/models/rgb-change-v2"
LEGACY_CATALOG = DEFAULT_RELEASE.parent / "rgb-change-v2"


REGISTERED_RELEASE = DEFAULT_RELEASE.parent / "rgb-change-v3"


def release_directory(folder):
    path = Path(folder)
    if path.resolve() == LEGACY_CATALOG:
        return MODEL_CATALOG
    if (path.resolve().parent == LEGACY_CATALOG and not (path / "model.onnx").exists()
            and (MODEL_CATALOG / path.name / "model.onnx").is_file()):
        return MODEL_CATALOG / path.name
    return path
KEYS = tuple(name.lower().replace(" ", "_") for name in NAMES)
_PALETTE = np.array([ImageColor.getrgb(c) for c in COLORS], dtype=np.uint8)


def onnx_session(weights):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = min(4, max(1, os.cpu_count() or 2))
    options.inter_op_num_threads = 1
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(str(weights), sess_options=options, providers=["CPUExecutionProvider"])


def png_uri(image):
    target = BytesIO()
    image.save(target, format="PNG", compress_level=1)
    return "data:image/png;base64," + base64.b64encode(target.getvalue()).decode("ascii")


def draw_overlay(bits, valid):
    h, w = bits.shape
    rows = np.arange(h, dtype=np.int32)[:, None]
    cols = np.arange(w, dtype=np.int32)[None, :]
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    masks = np.stack([((bits & (1 << i)) != 0) & valid for i in range(4)])
    stripe = ((rows + cols) // 2) % np.maximum(masks.sum(0), 1)
    prefix = np.zeros((h, w), dtype=np.int32)
    for i in range(4):
        hit = masks[i] & (prefix == stripe)
        if hit.any():
            rgba[hit, :3] = _PALETTE[i]
            rgba[hit, 3] = 255
        prefix += masks[i]
    rgba[~valid] = (105, 105, 105, 255)
    return Image.fromarray(rgba)


def _box_blur3(arr):
    padded = np.pad(arr, 1, mode="edge")
    return (
        padded[:-2, :-2] + padded[:-2, 1:-1] + padded[:-2, 2:]
        + padded[1:-1, :-2] + padded[1:-1, 1:-1] + padded[1:-1, 2:]
        + padded[2:, :-2] + padded[2:, 1:-1] + padded[2:, 2:]
    ) / 9.0


def structural_change_map(inputs, valid, grid):
    """Illumination-normalized structural/color difference map for arbitrary real photos."""
    a_im = Image.fromarray(inputs[0].transpose(1, 2, 0)).resize((grid, grid), Image.Resampling.BILINEAR)
    b_im = Image.fromarray(inputs[1].transpose(1, 2, 0)).resize((grid, grid), Image.Resampling.BILINEAR)
    a = np.asarray(a_im, dtype=np.float32) / 255.0
    b = np.asarray(b_im, dtype=np.float32) / 255.0
    if np.array_equal(a, b) or not valid.any():
        return np.zeros((grid, grid), dtype=bool)
    # Match per-channel mean/std across jointly valid pixels so exposure/white-balance shifts cancel.
    a_norm = np.empty_like(a)
    b_norm = np.empty_like(b)
    for c in range(3):
        av, bv = a[:, :, c][valid], b[:, :, c][valid]
        a_std = max(float(av.std()), 0.04)
        b_std = max(float(bv.std()), 0.04)
        a_norm[:, :, c] = np.clip((a[:, :, c] - float(av.mean())) / a_std, -4.0, 4.0)
        b_norm[:, :, c] = np.clip((b[:, :, c] - float(bv.mean())) / b_std, -4.0, 4.0)
    color_diff = np.mean(np.abs(a_norm - b_norm), axis=-1)
    # Luminance gradient difference captures structural additions/removals robustly.
    la = 0.299 * a_norm[:, :, 0] + 0.587 * a_norm[:, :, 1] + 0.114 * a_norm[:, :, 2]
    lb = 0.299 * b_norm[:, :, 0] + 0.587 * b_norm[:, :, 1] + 0.114 * b_norm[:, :, 2]
    ga_x = np.abs(np.diff(la, axis=1, prepend=la[:, :1]))
    ga_y = np.abs(np.diff(la, axis=0, prepend=la[:1, :]))
    gb_x = np.abs(np.diff(lb, axis=1, prepend=lb[:, :1]))
    gb_y = np.abs(np.diff(lb, axis=0, prepend=lb[:1, :]))
    adjacent_x = valid & np.pad(valid[:, :-1], ((0, 0), (1, 0)))
    adjacent_y = valid & np.pad(valid[:-1, :], ((1, 0), (0, 0)))
    grad_diff = 0.5 * (adjacent_x * np.abs(ga_x - gb_x) + adjacent_y * np.abs(ga_y - gb_y))
    # Excluded clouds and image padding must not generate changes in adjacent usable cells.
    evidence = (0.65 * color_diff + 0.35 * grad_diff) * valid
    score = _box_blur3(evidence) / np.maximum(_box_blur3(valid.astype(np.float32)), 1e-6)
    return valid & (score > 0.75)


def draw_structural_overlay(changed, valid):
    h, w = changed.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[changed & valid] = (250, 204, 21, 220)
    rgba[~valid] = (105, 105, 105, 255)
    return Image.fromarray(rgba)


class ChangePredictor:
    def __init__(self, release=DEFAULT_RELEASE, *, runtime="torch"):
        release = release_directory(release)
        self.manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
        self.size = self.manifest["input_size"]
        self.grid = self.manifest["output_size"]
        if runtime == "onnx":
            export = json.loads((release / "onnx-manifest.json").read_text(encoding="utf-8"))
            weights = release / "model.onnx"
            if export["source_sha256"] != self.manifest["sha256"] or digest(weights) != export["sha256"]:
                raise ValueError("ONNX change model checksum or source mismatch")
            self.model = onnx_session(weights)
            self.artifact_sha256 = export["sha256"]
            self._forward = self._forward_onnx
        elif runtime == "torch":
            import torch

            weights = release / "model.pt"
            if digest(weights) != self.manifest["sha256"]:
                raise ValueError("Change model checksum mismatch")
            self.model = torch.jit.load(str(weights), map_location="cpu").eval()
            self.artifact_sha256 = self.manifest["sha256"]
            self._forward = self._forward_torch
        else:
            raise ValueError("Unknown change model runtime")

    @classmethod
    def registered(cls, folder, sentinel):
        from .registered_inference import RegisteredVegetation

        obj = cls.__new__(cls)
        if folder.name == "rgb-change-v3.1":
            from .translation_inference import TranslationVegetation
            obj.pipeline = TranslationVegetation(folder, sentinel)
        else:
            obj.pipeline = RegisteredVegetation(folder, sentinel)
        obj.manifest = obj.pipeline.manifest
        obj.size, obj.grid = obj.manifest["input_size"], obj.manifest["output_size"]
        obj.artifact_sha256 = obj.manifest["weights_sha256"]
        return obj

    def _forward_torch(self, inputs):
        import torch

        with torch.inference_mode():
            return self.model(torch.from_numpy(inputs)).numpy().copy()

    def _forward_onnx(self, inputs):
        return self.model.run(["bits"], {"images": inputs})[0]

    def predict(self, before, after, valid_mask=None):
        """Compare PIL RGB observations (any dimensions). Optional binary L mask uses 255 for jointly usable data."""
        from PIL import ImageOps

        if before.mode != "RGB":
            before = before.convert("RGB")
        if after.mode != "RGB":
            after = after.convert("RGB")
        if valid_mask is not None:
            if valid_mask.mode != "L":
                raise ValueError("Valid mask must be an 8-bit grayscale image on the source grid")
            values = np.asarray(valid_mask)
            if np.any((values != 0) & (values != 255)):
                raise ValueError("Valid mask values must be 0 or 255")
            if valid_mask.size not in (before.size, after.size):
                raise ValueError("Valid mask must be an 8-bit grayscale image on the source grid")
            if max(valid_mask.size) > 4096:
                valid_mask = ImageOps.contain(valid_mask, (2048, 2048), Image.Resampling.NEAREST)
        if max(before.size) > 4096:
            before = ImageOps.contain(before, (2048, 2048), Image.Resampling.LANCZOS)
        if max(after.size) > 4096:
            after = ImageOps.contain(after, (2048, 2048), Image.Resampling.LANCZOS)
        if before.size != after.size:
            prepared, _ = prepare_comparison(
                {"before": before, "after": after, **({"valid_mask": valid_mask} if valid_mask is not None else {})},
                register=not hasattr(self, "pipeline"),
            )
            before = prepared["before"]
            after = prepared["after"]
            valid_mask = prepared.get("valid_mask", valid_mask)
        inputs, support, box = paired_grid(before, after, self.size)
        if valid_mask is not None:
            if valid_mask.size != before.size:
                valid_mask = valid_mask.resize(before.size, Image.Resampling.NEAREST)
            values = np.asarray(valid_mask)
            x0, y0, x1, y1 = box
            footprint = Image.fromarray((values == 255).astype(np.float32))
            support[y0:y1, x0:x1] &= np.asarray(footprint.resize((x1-x0, y1-y0), Image.Resampling.BOX)) >= 1
        footprint = Image.fromarray(support.astype(np.float32))
        valid = np.asarray(footprint.resize((self.grid, self.grid), Image.Resampling.BOX)) >= 1
        count = int(valid.sum())
        if not count:
            raise ValueError("No jointly valid pixels in these images")
        quality = {}
        reason = None
        if hasattr(self, "pipeline"):
            from .robust_policy import registered_grid

            bits, valid, _, registration, reason = self.pipeline.run(before, after, valid_mask)
            count = int(valid.sum())
            quality = dict(alignment=registration, inconclusive_reason=reason)
            if "mode_used" in registration:
                quality["mode_used"] = registration["mode_used"]
            if not reason:
                inputs = registered_grid(inputs, registration)
        else:
            bits = self._forward(inputs)
        changes = {}
        for i, key in enumerate(KEYS):
            pixels = int((((bits & (1 << i)) != 0) & valid).sum())
            changes[key] = dict(pixels=pixels, percent=100 * pixels / max(1, count))
        structural_mask = structural_change_map(inputs, valid, self.grid) if count else np.zeros_like(valid)
        structural_pixels = int(structural_mask.sum())
        structural_change = {
            "pixels": structural_pixels,
            "percent": 100.0 * structural_pixels / max(1, count),
        }
        net = {}
        descriptions = []
        for name in ("vegetation", "water"):
            pp = changes[name+"_gain"]["percent"] - changes[name+"_loss"]["percent"]
            direction = "stable" if abs(pp) <= .25 else ("gain" if pp > 0 else "loss")
            net[name] = dict(percentage_points=pp, direction="inconclusive" if reason else direction)
            if name == "water":
                descriptions.append("Water change is inconclusive for this pair. Experimental model flags require independent water evidence.")
            elif direction == "stable":
                descriptions.append(f"The model resolved no net {name} change above 0.25 percentage points ({pp:+.2f}).")
            else:
                verb = "increase" if direction == "gain" else "decrease"
                descriptions.append(f"{name.title()} cover is estimated to {verb} by {abs(pp):.2f} percentage points.")
        if reason:
            descriptions = ["Comparison inconclusive: " + reason.replace("_", " ") + ".", "Water change is inconclusive."]
        overlay = draw_overlay(bits, valid)
        struct_overlay = draw_structural_overlay(structural_mask, valid)
        crop = tuple(v * self.grid / self.size for v in box)
        target_size = before.size
        if max(target_size) > 1024:
            scale = 1024 / max(target_size)
            target_size = (max(1, round(target_size[0] * scale)), max(1, round(target_size[1] * scale)))
        overlay = overlay.resize(target_size, Image.Resampling.NEAREST, box=crop)
        struct_overlay = struct_overlay.resize(target_size, Image.Resampling.NEAREST, box=crop)
        bits[~valid] = 255
        return dict(**quality, model_id=self.manifest["model_id"], model_sha256=self.manifest["sha256"],
                    runtime_artifact_sha256=self.artifact_sha256, benchmark=self.manifest["benchmark"],
                    source_dimensions=list(before.size), grid_size=self.grid, valid_pixels=count,
                    quality_mask_applied=valid_mask is not None, changes=changes, net=net,
                    water_assessment="inconclusive",
                    structural_change=structural_change, structural_overlay_png=png_uri(struct_overlay),
                    description=descriptions, mask_png=png_uri(Image.fromarray(bits)), overlay_png=png_uri(overlay))


class ChangeModelCatalog:
    """Serve the measured finalists and cache CPU inference sessions between requests."""

    def __init__(self, root=MODEL_CATALOG):
        self.root = release_directory(root)
        catalog = json.loads((self.root / "catalog.json").read_text(encoding="utf-8"))
        self.options = catalog["models"]
        self.default = catalog["default"]
        self.ids = {option["id"] for option in self.options}
        if len(self.ids) != len(self.options) or self.default not in self.ids:
            raise ValueError("Invalid satellite model catalog")
        for model_id in self.ids:
            if not model_id.isascii() or not model_id.replace("-", "").isalnum():
                raise ValueError("Invalid satellite model ID")
            folder = self.root / model_id
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            if manifest["model_id"] != model_id or not (folder / "model.onnx").is_file():
                raise ValueError(f"Incomplete satellite release: {model_id}")
        self.registered_folders = {}
        if self.root.resolve() == MODEL_CATALOG.resolve():
            for folder in (REGISTERED_RELEASE, REGISTERED_RELEASE.parent / "rgb-change-v3.1"):
                manifest = folder / "manifest.json"
                if not manifest.is_file():
                    continue
                extra = json.loads(manifest.read_bytes())
                model_id = extra["model_id"]
                if model_id in self.ids or not (REGISTERED_RELEASE / "model.onnx").is_file():
                    raise ValueError("Invalid registered vegetation release")
                self.registered_folders[model_id] = folder
                self.ids.add(model_id)
                self.options.append({"id": model_id, "label": extra["label"]})
        self.lock = Lock()
        self.sessions = {}
        self.active = None
        self.select(self.default)

    def select(self, model_id):
        if model_id not in self.ids:
            raise KeyError("Unknown satellite model")
        with self.lock:
            predictor = self.sessions.get(model_id)
            if predictor is None:
                if model_id in self.registered_folders:
                    predictor = ChangePredictor.registered(self.registered_folders[model_id], self.root / "change-sentinel-v2/model.onnx")
                else:
                    predictor = ChangePredictor(self.root / model_id, runtime="onnx")
                self.sessions[model_id] = predictor
            self.active = predictor
            return predictor

    def predict(self, before, after, valid_mask=None, *, model_id=None):
        return self.select(self.default if model_id is None else model_id).predict(before, after, valid_mask)
