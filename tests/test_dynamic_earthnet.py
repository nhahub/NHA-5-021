"""SYNTHETIC TEST FIXTURES: no image here is a satellite observation."""
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from nvip_imagery.dynamic_earthnet import (MONTHS, DAYS, checked_splits, safe_member,
    checked_labels, transitions, change_counts, read_rgb_infra, image_validity)
from download_dynamic_earthnet import get_part, DownloadForm
from prepare_dynamic_earthnet import preserve


class DynamicEarthNetContracts(unittest.TestCase):
    def test_changes_are_multilabel_and_preserve_direction(self):
        before = np.array([[5, 2, 1, 3, 0]], np.uint8)
        after = np.array([[2, 5, 2, 4, 1]], np.uint8)
        semantic, bits = transitions(before, after)
        np.testing.assert_array_equal(bits, [[9, 6, 0, 0, 1]])
        np.testing.assert_array_equal(semantic, before * 7 + after)
        self.assertEqual(change_counts(bits), {"vegetation_gain": 2, "vegetation_loss": 1,
                                               "water_gain": 1, "water_loss": 1})
        _, reverse = transitions(after, before)
        self.assertEqual(change_counts(reverse)["water_gain"], change_counts(bits)["water_loss"])

    def test_invalid_pixels_do_not_count_as_all_four_changes(self):
        a = np.array([[5, 5]], np.uint8)
        b = np.array([[2, 2]], np.uint8)
        semantic, bits = transitions(a, b, np.array([[True, False]]))
        self.assertEqual(int(semantic[0, 1]), 255)
        self.assertEqual(change_counts(bits)["vegetation_gain"], 1)
        self.assertEqual(change_counts(bits)["water_gain"], 0)

    def test_unknown_labels_and_misaligned_masks_fail(self):
        for a, b, mask in [(np.array([[7]]), np.array([[0]]), None),
                           (np.array([[-1]]), np.array([[0]]), None),
                           (np.array([[1.0]]), np.array([[0]]), None),
                           (np.zeros((2, 2), np.uint8), np.zeros((2, 2), np.uint8), np.ones((2, 1), bool))]:
            with self.assertRaises(ValueError): transitions(a, b, mask)

    def test_monthly_dates_pair_exactly_one_calendar_year(self):
        self.assertEqual(len(DAYS), 24)
        self.assertEqual(DAYS[0], 0)
        self.assertEqual(DAYS[12], 365)
        for i in range(12):
            self.assertEqual(MONTHS[i].month, MONTHS[i + 12].month)
            self.assertEqual(DAYS[i + 12] - DAYS[i], 365)

    def test_complete_locations_cannot_cross_splits(self):
        value = {"train": ["1_2_13"], "val": ["3_4_13"], "test": ["5_6_13"]}
        self.assertEqual(checked_splits(value)["5_6_13"], "test")
        value["test"].append("1_2_13")
        with self.assertRaises(ValueError): checked_splits(value)

    def test_archive_paths_cannot_escape_or_use_windows_drives(self):
        self.assertEqual(str(safe_member("DynamicEarthNet/train/1_2_13/a.jpeg")),
                         "DynamicEarthNet/train/1_2_13/a.jpeg")
        for name in ("../escape", "/absolute", "C:/escape", "DynamicEarthNet/../../escape", "DynamicEarthNet\\escape"):
            with self.assertRaises(ValueError): safe_member(name)

    def test_label_arrays_reject_wrong_shape_and_unknown_codes(self):
        def body(a):
            f = io.BytesIO(); np.save(f, a, allow_pickle=False); return f.getvalue()
        good = np.zeros((24, 8, 8), np.uint8)
        self.assertEqual(checked_labels(body(good), size=8).shape, good.shape)
        good[0, 0, 0] = 255
        with self.assertRaises(ValueError): checked_labels(body(good), size=8)
        with self.assertRaises(ValueError): checked_labels(body(np.zeros((8, 8, 24), np.uint8)), size=8)

    def test_band_layout_and_padding_are_explicit(self):
        def jpeg(a):
            f = io.BytesIO(); Image.fromarray(a).save(f, format="JPEG"); return f.getvalue()
        rgb = jpeg(np.full((8, 8, 3), 80, np.uint8))
        infrared = jpeg(np.full((8, 8), 140, np.uint8))
        image = read_rgb_infra(rgb, infrared, size=8)
        self.assertEqual(image.shape, (8, 8, 4))
        self.assertTrue(image_validity(image).all())
        with self.assertRaises(ValueError): read_rgb_infra(rgb, rgb, size=8)
        image[0, 0] = 0
        self.assertFalse(image_validity(image)[0, 0])

    def test_original_extraction_refuses_changed_existing_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "source.bin"
            preserve(p, b"original")
            with self.assertRaises(ValueError): preserve(p, b"changed")
            self.assertEqual(p.read_bytes(), b"original")


class Response(io.BytesIO):
    def __init__(self, data, status, content_range):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Range": content_range}


class BoundedDownloadContracts(unittest.TestCase):
    def test_resumes_exact_remaining_range_without_duplicate_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "part-0000").write_bytes(b"abc")
            def request(req, timeout):
                self.assertEqual(req.headers["Range"], "bytes=3-5")
                return Response(b"def", 206, "bytes 3-5/6")
            with patch("download_dynamic_earthnet.SIZE", 6), patch("download_dynamic_earthnet.urlopen", request):
                self.assertEqual(get_part("https://example.invalid", 0, 0, 5, path), 6)
            self.assertEqual((path / "part-0000").read_bytes(), b"abcdef")

    def test_ignored_range_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("download_dynamic_earthnet.urlopen", return_value=Response(b"whole file", 200, "")):
                with self.assertRaises(ValueError): get_part("https://example.invalid", 0, 0, 2, Path(directory))
            self.assertFalse((Path(directory) / "part-0000").exists())

    def test_oversized_response_cannot_overflow_a_part(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("download_dynamic_earthnet.SIZE", 3), patch("download_dynamic_earthnet.urlopen",
                    return_value=Response(b"four", 206, "bytes 0-2/3")):
                with self.assertRaises(ValueError): get_part("https://example.invalid", 0, 0, 2, Path(directory))
            self.assertLessEqual((Path(directory) / "part-0000").stat().st_size, 3)


if __name__ == "__main__":
    unittest.main()
