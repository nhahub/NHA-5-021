"""SYNTHETIC TEST FIXTURES: empty templates cannot pass reference acceptance."""
import importlib.util
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
RASTERIO_AVAILABLE = importlib.util.find_spec("rasterio") is not None
if RASTERIO_AVAILABLE:
    import rasterio
    from rasterio.transform import from_origin
    import validate_delta_reference as validator


@unittest.skipUnless(RASTERIO_AVAILABLE, "Optional geospatial dependencies are not installed")
class ReferenceAcceptance(unittest.TestCase):
    def inspect(self, code=255, second_reviewer="reviewer-b", shifted=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.fromarray(np.full((128,128),255,np.uint8)).save(root/"joint_valid.png")
            for year in (2018,2026):
                with rasterio.open(root/f"{year}.tif", "w", driver="GTiff", height=128, width=128,
                    count=1,dtype="uint8",crs="EPSG:32636",
                    transform=from_origin(30 if shifted else 0,3840,30,30)) as dst:
                    dst.write(np.full((1,128,128),code,np.uint8))
            (root/"review.json").write_text(json.dumps({"status":"accepted","reviewer":"reviewer-a",
                "independent_reviewer":second_reviewer,"reviewed_at":"2026-11-19"}))
            plan = {"tasks":[{"task_id":"synthetic", "bounds":[0,0,3840,3840],
                "joint_valid_sha256":hashlib.sha256((root/"joint_valid.png").read_bytes()).hexdigest(),
                "observations":[{"label_path":"2018.tif"},{"label_path":"2026.tif"}]}]}
            with patch.object(validator, "ROOT", root): return validator.inspect(plan)

    def test_blank_templates_are_not_ground_truth(self):
        result = self.inspect()
        self.assertEqual(result["accepted_tasks"],0)
        self.assertEqual(result["results"][0]["unreviewed_valid_pixels_by_date"],[16384,16384])

    def test_independent_review_is_required(self):
        self.assertEqual(self.inspect(code=1,second_reviewer="reviewer-a")["accepted_tasks"],0)
        self.assertEqual(self.inspect(code=1)["accepted_tasks"],1)

    def test_shifted_masks_and_unknown_classes_are_rejected(self):
        self.assertEqual(self.inspect(code=1,shifted=True)["accepted_tasks"],0)
        self.assertEqual(self.inspect(code=19)["accepted_tasks"],0)

    def test_all_uncertain_masks_do_not_create_an_evaluation_set(self):
        result = self.inspect(code=254)
        self.assertEqual(result["accepted_tasks"],0)
        self.assertEqual(result["results"][0]["usable_joint_pixels"],0)


if __name__ == "__main__":
    unittest.main()
