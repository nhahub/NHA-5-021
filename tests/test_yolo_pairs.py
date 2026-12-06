from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.change_upload import prepare_comparison
from nvip_imagery.yolo_pairs import bits_from_cover, border_padding_mask, paired_grid


class PairContracts(unittest.TestCase):
    def test_narrow_border_channel_and_isolated_shadow(self):
        rgb = np.full((600, 600, 3), 90, np.uint8)
        rgb[:300, 301] = 0
        rgb[299, 298:305] = 0
        rgb[300, 305] = 0  # Only diagonally adjacent to the channel.
        mask = border_padding_mask(rgb)
        self.assertTrue(mask[299, 298])
        self.assertFalse(mask[300, 305])
        self.assertEqual(int(mask.sum()), 306)

    def test_earlier_mask_uses_same_letterbox_as_earlier_photo(self):
        a = Image.new("RGB", (80, 40), "white")
        b = Image.new("RGB", (80, 80), "white")
        mask = Image.new("L", a.size, 255)
        pair, _ = prepare_comparison(dict(before=a, after=b, valid_mask=mask))
        np.testing.assert_array_equal(np.asarray(pair["before"])[:, :, 0], np.asarray(pair["valid_mask"]))
        with self.assertRaisesRegex(ValueError, "either observation"):
            prepare_comparison(dict(before=a, after=b, valid_mask=Image.new("L", (12, 30))))

    def test_direction_and_overlapping_transitions(self):
        before = np.array([[0, 1, 2, 1, 2]], dtype=np.uint8)
        after = np.array([[1, 0, 0, 2, 1]], dtype=np.uint8)
        np.testing.assert_array_equal(bits_from_cover(before, after), [[1, 2, 8, 6, 9]])
        np.testing.assert_array_equal(bits_from_cover(after, before), [[2, 1, 4, 9, 6]])
        self.assertFalse(bits_from_cover(before, before).any())

    def test_letterbox_joint_validity_and_date_order(self):
        a = np.full((8, 16, 3), 20, np.uint8)
        b = np.full_like(a, 70)
        b[:2, :2] = 0
        x, valid, box = paired_grid(Image.fromarray(a), Image.fromarray(b), 8)
        self.assertEqual(box, (0, 2, 8, 6))
        self.assertEqual(x.shape, (2, 3, 8, 8))
        self.assertEqual(valid.sum(), 31)
        self.assertFalse(valid[2, 0])
        self.assertEqual(x[:, 0, 3, 3].tolist(), [20, 70])

    def test_grayscale_and_different_grids_are_rejected(self):
        a = Image.new("RGB", (8, 8))
        for b in [Image.new("RGB", (8, 6)), Image.new("L", (8, 8))]:
            with self.assertRaises(ValueError): paired_grid(a, b, 8)
