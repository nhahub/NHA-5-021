"""Unit tests for NVIP Imagery UI Builder and F5 Annotation Schema/Validation."""

import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nvip_imagery.annotation import (
    create_sample_annotations,
    deserialize_annotations,
    serialize_annotations,
    validate_annotation,
)
from nvip_imagery.builder import build_pair_options, build_review_html, load_ui_assets


class AnnotationSchemaTests(unittest.TestCase):
    def setUp(self):
        self.valid_rect = {
            "annotation_id": "ann-test-rect-001",
            "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "pair_id": "2024-06-01_2024-06-15",
            "geometry_type": "rectangle",
            "coordinates": [100, 150, 200, 180],
            "label": "Test Delta Feature",
            "category": "agriculture",
            "note": "Unit test observation note.",
            "author_id": "test-analyst",
            "created_at_utc": "2026-10-21T21:00:00Z",
            "updated_at_utc": "2026-10-21T21:00:00Z",
            "version": 1,
            "evidence_links": ["https://example.com/test"],
            "visibility": "local",
        }

        self.valid_poly = {
            "annotation_id": "ann-test-poly-002",
            "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "pair_id": "2024-06-01_2024-06-15",
            "geometry_type": "polygon",
            "coordinates": [[100, 100], [200, 120], [180, 220], [90, 180]],
            "label": "Test Polygon Lagoon",
            "category": "water_body",
            "note": "Polygon test note.",
            "author_id": "test-analyst",
            "created_at_utc": "2026-10-21T21:00:00Z",
            "updated_at_utc": "2026-10-21T21:00:00Z",
            "version": 1,
            "evidence_links": [],
            "visibility": "local",
        }

    def test_valid_rectangle_passes(self):
        ok, errors = validate_annotation(self.valid_rect)
        self.assertTrue(ok, f"Expected valid, got errors: {errors}")
        self.assertEqual(len(errors), 0)

    def test_valid_polygon_passes(self):
        ok, errors = validate_annotation(self.valid_poly)
        self.assertTrue(ok, f"Expected valid, got errors: {errors}")
        self.assertEqual(len(errors), 0)

    def test_sample_annotations_all_pass_validation(self):
        samples = create_sample_annotations()
        self.assertGreaterEqual(len(samples), 3)
        for s in samples:
            ok, errors = validate_annotation(s)
            self.assertTrue(ok, f"Sample '{s.get('annotation_id')}' failed: {errors}")

    def test_out_of_bounds_rectangle_fails(self):
        bad = dict(self.valid_rect)
        bad["coordinates"] = [1100, 800, 200, 200]  # exceeds 1200x900
        ok, errors = validate_annotation(bad, image_width=1200, image_height=900)
        self.assertFalse(ok)
        self.assertTrue(any("exceeds image boundaries" in e for e in errors))

    def test_negative_or_zero_dimensions_fail(self):
        for w, h in [(-50, 100), (100, 0), (0, 0), (100, -10)]:
            bad = dict(self.valid_rect)
            bad["coordinates"] = [50, 50, w, h]
            ok, errors = validate_annotation(bad)
            self.assertFalse(ok)
            self.assertTrue(any("must be positive" in e for e in errors))

    def test_polygon_fewer_than_3_points_fails(self):
        bad = dict(self.valid_poly)
        bad["coordinates"] = [[10, 10], [20, 20]]
        ok, errors = validate_annotation(bad)
        self.assertFalse(ok)
        self.assertTrue(any("at least 3 vertices" in e for e in errors))

    def test_polygon_out_of_bounds_vertex_fails(self):
        bad = dict(self.valid_poly)
        bad["coordinates"] = [[10, 10], [1300, 20], [20, 20]]  # 1300 > 1200
        ok, errors = validate_annotation(bad, image_width=1200, image_height=900)
        self.assertFalse(ok)
        self.assertTrue(any("outside image boundaries" in e for e in errors))

    def test_missing_required_fields_fails(self):
        required_keys = ["annotation_id", "image_id", "label", "author_id", "version"]
        for key in required_keys:
            bad = dict(self.valid_rect)
            del bad[key]
            ok, errors = validate_annotation(bad)
            self.assertFalse(ok, f"Expected missing {key} to fail")

    def test_non_local_visibility_fails(self):
        bad = dict(self.valid_rect)
        bad["visibility"] = "public_cloud_share"
        ok, errors = validate_annotation(bad)
        self.assertFalse(ok)
        self.assertTrue(any("visibility='local'" in e for e in errors))

    def test_invalid_timestamp_fails(self):
        bad = dict(self.valid_rect)
        bad["created_at_utc"] = "yesterday-afternoon"
        ok, errors = validate_annotation(bad)
        self.assertFalse(ok)
        self.assertTrue(any("ISO 8601" in e for e in errors))

    def test_version_boolean_fails(self):
        bad = dict(self.valid_rect)
        bad["version"] = True  # bool is a subclass of int in Python
        ok, errors = validate_annotation(bad)
        self.assertFalse(ok)
        self.assertTrue(any("boolean not allowed" in e for e in errors))

    def test_nan_or_inf_coordinates_fail(self):
        for bad_val in [float("nan"), float("inf"), float("-inf")]:
            bad = dict(self.valid_rect)
            bad["coordinates"] = [bad_val, 10, 50, 50]
            ok, errors = validate_annotation(bad)
            self.assertFalse(ok)
            self.assertTrue(any("finite number" in e for e in errors))

    def test_timezone_free_timestamp_fails(self):
        bad = dict(self.valid_rect)
        bad["created_at_utc"] = "2026-10-21T12:00:00"  # Missing timezone offset
        ok, errors = validate_annotation(bad)
        self.assertFalse(ok)
        self.assertTrue(any("timezone offset" in e for e in errors))

    def test_reversed_timestamps_fail(self):
        bad = dict(self.valid_rect)
        bad["created_at_utc"] = "2026-10-21T22:00:00Z"
        bad["updated_at_utc"] = "2026-10-21T20:00:00Z"  # before created
        ok, errors = validate_annotation(bad)
        self.assertFalse(ok)
        self.assertTrue(any("ordering error" in e for e in errors))

    def test_unsafe_evidence_links_fail(self):
        for unsafe in ["javascript:alert(1)", "data:text/html;base64,...", "vbscript:msgbox"]:
            bad = dict(self.valid_rect)
            bad["evidence_links"] = [unsafe]
            ok, errors = validate_annotation(bad)
            self.assertFalse(ok)
            self.assertTrue(any("Unsafe evidence link" in e for e in errors))

    def test_deserialization_handles_null_and_malformed_inputs(self):
        test_cases = [
            (None, "Input must be a non-empty JSON string"),
            ("", "Input must be a non-empty JSON string"),
            ("null", "Root JSON must be a list or object"),
            ('{"annotations": null}', "'annotations' field must be a list"),
            ('{"annotations": [null]}', "item must be a JSON object"),
            ('{"annotations": [123, "string"]}', "item must be a JSON object"),
            ('{invalid_json', "JSON syntax error"),
        ]
        for payload, expected_err in test_cases:
            with self.subTest(payload=payload):
                valid, errors = deserialize_annotations(payload)
                self.assertEqual(len(valid), 0)
                self.assertGreaterEqual(len(errors), 1)
                self.assertTrue(any(expected_err in e for e in errors), f"Expected '{expected_err}' in {errors}")

    def test_serialization_and_deserialization_round_trip(self):
        original = [self.valid_rect, self.valid_poly]
        json_str = serialize_annotations(original)
        self.assertIn("ann-test-rect-001", json_str)
        self.assertIn("ann-test-poly-002", json_str)

        loaded, errors = deserialize_annotations(json_str)
        self.assertEqual(len(errors), 0)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["annotation_id"], self.valid_rect["annotation_id"])
        self.assertEqual(loaded[1]["annotation_id"], self.valid_poly["annotation_id"])
        self.assertEqual(loaded[0]["coordinates"], self.valid_rect["coordinates"])


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.dummy_records = [
            {
                "asset_id": "test:asset-1",
                "visualization_date": "2024-06-01",
                "local_filename": "nile-delta_terra-modis_2024-06-01.png",
                "source_url": "https://example.com/a",
                "raw_sha256": "a" * 64,
                "mission": "Terra",
                "instrument": "MODIS",
            },
            {
                "asset_id": "test:asset-2",
                "visualization_date": "2024-06-15",
                "local_filename": "nile-delta_terra-modis_2024-06-15.png",
                "source_url": "https://example.com/b",
                "raw_sha256": "b" * 64,
                "mission": "Terra",
                "instrument": "MODIS",
            },
        ]
        self.dummy_report = {
            "pairs": [
                {
                    "image_a_id": "test:asset-1",
                    "image_b_id": "test:asset-2",
                    "dates": ["2024-06-01", "2024-06-15"],
                    "status": "diagnostics_only",
                    "global_diagnostic": {"shift_yx_pixels": [0, 0], "edge_ncc_after": 0.649, "supported": True},
                    "supported_patch_count": 4,
                },
                {
                    "image_a_id": "test:asset-1",
                    "image_b_id": "test:asset-3",
                    "dates": ["2024-06-01", "2024-07-01"],
                    "status": "diagnostics_only",
                    "global_diagnostic": {"shift_yx_pixels": [0, 0], "edge_ncc_after": 0.366, "supported": False},
                    "supported_patch_count": 3,
                },
            ],
            "limitations": ["Diagnostic only"],
        }

    def test_load_ui_assets(self):
        assets = load_ui_assets()
        self.assertIn("template", assets)
        self.assertIn("css", assets)
        self.assertIn("js", assets)
        self.assertGreater(len(assets["template"]), 100)
        self.assertGreater(len(assets["css"]), 100)
        self.assertGreater(len(assets["js"]), 100)

    def test_build_pair_options(self):
        options_html = build_pair_options(self.dummy_report["pairs"])
        self.assertIn("2024-06-01 / 2024-06-15", options_html)
        self.assertIn("2024-06-01 / 2024-07-01", options_html)
        self.assertIn("Flagged: July artifacts", options_html)
        self.assertIn("Candidate prototype", options_html)

    def test_build_review_html_output(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / "output/index.html"
            build_review_html(self.dummy_report, self.dummy_records, dest)
            self.assertTrue(dest.exists())
            content = dest.read_text(encoding="utf-8")

            # Check core landmarks and tags
            self.assertIn("<!doctype html>", content.lower())
            self.assertIn("<meta name=\"viewport\"", content)
            self.assertIn("NVIP Visual Intelligence Explorer", content)
            self.assertIn("window.__NVIP_DATA__ =", content)
            self.assertIn("side-by-side", content)
            self.assertIn("swipe", content)
            self.assertIn("overlay", content)
            self.assertIn("difference", content)
            self.assertIn("annotation-modal", content)
            self.assertIn("july-warning-banner", content)
            self.assertIn("notice-guardrail", content)


if __name__ == "__main__":
    unittest.main()
