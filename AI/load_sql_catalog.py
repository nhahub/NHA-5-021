"""Load the verified inference catalog into NASA_DB with an interactive operator identity."""
import argparse
import hashlib
import json
from contextlib import closing
from pathlib import Path

from AI.sql_catalog import connect


def load(server):
    models = Path(__file__).with_name("models")
    catalog = (models / "priority_catalog.json").read_bytes()
    release = hashlib.sha256(catalog).hexdigest()
    manifest = json.loads((models / "manifest.json").read_text(encoding="utf-8"))
    if release != manifest["priority_catalog"]["sha256"]:
        raise ValueError("Catalog checksum differs from the model manifest")
    records = json.loads(catalog)
    if not records or len({(r["mission"], r["id"]) for r in records}) != len(records):
        raise ValueError("Catalog is empty or has duplicate identifiers")

    with closing(connect(server, interactive=True)) as connection, connection:
        with closing(connection.cursor()) as cursor:
            cursor.execute("""
                SET XACT_ABORT ON;
                IF @@TRANCOUNT = 0 BEGIN TRANSACTION;
                DECLARE @lock int;
                EXEC @lock = sys.sp_getapplock @Resource = 'NVIPCatalogImport',
                    @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 15000;
                IF @lock < 0 THROW 50000, 'Could not lock catalog import', 1;
                IF OBJECT_ID('dbo.NVIPCatalogItems', 'U') IS NULL
                    CREATE TABLE dbo.NVIPCatalogItems (
                        release_sha char(64) NOT NULL, mission varchar(16) NOT NULL,
                        candidate_id varchar(80) NOT NULL, priority varchar(40) NOT NULL,
                        score decimal(8,2) NOT NULL, payload nvarchar(max) NOT NULL,
                        PRIMARY KEY (release_sha, mission, candidate_id), CHECK (ISJSON(payload)=1)
                    );
            """)
            existing = cursor.execute(
                "SELECT COUNT(*) FROM dbo.NVIPCatalogItems WHERE release_sha = ?", release
            ).fetchone()[0]
            if existing == 0:
                cursor.execute("""
                    INSERT INTO dbo.NVIPCatalogItems
                        (release_sha, mission, candidate_id, priority, score, payload)
                    SELECT ?, JSON_VALUE(value, '$.mission'), JSON_VALUE(value, '$.id'),
                           JSON_VALUE(value, '$.priority'), JSON_VALUE(value, '$.score'), value
                    FROM OPENJSON(CAST(? AS nvarchar(max)))
                """, release, catalog.decode("utf-8"))
            saved = cursor.execute(
                "SELECT payload FROM dbo.NVIPCatalogItems WHERE release_sha = ?", release
            )
            index = {(r["mission"], r["id"]): r for r in records}
            for row in saved:
                item = json.loads(row[0])
                if index.pop((item["mission"], item["id"]), None) != item:
                    raise ValueError("Stored catalog differs from the model release")
            if index:
                raise ValueError("Stored catalog is incomplete")
    print(f"Verified {len(records)} catalog rows in NASA_DB.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", help="Azure SQL logical server DNS name")
    load(parser.parse_args().server)
