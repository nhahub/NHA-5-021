"""CPU inference and website responses for the paired satellite change models."""
import base64
from io import BytesIO
import json
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image, ImageColor

from .yolo_pairs import COLORS, NAMES, digest, paired_grid

DEFAULT_RELEASE = Path(__file__).resolve().parents[2] / "models/paired-land-cover-v1"
MODEL_CATALOG = DEFAULT_RELEASE.parent / "rgb-change-v2"
KEYS = tuple(name.lower().replace(" ", "_") for name in NAMES)


def onnx_session(weights):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    return ort.InferenceSession(str(weights), sess_options=options, providers=["CPUExecutionProvider"])


def png_uri(image):
    target = BytesIO()
    image.save(target, format="PNG")
    return "data:image/png;base64," + base64.b64encode(target.getvalue()).decode("ascii")


def draw_overlay(bits, valid):
    rows, cols = np.indices(bits.shape)
    rgba = np.zeros((*bits.shape, 4), dtype=np.uint8)
    masks = np.stack([((bits & (1 << i)) != 0) & valid for i in range(4)])
    stripe = ((rows + cols) // 2) % np.maximum(masks.sum(0), 1)
    for i, color in enumerate(COLORS):
        rgba[masks[i] & (masks[:i].sum(0) == stripe)] = (*ImageColor.getrgb(color), 255)
    rgba[~valid] = (105, 105, 105, 255)
    return Image.fromarray(rgba)


class ChangePredictor:
    def __init__(self, release=DEFAULT_RELEASE, *, runtime="torch"):
        release = Path(release)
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

    def _forward_torch(self, inputs):
        import torch

        with torch.inference_mode():
            return self.model(torch.from_numpy(inputs)).numpy().copy()

    def _forward_onnx(self, inputs):
        return self.model.run(["bits"], {"images": inputs})[0]

    def predict(self, before, after, valid_mask=None):
        """Compare aligned PIL RGB observations. Optional binary L mask uses 255 for jointly usable data."""
        if max(*before.size, *after.size) > 4096:
            raise ValueError("Each source side must be at most 4096 pixels")
        inputs, support, box = paired_grid(before, after, self.size)
        if valid_mask is not None:
            if valid_mask.mode != "L" or valid_mask.size != before.size:
                raise ValueError("Valid mask must be an 8-bit grayscale image on the source grid")
            values = np.asarray(valid_mask)
            if np.any((values != 0) & (values != 255)):
                raise ValueError("Valid mask values must be 0 or 255")
            x0, y0, x1, y1 = box
            footprint = Image.fromarray((values == 255).astype(np.float32))
            support[y0:y1, x0:x1] &= np.asarray(footprint.resize((x1-x0, y1-y0), Image.Resampling.BOX)) >= 1
        footprint = Image.fromarray(support.astype(np.float32))
        valid = np.asarray(footprint.resize((self.grid, self.grid), Image.Resampling.BOX)) >= 1
        count = int(valid.sum())
        if not count:
            raise ValueError("No jointly valid pixels in these images")
        bits = self._forward(inputs)
        changes = {}
        for i, key in enumerate(KEYS):
            pixels = int((((bits & (1 << i)) != 0) & valid).sum())
            changes[key] = dict(pixels=pixels, percent=100 * pixels / count)
        net = {}
        descriptions = []
        for name in ("vegetation", "water"):
            pp = changes[name+"_gain"]["percent"] - changes[name+"_loss"]["percent"]
            direction = "stable" if abs(pp) <= .25 else ("gain" if pp > 0 else "loss")
            net[name] = dict(percentage_points=pp, direction=direction)
            if direction == "stable":
                descriptions.append(f"The model resolved no net {name} change above 0.25 percentage points ({pp:+.2f}).")
            else:
                verb = "increase" if direction == "gain" else "decrease"
                descriptions.append(f"{name.title()} cover is estimated to {verb} by {abs(pp):.2f} percentage points.")
        overlay = draw_overlay(bits, valid)
        crop = tuple(v * self.grid / self.size for v in box)
        overlay = overlay.resize(before.size, Image.Resampling.NEAREST, box=crop)
        bits[~valid] = 255
        return dict(model_id=self.manifest["model_id"], model_sha256=self.manifest["sha256"],
                    runtime_artifact_sha256=self.artifact_sha256, benchmark=self.manifest["benchmark"],
                    source_dimensions=list(before.size), grid_size=self.grid, valid_pixels=count,
                    quality_mask_applied=valid_mask is not None, changes=changes, net=net,
                    description=descriptions, mask_png=png_uri(Image.fromarray(bits)), overlay_png=png_uri(overlay))


class ChangeModelCatalog:
    """Serve the measured finalists and retain one CPU inference session between requests."""

    def __init__(self, root=MODEL_CATALOG):
        self.root = Path(root)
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
        self.lock = Lock()
        self.active = None
        self.select(self.default)

    def select(self, model_id):
        if model_id not in self.ids:
            raise KeyError("Unknown satellite model")
        with self.lock:
            if self.active is None or self.active.manifest["model_id"] != model_id:
                self.active = ChangePredictor(self.root / model_id, runtime="onnx")
            return self.active

    def predict(self, before, after, valid_mask=None, *, model_id=None):
        return self.select(self.default if model_id is None else model_id).predict(before, after, valid_mask)
