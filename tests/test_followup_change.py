"""Regression tests for the frozen vegetation ablation and its reporting conventions."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import cv2
except ImportError:
    cv2 = None


@unittest.skipUnless(cv2, "OpenCV is required for registration")
class FollowupTests(unittest.TestCase):
    def test_confidence_requires_both_checks_and_returns_registered_result(self):
        from followup_ablation import apply, V3
        blank = np.zeros((8, 8), np.uint8)
        supported = np.ones_like(blank, bool)
        baseline = {V3: (blank, ~supported, "shift")}
        answer = (blank, supported, None)
        for residual, peak, accept in [(0.65, 0.8, True), (0.651, 1, False), (0.02, 0, False)]:
            result = apply(baseline, answer, {"residual": residual, "response": peak}, (0.65, 0.8))
            self.assertEqual(result[1].any(), accept)
            self.assertEqual(result[2] is None, accept)
        self.assertIs(apply(baseline, None, {}, (0.65, 0.8)), baseline[V3])

    def test_smooth_lighting_and_new_object(self):
        from followup_ablation import smooth_exposure
        rng = np.random.default_rng(11)
        a = rng.integers(40, 240, (256, 256, 3), dtype=np.uint8)
        valid = np.ones(a.shape[:2], bool)
        gain = np.linspace(0.72, 1, 256)[None, :, None]
        b = np.uint8(a * gain)
        self.assertTrue(smooth_exposure(a, b, valid))
        self.assertFalse(smooth_exposure(a, a, valid))
        b[90:110, 90:110] = [240, 20, 10]
        self.assertFalse(smooth_exposure(a, b, valid))

    def test_localization_charges_misses_and_spill(self):
        from followup_localization import measure
        valid = np.ones((4, 4), bool)
        edit = np.eye(4, dtype=bool)
        flags = edit.astype(np.uint8)
        flags[0, 1] = 2
        flags[3, 3] = 0
        counts = measure(flags, valid, None, edit, valid)
        self.assertEqual((counts["intersection"], counts["union"], counts["outside_flags"]), (3, 5, 1))
        counts = measure(flags, ~valid, "uncertain", edit, valid)
        self.assertEqual((counts["intersection"], counts["edit"], counts["withheld"]), (0, 4, 1))

    def test_paired_location_resamples_use_same_groups(self):
        from followup_ablation import B, V2, V3, location_bootstrap
        groups = {site: {k: counts for k in (B, V2, V3)} for site, counts in
                  [("a", [0, 2, 2, 0, 0, 5, 5]), ("b", [4, 4, 4, 4, 4, 5, 5])]}
        for result in location_bootstrap(groups).values():
            self.assertEqual(result["defined"], 2000)
            self.assertEqual(result["interval"], [0.0, 0.0])
