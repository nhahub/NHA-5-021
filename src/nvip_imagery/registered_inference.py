"""Run the frozen dual-model policy and return registration evidence on the earlier grid."""

from pathlib import Path
import json
import numpy as np
from .change_prediction import onnx_session
from .lighting import spatial_reason
from .registration import align
from .relative_cover import ambiguity_reason
from .robust_policy import registered_grid, vegetation_flags
from .yolo_pairs import digest, paired_grid


class RegisteredVegetation:
    def __init__(self, folder, sentinel):
        self.manifest = json.loads((Path(folder) / "manifest.json").read_bytes())
        checkpoint = Path(folder) / "model.onnx"
        if (
            digest(checkpoint) != self.manifest["weights_sha256"]
            or digest(sentinel) != self.manifest["baseline_sha256"]
        ):
            raise ValueError("Registered model checksum mismatch")
        self.session = onnx_session(checkpoint)
        self.sentinel = onnx_session(sentinel)

    @staticmethod
    def observations(before, after, valid_mask):
        from PIL import Image

        grid, obs, box = paired_grid(before, after, 256)
        if valid_mask is not None:
            if valid_mask.size != before.size:
                raise ValueError("Quality mask must match comparison grid")
            x, y, r, b = box
            mask = np.asarray(valid_mask)
            if valid_mask.mode != "L" or not np.isin(mask, (0, 255)).all():
                raise ValueError("Expected binary quality mask")
            obs[y:b, x:r] &= (
                np.asarray(
                    Image.fromarray((mask == 255).astype(np.float32)).resize(
                        (r - x, b - y), Image.Resampling.BOX
                    )
                )
                >= 1
            )
        return grid, obs, box

    def run(self, before, after, valid_mask=None):
        grid, obs, box = self.observations(before, after, valid_mask)
        a, b = grid.transpose(0, 2, 3, 1)
        aligned, support, info = align(a, b, obs)
        reason = (
            ambiguity_reason(grid, obs) or spatial_reason(a, b, obs) or info["reason"]
        )
        alignment = dict(
            method=info["method"],
            shift_px=info["shift_px"],
            residual_px=info["residual_px"],
            grid_size=256,
            convention="later displacement from earlier (x right, y down)",
        )
        flags = np.zeros(obs.shape, np.uint8)
        if reason:
            support.fill(False)
        elif support.any():
            feeds = {
                k: np.ascontiguousarray(v.transpose(2, 0, 1)[None])
                for k, v in (("before", a), ("after", aligned))
            }
            scores = self.session.run(["scores"], feeds)[0][0]
            original = paired_grid(before, after, 512)[0]
            prior = self.sentinel.run(
                ["bits"], {"images": registered_grid(original, info)}
            )[0]
            flags = vegetation_flags(
                scores[0],
                scores[2],
                self.manifest["threshold"],
                prior,
                self.manifest["confirm"],
            )
            flags |= prior & 12  # Existing experimental water flags; water stays inconclusive.
            flags[~support] = 0
        return flags, support, box, alignment, reason
