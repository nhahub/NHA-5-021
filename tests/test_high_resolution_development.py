"""Unit checks for the offline boundary and high-resolution building studies."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class BuildingLabels(unittest.TestCase):
    def test_ignore_ambiguous_pixels_and_reject_missing_labels(self):
        from prepare_building_research import direction_labels

        gain = np.array([False, True, False, True])
        loss = np.array([False, False, True, True])
        np.testing.assert_array_equal(direction_labels(gain, loss, gain | loss), [0, 1, 2, 255])
        with self.assertRaises(ValueError):
            direction_labels(gain, loss, gain)

    def test_validation_wins_in_either_order_across_dates(self):
        from prepare_building_research import distinct

        rows = [
            {"key": k, "split": s, "sha256": h, "source": "s2looking"}
            for k, s, h in [
                ("a", "train", ["1", "2"]),
                ("b", "val", ["2", "3"]),
                ("c", "train", ["4", "5"]),
                ("d", "train", ["5", "6"]),
            ]
        ]
        kept, excluded = distinct(rows)
        self.assertEqual([r["key"] for r in kept], ["b", "c"])
        self.assertEqual([r[2] for r in excluded], ["a", "d"])
        self.assertEqual(distinct(rows[::-1])[0][0]["key"], "b")


class ImageModels(unittest.TestCase):
    def setUp(self):
        try:
            import cv2  # noqa: F401
            import torch  # noqa: F401
        except ImportError:
            self.skipTest("Optional imagery training environment needed")

    def test_edge_band_loss_and_consensus(self):
        import torch
        from train_vegetation_boundaries import Consensus, boundary_loss, edge_band

        first = torch.zeros((1, 12, 12), dtype=torch.bool)
        second = first.clone()
        second[:, :, 6:] = True
        self.assertEqual(edge_band(first).sum(), 0)
        self.assertEqual(edge_band(second).sum(), 48)
        logits = torch.zeros((2, 1, 12, 12), requires_grad=True)
        value = boundary_loss(logits, first, second, 0.75, True)
        value.backward()
        self.assertTrue(torch.isfinite(logits.grad).all())
        self.assertGreater(abs(logits.grad[1, 0, 4, 6]), abs(logits.grad[1, 0, 4, 10]))

        class Echo(torch.nn.Module):
            def forward(self, a, b):
                return torch.cat([a, b], dim=0)

        ensemble = Consensus([Echo(), Echo()], augment=True)
        self.assertTrue(torch.equal(ensemble(first.float(), second.float()), torch.cat([first, second])))

    def test_binary_loss_ignores_direction_and_unscored_cells(self):
        import torch
        from train_high_resolution_buildings import objective

        logits = torch.tensor([[[[0.0, 2.0]], [[3.0, 1.0]], [[1.0, 4.0]]]], requires_grad=True)
        labels = torch.tensor([[[1, 255]]])
        swapped = logits[:, [0, 2, 1]]
        binary = objective(logits, labels, True)
        self.assertTrue(torch.allclose(binary, objective(swapped, labels, True)))
        self.assertLess(objective(logits, labels, False), objective(swapped, labels, False))
        binary.backward()
        self.assertEqual(logits.grad[:, :, :, 1].abs().sum(), 0)

    def test_reversed_predictions_are_only_correct_for_binary(self):
        from train_high_resolution_buildings import score

        matrix = np.array([[50, 0, 0], [0, 0, 8], [0, 2, 0]])
        self.assertEqual(score(matrix, False)["directional_f1"], 0)
        self.assertEqual(score(matrix, True)["binary_f1"], 1.0)
        self.assertNotIn("gain", score(matrix, True))

    def test_paired_prediction_is_consistent_when_dates_are_swapped(self):
        import torch
        from evaluate_building_symmetry import Reversible

        class Direction(torch.nn.Module):
            def forward(self, a, b):
                return torch.cat([a, b, b - a], dim=1)

        before, after = torch.zeros((1, 1, 2, 2)), torch.ones((1, 1, 2, 2))
        model = Reversible([Direction()])
        self.assertTrue(torch.equal(model(before, after), model(after, before)[:, [0, 2, 1]]))
        self.assertFalse(torch.equal(model(before, after), model(after, before)))
