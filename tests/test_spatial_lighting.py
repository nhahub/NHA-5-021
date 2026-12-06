import importlib.util
import unittest
import numpy as np


@unittest.skipUnless(importlib.util.find_spec("cv2"), "requires imagery registration")
class LightingTests(unittest.TestCase):
    def test_half_tint_local_shift_and_changed_patch(self):
        from src.nvip_imagery.lighting import spatial_reason, normalize

        a = np.random.default_rng(34).integers(0, 255, (256, 256, 3), dtype=np.uint8)
        valid = np.ones(a.shape[:2], bool)
        b = a.copy()
        b[:128] = np.roll(b[:128], 2, axis=1)
        b[:, :128] = np.clip(b[:, :128] * [1.08, 0.92, 1], 0, 255).astype(np.uint8)
        self.assertEqual(spatial_reason(a, b, valid), "local_warp_and_lighting")
        b[30:50, 40:60] = 180
        self.assertIsNone(spatial_reason(a, b, valid))
        valid[:128] = False
        altered = b.copy()
        altered[:128] = 0
        np.testing.assert_array_equal(
            normalize(a, b, valid)[valid], normalize(a, altered, valid)[valid]
        )
