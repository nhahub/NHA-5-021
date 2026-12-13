import copy
from pathlib import Path
import sys
import unittest

try:
    import astropy
    import pandas as pd
except ImportError:
    pd = None


@unittest.skipUnless(pd is not None, "Optional astronomical data dependencies")
class TessCadenceAcquisitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = str(Path(__file__).resolve().parents[1] / "scripts")
        sys.path.insert(0, cls.scripts)

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(cls.scripts)

    def sample(self):
        def rows(star, products):
            return pd.DataFrame(
                [
                    ("TESS", star, sector, product, "https://archive.stsci.edu/" + product, size, status)
                    for product, sector, size, status in products
                ],
                columns=["mission", "star", "segment", "id", "url", "bytes", "status"],
            )

        return {
            1: ("not_planet", "TESS:1", "TESS-2min", rows(1, [("a", 15, None, "queued"), ("b", 21, 300, "ok")])),
            2: ("planet", "TESS:2", "TESS-QLP", rows(2, [("c", 30, 200, "queued")])),
            3: ("planet", "TESS:3", "TESS-2min", rows(3, [("d", 21, 100, "queued")])),
            4: ("not_planet", "TESS:1", "TESS-2min", rows(4, [("e", 65, 200, "queued")])),
        }

    def test_selects_underrepresented_classes_and_unique_physical_stars(self):
        from supplement_tess_cadence import make_selection, validate_plan

        entries = self.sample()
        plan = make_selection(entries)
        self.assertEqual(plan, make_selection(dict(reversed(list(entries.items())))))
        self.assertEqual(plan["selected_products"], 2)
        self.assertIn(2, {r["star_id"] for r in plan["stars"]})
        self.assertNotIn(3, {r["star_id"] for r in plan["stars"]})
        self.assertEqual(len(validate_plan(plan, entries)), 2)
        singleton = make_selection({1: entries[1]})
        self.assertIsNone(validate_plan(singleton, entries)[0][-1])

    def test_fetch_plan_rejects_unapproved_star_and_partial_download(self):
        from supplement_tess_cadence import make_selection, validate_plan

        entries = self.sample()
        plan = make_selection({1: entries[1]})
        corrupted = copy.deepcopy(plan)
        corrupted["stars"][0]["star_id"] = 99
        with self.assertRaisesRegex(ValueError, "audited training stars"):
            validate_plan(corrupted, entries)
        products = entries[1][-1].copy()
        products.loc[products.id.eq("b"),"status"] = "queued"
        changed = {1: (*entries[1][:-1],products)}
        with self.assertRaisesRegex(ValueError, "complete every selected star"):
            validate_plan(plan, changed)
