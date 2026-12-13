"""Freeze an acquisition cohort in one SQLite read transaction. FITS stay outside Git."""
import argparse
from contextlib import closing
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3


def write_table(db, output, query):
    rows = db.execute(query)
    with output.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped:
        with io.TextIOWrapper(zipped, encoding="utf-8", newline="") as text:
            writer = csv.writer(text, lineterminator="\n")
            writer.writerow([col[0] for col in rows.description])
            writer.writerows(rows)
    return hashlib.sha256(output.read_bytes()).hexdigest()


def freeze(cache, output):
    output.mkdir(parents=True, exist_ok=False)
    with closing(sqlite3.connect((cache / "manifest.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if db.execute("SELECT count(*) FROM inventory WHERE status <> 'done'").fetchone()[0]:
            raise ValueError("Archive inventory incomplete")
        db.execute("""CREATE TEMP VIEW coverage AS
            SELECT t.mission,t.star,count(p.id) AS products,
                   sum(CASE WHEN p.status='ok' THEN 1 ELSE 0 END) AS verified
            FROM target t LEFT JOIN product p ON p.star=t.star AND p.mission=t.mission
            GROUP BY t.mission,t.star""")
        hashes = {}
        for name, query in {
            "coverage.csv.gz": "SELECT * FROM coverage ORDER BY mission,star",
            "products.csv.gz": """SELECT p.mission,p.star,p.id,p.segment,p.sha256,p.status,p.url
                FROM product p JOIN coverage c USING(mission,star)
                WHERE c.products=c.verified AND c.products>0 ORDER BY p.mission,p.star,p.id""",
        }.items():
            hashes[name] = write_table(db, output / name, query)
        missions = {}
        for mission,stars,complete,products,verified in db.execute("""SELECT mission,count(*),
            sum(CASE WHEN products=verified AND products>0 THEN 1 ELSE 0 END),sum(products),sum(verified)
            FROM coverage GROUP BY mission"""):
            missions[mission] = dict(stars=stars,complete=complete,products=products,verified=verified)
    (output / "snapshot.json").write_text(json.dumps(dict(missions=missions,sha256=hashes),indent=2)+"\n")
    print(missions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    freeze(args.cache, args.output)
