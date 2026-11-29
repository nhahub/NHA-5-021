"""Regression checks for files moved during repository organization.

Notebook setup is executed without collection cells or network access.
"""
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = (
    "notebooks/exoplanet/Kepler.ipynb",
    "notebooks/exoplanet/Tess.ipynb",
    "notebooks/exoplanet/exploration.ipynb",
    "notebooks/exoplanet/Donki.ipynb",
    "notebooks/exoplanet/NeoWs.ipynb",
    "notebooks/exoplanet/Understanding_Data.ipynb",
    "notebooks/exoplanet/Planets.ipynb",
    "notebooks/lightcurves/lightcurvers_bronze.ipynb",
    "notebooks/lightcurves/lightcurves_silver.ipynb",
)


class RepositoryLayoutTests(unittest.TestCase):
    def test_ci_dependency_files_and_nested_includes_exist(self):
        workflow = (ROOT / ".github/workflows/docs-ci.yml").read_text()
        requirements = re.findall(r"(?<!\S)-r\s+(\S+)", workflow)
        self.assertTrue(requirements)
        checked = set()

        def check(path):
            path = path.resolve()
            self.assertTrue(path.is_relative_to(ROOT))
            self.assertTrue(path.is_file(), str(path))
            if path in checked:
                return
            checked.add(path)
            for line in path.read_text().splitlines():
                if line.startswith("-r "):
                    check(path.parent / line[3:].strip())

        for relative in requirements:
            check(ROOT / relative)
        for path in (ROOT / "requirements").glob("*.txt"):
            check(path)

    def test_notebook_data_paths_work_from_root_and_nested_folders(self):
        original = Path.cwd()
        try:
            for relative in NOTEBOOKS:
                path = ROOT / relative
                notebook = json.loads(path.read_text(encoding="utf-8"))
                setup = "".join(notebook["cells"][0]["source"])
                for start in (ROOT, path.parent):
                    with self.subTest(notebook=relative, start=start):
                        os.chdir(start)
                        namespace = {}
                        exec(compile(setup, str(path), "exec"), namespace)
                        self.assertEqual(Path.cwd(), ROOT)
                        self.assertEqual(namespace["REPO_ROOT"], ROOT)
                        self.assertTrue(Path("data/Exoplanet_Data/catalogs/Kepler.csv").is_file())
        finally:
            os.chdir(original)

    def test_notebook_setup_rejects_an_unrelated_directory(self):
        notebook = json.loads((ROOT / NOTEBOOKS[0]).read_text(encoding="utf-8"))
        original = Path.cwd()
        try:
            with tempfile.TemporaryDirectory() as directory:
                os.chdir(directory)
                with self.assertRaisesRegex(RuntimeError, "AI_in_Space checkout"):
                    exec("".join(notebook["cells"][0]["source"]), {})
                os.chdir(original)
        finally:
            os.chdir(original)
