"""Translation-only extension for the frozen registered vegetation network."""
import json
import cv2
import numpy as np

from .registered_inference import RegisteredVegetation
from .registration import _gray, _phase, warp
from .robust_policy import vegetation_flags


def smooth_exposure(before, after, valid):
    """Check whether a slowly varying scalar exposure field explains all observed colors."""
    if valid.sum() < 256 or np.array_equal(before[valid], after[valid]):
        return False
    a = before.astype(np.float32)
    b = after.astype(np.float32)
    strength = np.sum(a * a, axis=2)
    cross = np.sum(a * b, axis=2)
    den = cv2.GaussianBlur(strength * valid, (0, 0), 3)
    gain = cv2.GaussianBlur(cross * valid, (0, 0), 3) / np.maximum(den, 1)
    if np.ptp(gain[valid]) < 0.04:
        return False
    err = np.abs(a * gain[:, :, None] - b).max(axis=2)
    return bool(np.quantile(err[valid], 0.999) < 2 and err[valid].max() < 4)


class TranslationVegetation(RegisteredVegetation):
    def __init__(self, folder, sentinel):
        super().__init__(folder.parent / "rgb-change-v3", sentinel)
        with (folder / "manifest.json").open() as stream:
            manifest = json.load(stream)
        for key in ("weights_sha256", "baseline_sha256", "threshold", "confirm"):
            if manifest[key] != self.manifest[key]:
                raise ValueError("Translation policy and reference release disagree")
        self.manifest = manifest

    @staticmethod
    def translated_pair(earlier, later, valid, shift):
        center = np.round(np.asarray(shift) * 2) / 2
        for offset in [(0, 0), (-0.5, 0), (0.5, 0), (0, -0.5), (0, 0.5)]:
            dx, dy = center + offset
            if not 0.5 <= np.hypot(dx, dy) <= 3.01:
                continue
            moved = warp(earlier, -dx, -dy)
            support = valid & (warp(valid.astype(np.float32), -dx, -dy) > 0.999)
            if support.sum() < 0.94 * valid.sum() or not np.array_equal(moved[support], later[support]):
                continue
            return dx, dy, support, moved
        return None

    def predict_common_grid(self, moved, later, support, valid, dx, dy):
        pair = [np.where(support[:, :, None], x, 0) for x in (moved, later)]
        tensor = np.stack(pair).transpose(0, 3, 1, 2).copy()
        scores = self.session.run(["scores"], {"before": tensor[:1], "after": tensor[1:]})[0][0]
        big = np.stack([cv2.resize(x, (512, 512), interpolation=cv2.INTER_LINEAR) for x in pair])
        prior = self.sentinel.run(["bits"], {"images": big.transpose(0, 3, 1, 2).copy()})[0]
        bits = vegetation_flags(scores[0], scores[2], self.manifest["threshold"], prior, self.manifest["confirm"])
        # Return categorical flags to the earlier reference grid.
        transform = np.float32([[1, 0, -dx], [0, 1, -dy]])
        bits = cv2.warpAffine(bits | (prior & 12), transform, (256, 256), flags=cv2.INTER_NEAREST)
        support = valid & (warp(support.astype(np.float32), dx, dy) > 0.999)
        bits[~support] = 0
        return bits, support

    def run(self, before, after, valid_mask=None):
        flags, support, box, info, reason = super().run(before, after, valid_mask)
        grid, valid, _ = self.observations(before, after, valid_mask)
        a, b = grid.transpose(0, 2, 3, 1)
        shift, residual = info["shift_px"], info["residual_px"]
        translated = None
        if residual is not None and reason not in ("global_color_transform", "insufficient_alignment_evidence", "unreliable_alignment"):
            translated = self.translated_pair(a, b, valid, shift)
        if translated is not None:
            dx, dy, shared, moved = translated
            _, peak = _phase(_gray(a, valid), _gray(b, valid))
            if residual <= self.manifest["max_residual_px"] and peak >= self.manifest["min_phase_response"]:
                flags, support = self.predict_common_grid(moved, b, shared, valid, dx, dy)
                info["shift_px"] = [float(dx), float(dy)]
                reason = None
            else:
                reason = "translation_below_confidence"
        elif not reason and smooth_exposure(a, b, valid):
            reason = "smooth_exposure"
        if reason:
            flags.fill(0)
            support.fill(False)
            mode = "abstained"
        elif info["shift_px"] and np.hypot(*info["shift_px"]) >= 0.2:
            mode = "registered_predicted"
        else:
            mode = "predicted_unregistered"
        info["mode_used"] = mode
        return flags, support, box, info, reason
