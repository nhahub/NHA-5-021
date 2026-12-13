"""Guards against admitting validation stars or fitting scalers on quarantined candidates."""
import tempfile
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

try:
    import pandas as pd
    import sklearn
    import astropy
except ImportError:
    pd=None

@unittest.skipUnless(pd is not None,"Optional astronomical and ML data dependencies")
class CohortSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts=str(Path(__file__).resolve().parents[1]/"scripts")
        sys.path.insert(0,cls.scripts)

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(cls.scripts)

    def test_queue_rejects_new_validation_positive(self):
        from restore_lightcurve_archive import training_candidates
        rows=pd.DataFrame({"mission":["TESS","TESS"],"label":["planet","planet"],"star_id":[1,2],"split_group":["a","b"]})
        with tempfile.TemporaryDirectory() as directory, patch("lightcurve_views.partitions",return_value={"a":"train","b":"validation"}):
            path=Path(directory)/"queue.csv"
            path.write_text("mission,star_id\nTESS,1\n")
            self.assertEqual(training_candidates(rows,path),{("TESS",1)})
            path.write_text("mission,star_id\nTESS,2\n")
            with self.assertRaises(ValueError):
                training_candidates(rows,path)

    def test_scaler_excludes_cross_catalogue_and_unresolved(self):
        from report_lightcurve_cohort import training_scalers, SCALARS
        rows=pd.DataFrame({"split":["train","train","train","test"],"label":["planet","planet","to_score","planet"],
                           "physical_group":["a","b","c","d"],"split_conflict":[False,True,False,False]})
        for c in SCALARS: rows[c]=[2.,200.,300.,400.]
        result=training_scalers(rows)
        self.assertEqual(result["training_signals"],1)
        self.assertEqual(result["scalars"][SCALARS[0]],dict(median=2.,iqr=1.,train_observations=1))

    def test_existing_star_identity_must_agree_with_the_frozen_mapping(self):
        from lightcurve_identity import attach_identity
        rows = pd.DataFrame({"signal_id": ["A", "B"]})
        mapping = pd.DataFrame({"signal_id": ["B", "A"], "physical_group": ["star-2", "star-1"],
                                "split_conflict": [True, False]})
        enriched = attach_identity(rows, mapping)
        self.assertEqual(enriched.physical_group.tolist(), ["star-1", "star-2"])
        self.assertTrue(attach_identity(enriched, mapping).equals(enriched))
        changed = enriched.copy()
        changed.loc[changed.signal_id.eq("B"), "split_conflict"] = False
        with self.assertRaisesRegex(ValueError, "differs"):
            attach_identity(changed, mapping)
        with self.assertRaisesRegex(ValueError, "Missing"):
            attach_identity(rows, mapping.iloc[:1])

    def test_supplement_only_adds_verified_training_stars(self):
        from build_restored_lightcurves import frozen_products, PRODUCT_COLUMNS
        cohort = pd.DataFrame({
            "mission": ["Kepler", "TESS", "TESS", "TESS"],
            "star_id": [1, 2, 3, 4], "label": ["planet"] * 4,
            "split": ["test", "train", "validation", "train"],
            "split_conflict": [False, False, False, True],
        })
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "base.csv"
            extra = Path(folder) / "extra.csv"
            old = ["Kepler", 1, "kplr000000001-2009166043257_llc.fits", 1, "a" * 64, "ok", "https://example.test/k"]
            pd.DataFrame([old], columns=PRODUCT_COLUMNS).to_csv(base, index=False)

            def save(star=2, name=None, count=1, status="ok"):
                name = name or f"tess2018206045859-s0001-{star:016d}-0120-s_lc.fits"
                row = ["TESS", star, name, 1, "b" * 64, status, "https://example.test/t"]
                pd.DataFrame([row] * count, columns=PRODUCT_COLUMNS).to_csv(extra, index=False)

            save()
            self.assertEqual(frozen_products(base, extra, cohort=cohort).star.tolist(), [1, 2])
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                frozen_products(base, extra, expected_digest="c" * 64, cohort=cohort)
            with self.assertRaisesRegex(ValueError, "absent from Bronze"):
                frozen_products(base, cohort=cohort[cohort.mission.eq("TESS")])
            with self.assertRaisesRegex(ValueError, "overlaps"):
                frozen_products(extra, extra, cohort=cohort)
            for args in ({"star": 3}, {"star": 4}, {"star": 5}, {"name": "../untrusted.fits"},
                         {"name": "tess2018206045859-s0001-0000000000000003-0120-s_lc.fits"},
                         {"count": 2}, {"status": "queued"}):
                with self.subTest(args=args):
                    save(**args)
                    with self.assertRaises(ValueError):
                        frozen_products(base, extra, cohort=cohort)
