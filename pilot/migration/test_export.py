import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from export_azure import APP, OMIT, REPO, SCIENCE, export, queries


class ReadOnlyCursor:
    def __init__(self, extra=None):
        self.inventory = sorted(APP | OMIT | {"dbo."+t for t in SCIENCE} | set(extra or []))
        self.rows = []
        self.commands = []

    def execute(self, command):
        self.commands.append(command)
        if command == "SELECT DB_NAME()":
            self.rows = [("NASA_DB",)]
        elif "FROM sys.tables" in command:
            self.rows = [(t,) for t in self.inventory]
        elif "COUNT_BIG" in command:
            self.rows = [(0, 0)]
        else:
            self.rows = []
        return self

    def fetchone(self):
        return self.rows[0]

    def __iter__(self):
        return iter(self.rows)

    def close(self):
        pass


class FixtureConnection:
    def __init__(self, extra=None):
        self.read = ReadOnlyCursor(extra)
        self.rolled_back = False

    def cursor(self):
        return self.read

    def rollback(self):
        self.rolled_back = True


class TestReadOnlyExport(unittest.TestCase):
    def test_archive_inventory_and_relations_follow_checked_in_schema(self):
        source = (REPO/"Database/NASA.sql").read_text(encoding="utf-8-sig")
        tables = re.findall(r"CREATE TABLE dbo\.(\w+)\s*\((.*?)\);", source, re.I | re.S)
        self.assertEqual(set(dict(tables)), set(SCIENCE))
        for tab, ddl in tables:
            key, references = SCIENCE[tab]
            self.assertRegex(ddl, rf"(?im)^\s*{key}\s+[^\n]+PRIMARY KEY")
            found = {col: parent for col, parent in re.findall(
                r"FOREIGN KEY\s*\((\w+)\)\s*REFERENCES\s+dbo\.(\w+)", ddl, re.I)}
            self.assertEqual(found, references)
        projections = "\n".join(q for qs in queries().values() for q in qs).lower()
        for credential in ["password_hash", "salt", "auth.usersessions", "auth.passwordcredentials", "token_hash"]:
            self.assertNotIn(credential, projections)
        self.assertNotIn("u.*", projections)

    def test_export_is_read_only_and_manifest_is_written_after_last_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = FixtureConnection()
            dest = Path(tmp)/"snapshot"
            export(db,dest)
            manifest = json.loads((dest/"manifest.json").read_bytes())
            self.assertEqual(len(manifest["tables"]),11)
            self.assertTrue(db.rolled_back)
            self.assertTrue(all(s.lstrip().upper().startswith(("SELECT ", "SET ")) for s in db.read.commands))
            for name, expected in manifest["tables"].items():
                data=(dest/(name+".jsonl")).read_bytes()
                self.assertEqual(expected, {"rows":0,"sha256":hashlib.sha256(data).hexdigest()})
            with self.assertRaises(FileExistsError):
                export(db,dest)

    def test_inventory_drift_stops_before_writing_private_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"snapshot"
            with self.assertRaisesRegex(ValueError,"Database inventory changed"):
                export(FixtureConnection(["dbo.Unreviewed"]),target)
            self.assertFalse((target/"manifest.json").exists())
            self.assertEqual(list(target.iterdir()),[])


if __name__ == "__main__":
    unittest.main()
