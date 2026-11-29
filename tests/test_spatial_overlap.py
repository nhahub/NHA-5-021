"""SYNTHETIC TEST FIXTURES for translated overlap verification."""
import importlib.util
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
CV_AVAILABLE = importlib.util.find_spec("cv2") is not None
if CV_AVAILABLE:
    from audit_landsat_spatial_split import shifted_overlap
    from audit_dynamic_earthnet import match_features


@unittest.skipUnless(CV_AVAILABLE, "Optional OpenCV audit dependency is not installed")
class OverlapContracts(unittest.TestCase):
    def test_shifted_shared_strip_is_detected(self):
        scene = np.random.default_rng(0).integers(1,254,(100,80,3),dtype=np.uint8)
        a, b = scene[:64,:64], scene[36:100,:64]
        result = shifted_overlap(a,b,0,-36)
        self.assertEqual(result["valid_overlap_pixels"],28*64)
        self.assertEqual(result["near_exact_fraction"],1)
        self.assertEqual(result["a_overlap_bounds_xyxy"],[0,36,64,64])

    def test_padding_and_nonoverlap_do_not_match(self):
        a = np.full((64,64,3),255,np.uint8)
        self.assertEqual(shifted_overlap(a,a,0,0)["valid_overlap_pixels"],0)
        a[:] = 30
        self.assertEqual(shifted_overlap(a,a,0,64)["valid_overlap_pixels"],0)
        self.assertEqual(shifted_overlap(a,a+20,0,0)["near_exact_fraction"],0)

    def test_registration_displacement_uses_original_pixel_scale(self):
        rng = np.random.default_rng(19)
        points = rng.uniform(20, 490, (60, 2)).astype(np.float32)
        descriptors = rng.uniform(0, 255, (60, 128)).astype(np.float32)
        result = match_features(({}, None, points, descriptors),
                                ({}, None, points + [6, 3], descriptors.copy()))
        self.assertEqual(result["status"], "supported")
        self.assertEqual(result["inliers"], 60)
        self.assertAlmostEqual(result["affine_a_to_b"][0][2], 12, places=3)
        self.assertAlmostEqual(result["affine_a_to_b"][1][2], 6, places=3)
        self.assertGreater(result["median_grid_displacement_pixels"], 6)

    def test_textureless_registration_remains_unverified(self):
        result = match_features(({}, None, np.empty((0, 2)), None),
                                ({}, None, np.empty((0, 2)), None))
        self.assertEqual(result["status"], "insufficient_texture")

    def test_many_points_matching_one_feature_cannot_verify_registration(self):
        rng = np.random.default_rng(11)
        pa = rng.uniform(20, 490, (60, 2)).astype(np.float32)
        pb = np.array([[80, 70], [300, 300]], np.float32)
        da = rng.uniform(0, 0.01, (60, 128)).astype(np.float32)
        db = np.stack((np.zeros(128), np.ones(128))).astype(np.float32)
        result = match_features(({}, None, pa, da), ({}, None, pb, db))
        self.assertNotEqual(result["status"], "supported")


if __name__ == "__main__": unittest.main()
