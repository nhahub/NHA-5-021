"""Regression checks for the independent-image failures and evidence returned to the website."""

from pathlib import Path
import importlib.util
import unittest
from unittest.mock import Mock

import numpy as np
from PIL import Image, ImageDraw

from AI.transit import screen_plot, numeric_features
from src.nvip_imagery.change_prediction import structural_change_map
from src.nvip_imagery.change_prediction import ChangeModelCatalog


class ImageEvidenceTests(unittest.TestCase):
    def test_positive_model_needs_a_central_dip(self):
        model = Mock()
        model.predict.side_effect = lambda _: {
            "classification": "planet-like transit",
            "decision_score": 1.0,
        }
        flat = Image.new("L", (96, 64), 255)
        ImageDraw.Draw(flat).line((0, 10, 95, 10), fill=0)
        self.assertEqual(screen_plot(model, flat)["classification"], "inconclusive")
        dip = flat.copy()
        ImageDraw.Draw(dip).rectangle((39, 0, 57, 63), fill=255)
        ImageDraw.Draw(dip).line([(38, 10), (44, 52), (52, 52), (58, 10)], fill=0)
        self.assertEqual(
            screen_plot(model, dip)["classification"], "planet-like transit"
        )

    def test_masked_color_difference_cannot_leak_into_neighbors(self):
        frames = np.full((2, 3, 32, 32), 65, np.uint8)
        frames[1, :, 13:17, 13:17] = 255
        valid = np.ones((32, 32), bool)
        valid[13:17, 13:17] = False
        self.assertFalse(structural_change_map(frames, valid, 32).any())

    @unittest.skipUnless(
        importlib.util.find_spec("onnxruntime"), "requires satellite runtime"
    )
    def test_urban_direction_reverses_and_identical_dates_are_empty(self):
        path = Path(__file__).resolve().parents[1] / "AI/static/examples"
        with (
            Image.open(path / "satellite-2018.jpg") as a,
            Image.open(path / "satellite-2019.jpg") as b,
        ):
            first, second = a.convert("RGB"), b.convert("RGB")
        predictor = ChangeModelCatalog()
        for earlier, later in [(first, second), (second, first)]:
            result = predictor.predict(earlier, later)
            self.assertEqual(result["water_assessment"], "inconclusive")
            for direction in ("gain", "loss"):
                self.assertEqual(result["changes"]["water_"+direction]["pixels"], 0)
        same = predictor.predict(first, first)
        self.assertEqual(same["changes"]["vegetation_gain"]["pixels"] + same["changes"]["vegetation_loss"]["pixels"], 0)
        with self.assertRaisesRegex(ValueError, "No jointly valid"):
            predictor.predict(first, second, Image.new("L", first.size, 0))

    def test_scene_wide_adjustments_and_shift_are_distinguished_from_local_changes(
        self,
    ):
        from src.nvip_imagery.relative_cover import ambiguity_reason

        rng = np.random.default_rng(712)
        original = rng.integers(8, 233, size=(3, 32, 32), dtype=np.uint8)
        usable = np.ones((32, 32), dtype=bool)

        def reason(later):
            return ambiguity_reason(np.stack((original, later)), usable)

        self.assertIsNone(reason(original))
        tint = (original * np.array([1.08, 0.92, 1.0])[:, None, None]).astype(np.uint8)
        self.assertEqual(reason(tint), "global_color_transform")
        self.assertIsNone(
            reason(np.where(np.indices((32, 32))[0] < 16, original, tint))
        )
        shifted = np.roll(original, 1, axis=2)
        self.assertEqual(reason(shifted), "grid_translation")
        shifted[:, 12:20, 14:18] = 242
        self.assertIsNone(reason(shifted))

    def test_invalid_numeric_duration_cannot_receive_a_prediction(self):
        with self.assertRaisesRegex(ValueError, "shorter"):
            numeric_features("Kepler", 1, 24, 100)
