import json
from pathlib import Path
import tempfile
import unittest

from native.render import JOBS, SOURCE, render


class HostImports(unittest.TestCase):
    def test_private_inactive_imports_preserve_cairo_schedules(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "imports"
            render(out)
            self.assertEqual({f.stem for f in out.glob("*.json")}, JOBS)
            for path in out.glob("*.json"):
                original = json.loads((SOURCE / path.name).read_bytes())
                actual = json.loads(path.read_bytes())
                self.assertFalse(actual["active"])
                self.assertEqual(actual["settings"]["timezone"], "Africa/Cairo")
                node, = [n for n in actual["nodes"] if n["type"].endswith(".httpRequest")]
                params = node["parameters"]
                self.assertEqual(params["url"], "http://127.0.0.1:8792/jobs/" + path.stem)
                params["url"] = "http://feed:8792/jobs/" + path.stem
                self.assertEqual(actual, original)
            with self.assertRaises(ValueError):
                render(out)

    def test_rejects_external_job_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in SOURCE.glob("*.json"):
                (root / path.name).write_text(path.read_text(encoding="utf8").replace(
                    "http://feed:", "https://example.org:"), encoding="utf8")
            with self.assertRaises(ValueError):
                render(root / "output", root)
            self.assertFalse((root / "output").exists())
