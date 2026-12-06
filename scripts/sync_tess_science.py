"""Restore missing TESS candidates and metadata from the versioned cleaned CSV pair."""
import argparse
import csv
import json
from pathlib import Path
from contextlib import closing
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.sql_catalog import connect

SOURCE = ROOT / "data/Exoplanet_Data/Cleaned/Tess"
COLUMNS = """tid toi toidisplay toipfx pl_pnum tfopwg_disp st_tmag st_tmagerr rastr ra decstr dec
st_pmra st_pmraerr st_pmdec st_pmdecerr pl_tranmid pl_tranmiderr pl_orbper pl_orbpererr pl_trandurh
pl_trandurherr pl_trandep pl_trandeperr pl_rade pl_radeerr pl_insol pl_eqt st_dist st_disterr
st_teff st_tefferr st_logg st_loggerr st_rad st_raderr""".split()
META = ["toi", "toi_created", "rowupdate", "release_date"]


def read_csv(filename, columns):
    with (SOURCE / filename).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if set(reader.fieldnames or []) != set(columns):
            raise ValueError("Unexpected columns in " + filename)
        records = [{key: value.strip() or None for key, value in row.items()} for row in reader]
    if not records or len({r["toi"] for r in records}) != len(records) or any(not r["toi"] for r in records):
        raise ValueError("Missing or duplicate TOI in " + filename)
    return records


def sync(db):
    candidates = read_csv("Tess_cleaned.csv", [*COLUMNS, "hostname"])
    metadata = read_csv("Tess_metadata.csv", META)
    if {r["toi"] for r in candidates} != {r["toi"] for r in metadata}:
        raise ValueError("Metadata and catalog have different TOI keys.")
    if any(r["toidisplay"] != "TOI-" + r["toi"] or not (r["tid"] or "").isdigit() for r in candidates):
        raise ValueError("Invalid candidate display ID or TIC identifier.")
    c = db.cursor()
    c.execute("""SET XACT_ABORT ON;
        IF DB_NAME() <> 'NASA_DB' THROW 51010, 'Expected NASA_DB.', 1;
        IF @@TRANCOUNT = 0 BEGIN TRANSACTION;
        DECLARE @r int;
        EXEC @r=sys.sp_getapplock @Resource='NVIPTessCSVSync',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=15000;
        IF @r < 0 THROW 51011, 'Import busy.', 1;""")
    for temp, records, columns in [("#candidate", candidates, [*COLUMNS, "hostname"]), ("#meta", metadata, META)]:
        layout = ", ".join(name + " nvarchar(max)" for name in columns)
        c.execute("CREATE TABLE " + temp + " (" + layout + ")")
        c.execute("INSERT " + temp + " SELECT * FROM OPENJSON(CAST(? AS nvarchar(max))) WITH (" +
                  layout + ")", json.dumps(records, allow_nan=False))
    conflict = c.execute("""SELECT TOP 1 t.toi FROM dbo.Tess t JOIN #candidate v ON v.toi=t.toi
                            WHERE v.tid<>t.tid OR v.toidisplay<>t.toidisplay""").fetchone()
    if conflict:
        raise ValueError("Existing TOI has a conflicting star or display key.")
    c.execute("INSERT dbo.Tess (" + ",".join(COLUMNS) + ",hostid) SELECT " +
              ",".join("v." + k for k in COLUMNS) + """,h.starid FROM #candidate v
              LEFT JOIN (SELECT hostname,MIN(starid) AS starid FROM dbo.Stars GROUP BY hostname HAVING COUNT(*)=1) h
                ON v.hostname=h.hostname
              WHERE NOT EXISTS (SELECT 1 FROM dbo.Tess t WITH (UPDLOCK,HOLDLOCK) WHERE t.toi=v.toi)""")
    c.execute("""INSERT dbo.tess_metadata(toi,toi_created,rowupdate,release_date)
              SELECT v.toi,v.toi_created,v.rowupdate,v.release_date FROM #meta v
              WHERE NOT EXISTS (SELECT 1 FROM dbo.tess_metadata t WITH (UPDLOCK,HOLDLOCK) WHERE t.toi=v.toi)""")
    c.execute("""UPDATE s SET toi=t.toi FROM dbo.Light_Curve_Signals s JOIN dbo.Tess t
              ON t.toi=s.signal_name AND t.tid=s.star_id
              WHERE s.mission='TESS' AND s.toi IS NULL AND s.kepoi_name IS NULL""")
    matched = c.execute("""SELECT COUNT(*) FROM #candidate v JOIN dbo.Tess t
              ON v.toi=t.toi AND v.tid=t.tid AND v.toidisplay=t.toidisplay
              JOIN dbo.tess_metadata m ON m.toi=t.toi""").fetchval()
    if matched != len(candidates):
        raise ValueError("Post-import validation failed.")
    return matched


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server")
    args = parser.parse_args()
    with closing(connect(args.server, interactive=True)) as db, db:
        print("CSV candidates and metadata verified:", sync(db))
