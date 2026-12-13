"""SYNTHETIC TEST FIXTURE for the targeted TESS development replay."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    import astropy
    import pandas as pd
    import pyarrow
    import sklearn
except ImportError:
    pd = None


@unittest.skipUnless(pd is not None, "Optional astronomical and ML data dependencies")
class CadenceChallengeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = str(Path(__file__).resolve().parents[1] / "scripts")
        sys.path.insert(0, cls.scripts)

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(cls.scripts)

    def test_only_manifest_training_ids_requested_and_hash_checked(self):
        from audit_tess_cadence_shortcut import training_rows

        manifest = pd.DataFrame([dict(signal_id="example", physical_group="TESS:1", mission="TESS",
                                      label="planet", split="train", array_sha256="abc")])
        source = manifest.assign(product_family="TESS-QLP", split_conflict=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "training.csv"
            manifest.to_csv(path, index=False)
            with patch("audit_tess_cadence_shortcut.pd.read_parquet", return_value=source) as read:
                self.assertEqual(training_rows(root, path).product_family.tolist(), ["TESS-QLP"])
                self.assertEqual(read.call_args.kwargs["filters"],
                                 [("split", "==", "train"), ("signal_id", "in", ["example"])])
            with patch("audit_tess_cadence_shortcut.pd.read_parquet", return_value=source.assign(array_sha256="xyz")):
                with self.assertRaisesRegex(ValueError, "Manifest differs"):
                    training_rows(root, path)
            manifest.assign(split="test").to_csv(path, index=False)
            with patch("audit_tess_cadence_shortcut.pd.read_parquet") as read:
                with self.assertRaisesRegex(ValueError, "training signals"):
                    training_rows(root, path)
                read.assert_not_called()

    def test_group_overlap_across_different_signals_fails(self):
        from evaluate_tess_cadence_challenge import verify_disjoint

        base = pd.DataFrame([dict(signal_id="older", physical_group="shared")])
        extra = pd.DataFrame([dict(signal_id="new", physical_group="shared", mission="TESS", split="train")])
        with self.assertRaisesRegex(ValueError, "overlaps"):
            verify_disjoint(base, extra)

    def test_family_prediction_is_independent_of_challenge_labels(self):
        from audit_tess_cadence_shortcut import family_scores
        from evaluate_tess_cadence_challenge import measures

        fit = pd.DataFrame({"mission": ["TESS"] * 4, "product_family": ["A","A","B","B"],
                            "label": ["planet","planet","not_planet","not_planet"]})
        extra = fit.iloc[[0, 2]].copy()
        extra["label"] = ["not_planet", "planet"]
        scores = family_scores(fit, extra)
        self.assertEqual(scores.tolist(), [.75, .25])
        self.assertEqual(measures(extra.label.eq("planet"), scores, .5)["balanced_accuracy"], 0.)
        self.assertEqual(family_scores(fit, extra.drop(columns="label")).tolist(), scores.tolist())
