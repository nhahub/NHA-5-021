"""SYNTHETIC TEST FIXTURES: no fixture is a satellite observation."""
import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
TORCH_AVAILABLE = importlib.util.find_spec("torch") is not None
if TORCH_AVAILABLE:
    import torch
    from nvip_imagery.spatial_change import (paired_input, paired_augmentation, masked_loss,
        class_weights, confusion_metrics, SmallChangeUNet)


@unittest.skipUnless(TORCH_AVAILABLE, "Optional spatial training dependencies are not installed")
class SpatialContracts(unittest.TestCase):
    def test_augmentation_keeps_both_dates_and_labels_aligned(self):
        label = np.arange(16, dtype=np.uint8).reshape(4, 4)
        a = np.repeat(label[..., None], 3, 2); b = a + 20
        valid = label % 2 == 0
        for rotation in range(4):
            for flip in (False, True):
                aa, bb, ll, vv = paired_augmentation(a, b, label, valid, rotation, flip)
                np.testing.assert_array_equal(aa[..., 0], ll)
                np.testing.assert_array_equal(bb[..., 0], ll + 20)
                np.testing.assert_array_equal(vv, ll % 2 == 0)

    def test_masked_pixels_do_not_contribute_to_loss(self):
        torch.manual_seed(0)
        logits = torch.randn(1, 10, 8, 8)
        target = torch.zeros((1,8,8), dtype=torch.long); target[:, :4] = 255
        altered = logits.clone(); altered[:, :, :4] += torch.randn_like(altered[:, :, :4]) * 100
        weights = torch.ones(10)
        self.assertAlmostEqual(masked_loss(logits, target, weights).item(),
                               masked_loss(altered, target, weights).item(), places=6)
        with self.assertRaises(ValueError):
            masked_loss(logits, torch.full_like(target, 255), weights)

    def test_input_retains_temporal_order_and_masks_padding(self):
        a = np.full((4,4,3), 30, np.uint8); b = a + 50
        valid = np.ones((4,4), bool); valid[0] = False
        forward, reverse = paired_input(a,b,valid), paired_input(b,a,valid)
        np.testing.assert_allclose(forward[6:], -reverse[6:])
        self.assertFalse(np.any(forward[:,0]))

    def test_binary_metric_counts_wrong_transition_as_detected_change(self):
        cm = np.zeros((10,10)); cm[0,0] = 70; cm[0,1] = 10; cm[1,0] = 5; cm[1,2] = 15
        result = confusion_metrics(cm)
        self.assertEqual(result["binary_change_precision"], 0.6)
        self.assertEqual(result["binary_change_recall"], 0.75)
        self.assertEqual(result["binary_change_iou"], 0.5)
        self.assertEqual(result["per_class_iou"][1], 0)

    def test_small_network_preserves_non_power_of_two_image_size(self):
        torch.set_num_threads(2)
        with torch.inference_mode():
            output = SmallChangeUNet(width=4)(torch.zeros(1,9,65,67))
        self.assertEqual(tuple(output.shape), (1,10,65,67))

    def test_four_band_land_cover_configuration(self):
        torch.set_num_threads(2)
        with torch.inference_mode():
            output = SmallChangeUNet(width=4, input_channels=4, num_classes=7)(torch.zeros(1,4,32,32))
        self.assertEqual(tuple(output.shape), (1,7,32,32))
        self.assertTrue(torch.isfinite(output).all())

    def test_training_class_weights_are_bounded(self):
        weights = class_weights([1000000,1,2,3,4,5,6,7,8,9])
        self.assertTrue(np.all((weights >= .25) & (weights <= 4)))
        with self.assertRaises(ValueError): class_weights([0] * 10)


if __name__ == "__main__":
    unittest.main()
