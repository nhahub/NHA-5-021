"""Offline checks for scheduled Gold production and the candidate decision."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cloud_lightcurves as job
from lightcurve_challenger import compare
from build_restored_lightcurves import targets, attach_identity, physical_stars, IDENTIFIERS


class CloudGold(unittest.TestCase):
    def test_bounded_queue_and_identity(self):
        t = targets()
        cohort = attach_identity(t, physical_stars(t, IDENTIFIERS)[0])
        by_star = cohort.set_index(["mission", "star_id"]).sort_index()
        historic = set()
        for path in (job.DATA / "legacy_sample").glob("*/*.parquet"):
            mission, star = path.stem.split("_")
            historic.update(by_star.loc[[(mission, int(star))]].physical_group)
        for number in range(1, 33):
            products = job.batch(number)
            stars = {r[:2] for r in products}
            self.assertEqual(len(stars), 8)
            frame = by_star.loc[list(stars)].reset_index()
            self.assertEqual(len(frame), 8)
            self.assertFalse(frame.split_conflict.any())
            self.assertEqual(frame.physical_group.nunique(), 8)
            self.assertFalse(historic.intersection(frame.physical_group))
            historic.update(frame.physical_group)
            self.assertEqual(set(frame.split), {"train", "validation"})
            self.assertEqual(set(frame.label), {"planet", "not_planet"})
            self.assertEqual(len(frame.groupby(["mission", "label", "split"])), 8)
        with self.assertRaises(ValueError):
            job.batch(33)
        with self.assertRaises(ValueError):
            job.product("../../example.fits")

    def test_resume_only_valid_downloads(self):
        rows = job.batch(1)[:2]
        with tempfile.TemporaryDirectory() as tmp, patch.object(job, "batch", return_value=rows):
            work = Path(tmp)
            cache = work / "fits"
            cache.mkdir()
            db = job.database(cache)
            mission, star, _, name, *_ = rows[0]
            path = cache / mission / str(star) / (name + ".gz")
            path.parent.mkdir(parents=True)
            path.write_bytes(gzip.compress(b"cached bytes"))
            db.execute("INSERT INTO product(id,mission,star,status,sha256) VALUES (?,?,?,'ok',?)",
                       (name, mission, star, hashlib.sha256(b"cached bytes").hexdigest()))
            db.commit()
            db.close()
            with patch.object(job, "download_products") as fetch:
                with self.assertRaisesRegex(RuntimeError, "incomplete"):
                    job.collect(work, 1)
                self.assertEqual(fetch.call_args.args[3], rows[1:])
                path.write_bytes(b"truncated")
                with self.assertRaisesRegex(RuntimeError, "incomplete"):
                    job.collect(work, 1)
                self.assertEqual(fetch.call_args.args[3], rows)
            self.assertFalse((work / "products.csv").exists())

    def test_immutable_seal_and_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "001"
            folder.mkdir()
            for name in job.FILES:
                (folder / name).write_bytes(name.encode())
            job.seal(folder, 1)
            self.assertEqual(job.resume(root), 2)
            with self.assertRaises(FileExistsError):
                job.seal(folder, 1)
            (root / "batch-001.zip").rename(root / "batch-002.zip")
            with self.assertRaisesRegex(ValueError, "gap"):
                job.resume(root)
            (root / "batch-002.zip").rename(root / "batch-001.zip")
            with patch.object(job, "digest", return_value="bad"):
                with self.assertRaisesRegex(ValueError, "Corrupt"):
                    job.resume(root)

    def test_both_missions_must_win_with_enough_physical_stars(self):
        cases = [(m, y, False, True) for m in ("Kepler", "TESS") for y in ("planet", "not_planet")]
        self.assertFalse(compare(cases)["TESS"]["passes"])
        self.assertTrue(all(s["passes"] for s in compare(cases * 25).values()))
        self.assertFalse(compare([(m, y, True, True) for m, y, *_ in cases] * 25)["Kepler"]["passes"])
        self.assertFalse(compare(cases[:2] * 25)["TESS"]["passes"])

    def test_n8n_graph_is_local_and_ordered(self):
        flow = json.loads((ROOT / "automation/lightcurves/workflow.json").read_bytes())
        nodes = flow["nodes"]
        self.assertEqual([n["parameters"]["url"] for n in nodes[1:]],
                         ["http://127.0.0.1:8794/" + s for s in ("collect", "gold", "compare", "seal")])
        for a, b in zip(nodes, nodes[1:]):
            self.assertEqual(flow["connections"][a["name"]]["main"][0][0]["node"], b["name"])
        self.assertNotIn("id-token: write", (ROOT / ".github/workflows/cloud-lightcurves.yml").read_text())
