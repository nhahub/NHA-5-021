"""Evaluate the archived vegetation classifier with the translation and lighting policy."""
import cv2
import numpy as np

from .lighting import spatial_reason
from .registered_inference import RegisteredVegetation
from .registration import _gray, _phase, align, warp
from .relative_cover import ambiguity_reason
from .robust_policy import registered_grid
from .translation_inference import TranslationVegetation, smooth_exposure
from .yolo_pairs import paired_grid


class VegetationChange:
    def __init__(self, session, settings):
        self.session = session
        self.settings = settings

    def run(self, before, after, valid_mask=None, *, abstain=True, model_grid=None):
        grid, observed, box = RegisteredVegetation.observations(before, after, valid_mask)
        a, b = grid.transpose(0, 2, 3, 1)
        _, support, info = align(a, b, observed)
        reason = ambiguity_reason(grid, observed) or spatial_reason(a, b, observed) or info["reason"]
        shift = info["shift_px"]
        translated = None
        if info["residual_px"] is not None and reason not in (
            "global_color_transform", "insufficient_alignment_evidence", "unreliable_alignment"
        ):
            translated = TranslationVegetation.translated_pair(a, b, observed, shift)
        if translated is not None:
            dx, dy, common, moved = translated
            _, peak = _phase(_gray(a, observed), _gray(b, observed))
            if info["residual_px"] <= self.settings["max_residual_px"] and peak >= self.settings["min_phase_response"]:
                info["shift_px"] = [float(dx), float(dy)]
                reason = None
            else:
                reason = "translation_below_confidence"
                translated = None
        elif not reason and smooth_exposure(a, b, observed):
            reason = "smooth_exposure"
        if not abstain:
            reason = None
        if reason:
            bits = np.zeros_like(observed, dtype=np.uint8)
            support = np.zeros_like(observed)
        elif translated is not None:
            pair = [np.where(common[:, :, None], x, 0) for x in (moved, b)]
            tensor = np.stack([cv2.resize(x, (512, 512)) for x in pair]).transpose(0, 3, 1, 2).copy()
            bits = self.session.run(["bits"], {"images": tensor})[0] & 3
            bits = cv2.warpAffine(bits, np.float32([[1, 0, -dx], [0, 1, -dy]]), (256, 256), flags=cv2.INTER_NEAREST)
            support = observed & (warp(common.astype(np.float32), dx, dy) > .999)
        else:
            tensor = model_grid if model_grid is not None else paired_grid(before, after, 512)[0]
            if info["reason"] is None:
                tensor = registered_grid(tensor, info)
            else:
                support = observed.copy()
            bits = self.session.run(["bits"], {"images": tensor})[0] & 3
        bits[~support] = 0
        mode = "abstained" if reason else (
            "registered_predicted" if info["shift_px"] and np.hypot(*info["shift_px"]) >= .2 and not info["reason"] else "predicted_unregistered"
        )
        alignment = {k: info[k] for k in ("method", "shift_px", "residual_px")}
        alignment.update(grid_size=256, convention="later displacement from earlier (x right, y down)", mode_used=mode)
        return bits, support, box, alignment, reason

