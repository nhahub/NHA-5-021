"""Unit tests for NVIP Calibrated Surface Reflectance & Bitmask Decoding (F4)."""

from pathlib import Path
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nvip_imagery.calibration import (
    compute_calibrated_ndvi,
    compute_calibrated_ndwi,
    decode_hls_fmask,
    decode_landsat_qa_pixel,
    scale_hls_v2_sr,
    scale_landsat_c2_sr,
)


class CalibrationTests(unittest.TestCase):
    def test_landsat_c2_sr_scaling_formula(self):
        # 0 is fill -> NaN
        # 7273 -> ~0.0 reflectance (0.0000075)
        # 43636 -> ~1.0 reflectance (0.99999)
        raw_dn = np.array([0, 7273, 25455, 43636], dtype=np.uint16)
        sr = scale_landsat_c2_sr(raw_dn)
        self.assertTrue(np.isnan(sr[0]))
        self.assertAlmostEqual(sr[1], 0.0, places=4)
        self.assertAlmostEqual(sr[2], 0.5, places=3)
        self.assertAlmostEqual(sr[3], 1.0, places=4)

    def test_hls_v2_sr_scaling_formula(self):
        # -9999 is fill -> NaN
        # 0 -> 0.0
        # 5000 -> 0.5000
        # 10000 -> 1.0000
        raw_dn = np.array([-9999, 0, 5000, 10000], dtype=np.int16)
        sr = scale_hls_v2_sr(raw_dn)
        self.assertTrue(np.isnan(sr[0]))
        self.assertEqual(sr[1], 0.0)
        self.assertEqual(sr[2], 0.5)
        self.assertEqual(sr[3], 1.0)

    def test_decode_hls_fmask_bits(self):
        # Test clear pixel: 0x00
        fmask_clear = np.array([0], dtype=np.uint8)
        decoded_clear = decode_hls_fmask(fmask_clear)
        self.assertTrue(decoded_clear["clear_mask"][0])
        self.assertFalse(decoded_clear["cloud"][0])

        # Test cloud bit (bit 1 = 2)
        fmask_cloud = np.array([2], dtype=np.uint8)
        decoded_cloud = decode_hls_fmask(fmask_cloud)
        self.assertTrue(decoded_cloud["cloud"][0])
        self.assertFalse(decoded_cloud["clear_mask"][0])

        # Test shadow bit (bit 3 = 8)
        fmask_shadow = np.array([8], dtype=np.uint8)
        decoded_shadow = decode_hls_fmask(fmask_shadow)
        self.assertTrue(decoded_shadow["cloud_shadow"][0])
        self.assertFalse(decoded_shadow["clear_mask"][0])

        # Test high aerosol (bits 6-7 = 11 -> 0xC0)
        fmask_aerosol = np.array([0xC0], dtype=np.uint8)
        decoded_aerosol = decode_hls_fmask(fmask_aerosol)
        self.assertTrue(decoded_aerosol["aerosol_high"][0])
        self.assertFalse(decoded_aerosol["clear_mask"][0])

    def test_decode_landsat_qa_pixel_bits(self):
        # Clear pixel: bit 6 (64)
        qa_clear = np.array([64], dtype=np.uint16)
        decoded = decode_landsat_qa_pixel(qa_clear)
        self.assertTrue(decoded["clear_mask"][0])
        self.assertTrue(decoded["clear_flag"][0])

        # Cloud bit (bit 3 = 8)
        qa_cloud = np.array([8], dtype=np.uint16)
        decoded_cloud = decode_landsat_qa_pixel(qa_cloud)
        self.assertTrue(decoded_cloud["cloud"][0])
        self.assertFalse(decoded_cloud["clear_mask"][0])

        # Fill bit (bit 0 = 1)
        qa_fill = np.array([1], dtype=np.uint16)
        decoded_fill = decode_landsat_qa_pixel(qa_fill)
        self.assertTrue(decoded_fill["fill"][0])
        self.assertFalse(decoded_fill["clear_mask"][0])

    def test_calibrated_spectral_indices(self):
        nir = np.array([0.5, 0.6, 0.1])
        red = np.array([0.1, 0.2, 0.1])
        green = np.array([0.2, 0.3, 0.4])

        # NDVI: (0.5 - 0.1) / (0.5 + 0.1) = 0.4 / 0.6 = ~0.6667
        ndvi = compute_calibrated_ndvi(nir, red)
        self.assertAlmostEqual(ndvi[0], 0.6667, places=3)

        # NDWI: (0.4 - 0.1) / (0.4 + 0.1) = 0.3 / 0.5 = 0.6
        ndwi = compute_calibrated_ndwi(green, nir)
        self.assertAlmostEqual(ndwi[2], 0.6, places=3)


if __name__ == "__main__":
    unittest.main()
