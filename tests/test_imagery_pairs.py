"""Synthetic registration/metadata fixtures; no NASA data or network needed."""

import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    import numpy as np
    from PIL import Image
except ImportError:
    np = None

if np is not None:
    spec = importlib.util.spec_from_file_location("pairs", Path(__file__).resolve().parents[1] / "scripts/validate_hassan_pairs.py")
    pairs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pairs)


def record(identity="a", day="2024-06-01"):
    return {"asset_id": identity, "visualization_date": day, "mission": "Terra", "instrument": "MODIS",
            "target_id": "synthetic-test", "content_format": "PNG", "raw_sha256": identity*64,
            "spatial_footprint": {"bbox": [29, 29, 33, 32], "crs": "EPSG:4326", "axis_order": "west,south,east,north"},
            "inspection": {"width": 1200, "height": 900}, "processing_level": None,
            "pixel_grid_degrees": {"x": 1/300, "y": 1/300},
            "source_metadata_json": {"layer_identifier": "synthetic-test-layer"}}


@unittest.skipIf(np is None, "Install requirements/requirements-imagery.txt for registration tests")
class PairMetadataTests(unittest.TestCase):
    def test_same_grid_is_only_visual_compatibility(self):
        result = pairs.compatibility(record(), record("b", "2024-06-15"))
        self.assertTrue(result["requested_grid_compatible"])
        self.assertEqual(result["requested_rectangle_overlap_fraction"], 1)
        self.assertFalse(result["science_accepted"])
        self.assertEqual(result["processing_compatibility"], "unverified")

    def test_incompatible_or_missing_metadata_is_rejected(self):
        mutations = [("instrument", None), ("mission", "Aqua"), ("target_id", "other"),
                     ("visualization_date", "unknown"), ("visualization_date", "2024-06-01"),
                     ("asset_id", "a"), ("raw_sha256", "a"*64), ("pixel_grid_degrees", {}),
                     ("source_metadata_json", {})]
        for key, value in mutations:
            b = record("b", "2024-06-15")
            b[key] = value
            with self.subTest(key=key, value=value):
                self.assertFalse(pairs.compatibility(record(), b)["requested_grid_compatible"])

    def test_shifted_reversed_or_different_projection_grid_is_rejected(self):
        for key, value in [("bbox", [30, 29, 34, 32]), ("bbox", [33, 29, 29, 32]),
                           ("crs", "EPSG:3857"), ("axis_order", "latitude,longitude")]:
            a, b = record(), record("b", "2024-06-15")
            b["spatial_footprint"][key] = value
            with self.subTest(key=key):
                self.assertFalse(pairs.compatibility(a, b)["requested_grid_compatible"])

    def test_different_known_processing_levels_are_rejected(self):
        a, b = record(), record("b", "2024-06-15")
        a["processing_level"], b["processing_level"] = "L1", "L2"
        self.assertFalse(pairs.compatibility(a, b)["requested_grid_compatible"])

    def test_rejected_pair_never_runs_registration(self):
        a, b = record(), record("b", "2024-06-15")
        b["mission"] = "Aqua"
        self.assertEqual(pairs.compare(a, b, {})["status"], "rejected")


@unittest.skipIf(np is None, "Install requirements/requirements-imagery.txt for registration tests")
class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.image = np.random.default_rng(147).normal(120, 30, (192, 192))

    def test_known_nonwrapping_translation_sign_and_photometric_change(self):
        moved = np.zeros_like(self.image)
        # Second image moves down 5 and left 7: correcting it requires [-5,+7].
        moved[5:, :-7] = self.image[:-5, 7:]*1.2 + 10
        result = pairs.translation_diagnostic(self.image, moved)
        self.assertEqual(result["shift_yx_pixels"], [-5, 7])
        self.assertTrue(result["supported"])
        self.assertGreater(result["edge_ncc_after"], result["edge_ncc_before"])

    def test_unchanged_structure_with_gain_and_offset(self):
        result = pairs.translation_diagnostic(self.image, self.image*0.7 + 15)
        self.assertEqual(result["shift_yx_pixels"], [0, 0])
        self.assertTrue(result["supported"])
        self.assertAlmostEqual(result["edge_ncc_after"], 1)

    def test_flat_images_are_not_reported_as_aligned(self):
        result = pairs.translation_diagnostic(np.ones((64,64)), np.ones((64,64)))
        self.assertFalse(result["supported"])
        self.assertIsNone(result["shift_yx_pixels"])

    def test_unrelated_texture_is_not_supported(self):
        other = np.random.default_rng(22).normal(120,30,self.image.shape)
        self.assertFalse(pairs.translation_diagnostic(self.image, other)["supported"])

    def test_large_translation_is_flagged_for_manual_review(self):
        other = np.roll(self.image, (35,0), axis=(0,1))
        result = pairs.translation_diagnostic(self.image, other)
        self.assertEqual(result["shift_yx_pixels"], [-35,0])
        self.assertFalse(result["supported"])

    def test_invalid_shapes_and_nonfinite_values_fail(self):
        for b in [np.zeros((32,33)), np.full(self.image.shape, np.nan)]:
            with self.assertRaises(ValueError):
                pairs.translation_diagnostic(self.image, b)

    def test_black_boundary_excludes_patch_and_flags_global_estimate(self):
        a, b = record(), record("b", "2024-06-15")
        gray = self.image[:64,:64]
        valid = np.ones(gray.shape, dtype=bool)
        valid[0,0] = False
        assets = {"a": {"gray": gray, "valid": valid}, "b": {"gray": gray, "valid": valid}}
        with patch.object(pairs, "PATCHES", [(0,0,64,64)]):
            result = pairs.compare(a, b, assets)
        self.assertFalse(result["global_diagnostic"]["supported"])
        self.assertEqual(result["supported_patch_count"], 0)
        self.assertIn("black/nonopaque", result["patches"][0]["reason"])
        self.assertIsNone(result["transform_applied"])


@unittest.skipIf(np is None, "Install requirements/requirements-imagery.txt for decoder tests")
class OriginalIntegrityTests(unittest.TestCase):
    def test_integrity_and_black_pixels_with_opaque_alpha(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            path = raw / "fixture.png"
            image = Image.new("RGBA", (32,32), (100,100,100,255))
            image.putpixel((0,0), (0,0,0,255))
            image.save(path)
            data = path.read_bytes()
            a = record()
            a.update(local_filename=path.name, raw_sha256=hashlib.sha256(data).hexdigest(), byte_size=len(data),
                     inspection={"width":32, "height":32})
            loaded = pairs.load_asset(a, raw)
            self.assertEqual(loaded["quality"]["not_fully_opaque_fraction"], 0)
            self.assertEqual(loaded["quality"]["opaque_black_fraction"], 1/1024)
            self.assertFalse(loaded["valid"][0,0])
            self.assertEqual(path.read_bytes(), data)
            path.write_bytes(data+b"tampered")
            with self.assertRaisesRegex(ValueError, "integrity"):
                pairs.load_asset(a, raw)

    def test_paths_outside_raw_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            a = record()
            a["local_filename"] = "../outside.png"
            with self.assertRaisesRegex(ValueError, "leaves"):
                pairs.load_asset(a, Path(directory))


if __name__ == "__main__":
    unittest.main()
