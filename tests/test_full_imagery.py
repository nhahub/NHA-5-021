"""Checks for full-screened offline imagery experiments."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class FullArchive(unittest.TestCase):
    def test_no_reentry_through_a_dropped_validation_duplicate(self):
        from prepare_full_buildings import screen

        rows = [
            {"key": i, "split": split, "sha256": pair}
            for i, (split, pair) in enumerate(
                [
                    ("train", ["b", "c"]),
                    ("val", ["f", "d"]),
                    ("val", ["d", "b"]),
                    ("train", ["u", "v"]),
                    ("train", ["z", "u"]),
                ]
            )
        ]
        kept, excluded = screen(rows)
        self.assertEqual([r["key"] for r in kept], [1, 3])
        self.assertIn([0, "shared with validation"], excluded)

    def test_native_crops_and_directional_labels(self):
        from prepare_full_buildings import chip_views

        x = np.zeros((1024, 1024, 3), dtype=np.uint8)
        y = np.zeros(x.shape[:2], dtype=np.uint8)
        y[0, 0] = 1
        y[-1, -1] = 2
        views = chip_views(x, x, y, np.random.default_rng(7), False)
        self.assertEqual(views.shape, (6, 128, 128, 7))
        self.assertEqual(views[3, 0, 0, 6], 1)
        self.assertEqual(views[4, -1, -1, 6], 2)


class Training(unittest.TestCase):
    def setUp(self):
        from importlib.util import find_spec

        if not all(find_spec(name) for name in ("torch", "cv2")):
            self.skipTest("Needs imagery training environment")

    def test_reversal_and_dates(self):
        import torch
        from train_full_buildings import DirectedNet

        model = DirectedNet().eval()
        a, b = torch.rand(2, 3, 32, 32), torch.rand(2, 3, 32, 32)
        with torch.inference_mode():
            output = model(a, b)
            torch.testing.assert_close(output, model(b, a)[:, [0, 2, 1]], rtol=1e-4, atol=1e-5)
            same = model(a, a)
            torch.testing.assert_close(same[:, 1], same[:, 2])

    def test_full_epoch_and_view_coverage(self):
        from train_full_buildings import VIEWS, schedule

        for n in [1, 421, 3287]:
            seen = np.zeros((n, VIEWS), dtype=np.int32)
            for ids, views in schedule(n, np.random.default_rng(41)):
                self.assertEqual(len(set(ids)), n)
                seen[ids, views] += 1
            np.testing.assert_array_equal(seen, 1)

    def test_boundary_input_and_loss(self):
        import torch
        from evaluate_canopy_detail import contour_loss, features

        x = torch.zeros(2, 3, 16, 16)
        f = features(x)
        self.assertEqual(f.shape, (2, 9, 16, 16))
        self.assertTrue(torch.isfinite(f).all())
        mask = torch.zeros(1, 16, 16, dtype=torch.bool)
        mask[:, :, 8:] = True
        edge = torch.cat([mask, mask])[:, None].float() * 30 - 15
        self.assertLess(contour_loss(edge, mask, mask), contour_loss(edge.roll(3, -1), mask, mask))

    def test_agreement_must_support_the_same_direction(self):
        import torch
        from replay_canopy_detail import guarded_flags

        # Col 0 is a weak gain. Col 1 has one outlier favoring gain against two loss votes.
        early = torch.tensor([[-0.02, -10.0, 1.0], [-0.02, 1.0, 1.0], [-0.02, 1.0, 1.0]])
        logits = torch.stack([early, -early], 1)[:, :, None, None, :]
        preds = guarded_flags(logits)
        self.assertEqual(preds["contour"].tolist(), [[1, 1, 2]])
        self.assertEqual(preds["swing"].tolist(), [[0, 1, 2]])
        self.assertEqual(preds["vote"].tolist(), [[1, 0, 2]])

    def test_achromatic_shadow_does_not_hide_color_edits(self):
        from replay_canopy_detail import exposure_only

        a = np.random.default_rng(41).integers(10, 240, size=(64, 64, 3), dtype=np.uint8)
        b = a.copy()
        b[:32] = (a[:32] * 0.7).astype(np.uint8)
        self.assertTrue(exposure_only(a, b))
        self.assertTrue(exposure_only(b, a))
        self.assertFalse(exposure_only(a, a))
        b[5:10, 5:10] = [30, 180, 20]
        self.assertFalse(exposure_only(a, b))

    def test_eligibility_and_matching_grid(self):
        from evaluate_full_buildings import eligible, pilot_grid
        from PIL import Image

        rows = [
            {"key": name, "split": split, "sha256": hashes}
            for name, split, hashes in [
                ("a", "train", ["a", "b"]),
                ("b", "val", ["y", "z"]),
                ("c", "val", ["c", "d"]),
            ]
        ]
        kept, excluded = eligible(rows, [{"split": "train", "sha256": ["z", "w"]}])
        self.assertEqual(([r["key"] for r in kept], excluded), (["c"], ["b"]))
        x = np.random.default_rng(7).integers(256, size=(1024, 1024, 7), dtype="uint8")
        labels = Image.fromarray(x[:, :, 6]).resize((512, 512), Image.Resampling.NEAREST)
        np.testing.assert_array_equal(pilot_grid(x)[:, :, 6], np.asarray(labels))
