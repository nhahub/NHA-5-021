"""Inventory and restore mission products from MAST. All payloads stay outside Git."""
import argparse
import concurrent.futures as cf
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import threading
import time
from urllib.parse import quote
import xml.etree.ElementTree as ET

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
BUCKET = "https://s3.amazonaws.com/stpubdata"
SECTORS = "https://archive.stsci.edu/missions/tess/download_scripts/sector/"
TESS = re.compile(r"\b(tess\d+-s(\d{4})-(\d{16})-\d+-s_lc\.fits)\b")
KEPLER = re.compile(r"kplr(\d{9})-\d+_llc\.fits")
LOCAL = threading.local()


class Archive:
    def __init__(self, rate):
        self.interval = 1 / rate
        self.lock = threading.Lock()
        self.next_call = 0.0

    def get(self, url, params=None, verify_object=False):
        if not hasattr(LOCAL, "http"):
            LOCAL.http = requests.Session()
            LOCAL.http.headers["User-Agent"] = "NVIP-lightcurves-restoration/1"
        for attempt in range(5):
            with self.lock:
                now = time.monotonic()
                delay = max(0, self.next_call - now)
                self.next_call = now + delay + self.interval
            time.sleep(delay)
            try:
                resp = LOCAL.http.get(url, params=params, timeout=(12, 75))
                resp.raise_for_status()
                data = resp.content
                if verify_object:
                    etag = resp.headers.get("ETag", "").strip('"')
                    if re.fullmatch(r"[a-fA-F0-9]{32}", etag):
                        if hashlib.md5(data, usedforsecurity=False).hexdigest() != etag.lower():
                            raise ValueError("Archive object digest mismatch")
                        return data, True
                    return data, False
                return data
            except requests.RequestException as exc:
                response = exc.response
                if attempt == 4 or (response is not None and response.status_code < 500
                                     and response.status_code not in {408, 429}):
                    raise
                retry = response.headers.get("Retry-After", "") if response is not None else ""
                time.sleep(max(2 ** attempt, int(retry) if retry.isdigit() else 0))


def discover(archive, mission, unit, stars):
    rows = []
    if mission == "TESS":
        payload = archive.get(f"{SECTORS}tesscurl_sector_{unit}_lc.sh").decode()
        matches = set(TESS.findall(payload))
        if not matches:
            raise ValueError("Sector inventory contains no recognized SPOC filenames")
        for filename, sector, tic in sorted(matches):
            if int(sector) != unit:
                raise ValueError("Unexpected sector in inventory")
            if int(tic) in stars:
                prefix = "/".join(tic[i:i + 4] for i in range(0, 16, 4))
                url = f"{BUCKET}/tess/public/tid/s{sector}/{prefix}/{filename}"
                rows.append((mission, int(tic), unit, filename, url, None))
    else:
        kic = f"{unit:09d}"
        params = {"list-type": "2", "prefix": f"kepler/public/lightcurves/{kic[:4]}/{kic}/"}
        while True:
            xml = ET.fromstring(archive.get(BUCKET, params))
            for obj in xml.findall("{*}Contents"):
                key = obj.findtext("{*}Key")
                filename = key.split("/")[-1]
                m = KEPLER.fullmatch(filename)
                if m and int(m[1]) == unit:
                    rows.append((mission, unit, None, filename, f"{BUCKET}/{quote(key)}",
                                 int(obj.findtext("{*}Size"))))
            token = xml.findtext("{*}NextContinuationToken")
            if not token:
                break
            params["continuation-token"] = token
    return rows


FFI_ROOT = "https://archive.stsci.edu/hlsps/"
FFI_ID = re.compile(r"hlsp_tess-spoc_tess_phot_(\d{16})-s(\d{4})_tess_v\d+_lc\.fits")


QLP_ID = re.compile(r"hlsp_qlp_tess_ffi_s(\d{4})-(\d{16})_tess_v\d+_llc\.fits")


def flux_column(name):
    return "SAP_FLUX" if QLP_ID.fullmatch(name) else "PDCSAP_FLUX"


def ffi_products(observations, targets, qlp=False):
    """Accept only the requested TIC light curves and their exact MAST paths."""
    def revision(product):
        return int(product.rsplit("_v",1)[1].split("_",1)[0])

    rows = {}
    for row in observations:
        uri = str(row["dataURL"])
        name = uri.rsplit("/",1)[-1]
        matched = (QLP_ID if qlp else FFI_ID).fullmatch(name)
        if not matched:
            continue
        tic,sector = matched.groups()[::-1] if qlp else matched.groups()
        base = f"qlp/s{sector}/" if qlp else f"tess-spoc/s{sector}/target/"
        path = base + "/".join(tic[i:i+4] for i in range(0,16,4)) + "/" + name
        if (int(tic) not in targets or int(row["target_name"]) != int(tic)
                or uri != "mast:HLSP/" + path):
            raise ValueError("Unexpected full-frame product identity or path")
        key=(tic,sector)
        if key not in rows or revision(rows[key][3]) < revision(name):
            rows[key] = ("TESS",int(tic),int(sector),name,FFI_ROOT+path,None)
    return list(rows.values())


def inventory_ffi(db, rate, qlp=False):
    from astroquery.mast import Observations
    if not db.execute("SELECT 1 FROM inventory WHERE mission='TESS'").fetchone():
        raise ValueError("Run the standard inventory first")
    if db.execute("SELECT 1 FROM inventory WHERE mission='TESS' AND status!='done'").fetchone():
        raise ValueError("Complete the two-minute inventory before considering alternate cadences")
    if qlp and db.execute("SELECT 1 FROM inventory WHERE mission='TESS-FFI' AND status!='done'").fetchone():
        raise ValueError("Finish full-frame SPOC inventory before QLP")
    family = "TESS-QLP" if qlp else "TESS-FFI"
    db.execute("""INSERT OR IGNORE INTO inventory
        SELECT ?,star,'queued',NULL FROM target WHERE mission='TESS'
        AND star NOT IN (SELECT star FROM product WHERE mission='TESS')""",(family,))
    db.commit()
    ids = [r[0] for r in db.execute("SELECT unit FROM inventory WHERE mission=? AND status!='done' ORDER BY unit",(family,))]
    for offset in range(0,len(ids),30):
        batch=ids[offset:offset+30]
        for attempt in range(4):
            time.sleep(max(1/rate,2**attempt))
            try:
                hits=Observations.query_criteria(provenance_name="QLP" if qlp else "TESS-SPOC",target_name=[str(n) for n in batch])
                rows=ffi_products(hits,set(batch),qlp)
                break
            except (OSError,ValueError,requests.RequestException) as exc:
                if attempt==3:
                    db.executemany("UPDATE inventory SET status='failed',error=? WHERE mission=? AND unit=?",
                                   [(str(exc),family,n) for n in batch])
                    db.commit()
                    raise
        db.executemany("INSERT OR IGNORE INTO product(mission,star,segment,id,url,bytes) VALUES (?,?,?,?,?,?)",rows)
        db.executemany("UPDATE inventory SET status='done',error=NULL WHERE mission=? AND unit=?",
                       [(family,n) for n in batch])
        db.commit()


def retrieve(archive, cache, row):
    from astropy.io import fits
    mission, star, segment, product, url, expected = row
    raw, object_verified = archive.get(url, verify_object=True)
    if expected and len(raw) != expected:
        raise ValueError("Archive content length mismatch")
    if not raw.startswith(b"SIMPLE  ") or len(raw) % 2880:
        raise ValueError("Invalid FITS framing")
    with fits.open(io.BytesIO(raw), memmap=False) as hdus:
        header = hdus[0].header
        tess = mission == "TESS"
        if header["TICID" if tess else "KEPLERID"] != star:
            raise ValueError("FITS target mismatch")
        actual = header["SECTOR" if tess else "QUARTER"]
        if segment is not None and segment != actual:
            raise ValueError("FITS sector mismatch")
        if flux_column(product) not in hdus[1].columns.names:
            raise ValueError("Missing "+flux_column(product))
        hdus.verify("exception")
        header_warning = any(hdu.verify_checksum() == 0 or hdu.verify_datasum() == 0 for hdu in hdus)
        if header_warning and not object_verified:
            from astroquery.mast import Observations
            uri = ("mast:TESS/product/" + product if tess else
                   "mast:Kepler/url/missions/kepler/lightcurves/" + url.split("lightcurves/")[1])
            if url.startswith(FFI_ROOT):
                uri = "mast:HLSP/" + url.removeprefix(FFI_ROOT)
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                copy = Path(tmp) / product
                status, message, _ = Observations.download_file(uri, local_path=str(copy), cache=False)
                if status != "COMPLETE" or copy.read_bytes() != raw:
                    raise ValueError(f"Independent MAST copy did not verify: {message}")
    path = cache / mission / str(star) / (product + ".gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    with part.open("wb") as out:
        out.write(gzip.compress(raw, compresslevel=1, mtime=0))
    os.replace(part, path)
    return actual, hashlib.sha256(raw).hexdigest(), len(raw), int(header_warning)


def database(cache):
    db = sqlite3.connect(cache / "manifest.sqlite", timeout=60)
    # Gold builders read a consistent snapshot while the archive records completed files.
    if db.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower() != "wal":
        db.close()
        raise RuntimeError("The local archive volume must support SQLite write-ahead logging")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS target(mission TEXT,star INTEGER, PRIMARY KEY(mission,star));
    CREATE TABLE IF NOT EXISTS inventory(mission TEXT,unit INTEGER,status TEXT,error TEXT,
      PRIMARY KEY(mission,unit));
    CREATE TABLE IF NOT EXISTS product(mission TEXT,star INTEGER,segment INTEGER,id TEXT PRIMARY KEY,
      url TEXT,bytes INTEGER,status TEXT DEFAULT 'queued',sha256 TEXT,error TEXT);
    """)
    if "header_warning" not in {r[1] for r in db.execute("PRAGMA table_info(product)")}:
        db.execute("ALTER TABLE product ADD COLUMN header_warning INTEGER")
    return db


def training_candidates(targets, queue_path):
    """Only fetch positive TESS training stars approved by the cross-match audit."""
    from lightcurve_views import partitions
    queue = pd.read_csv(queue_path)
    if list(queue) != ["mission", "star_id"] or queue.duplicated().any() or queue.empty:
        raise ValueError("Expected the audited training acquisition queue")
    groups = targets.split_group.map(partitions(targets))
    eligible = targets[(targets.mission == "TESS") & targets.label.eq("planet") & groups.eq("train")]
    allowed = set(eligible[["mission", "star_id"]].itertuples(index=False, name=None))
    requested = set(queue.itertuples(index=False, name=None))
    if not requested <= allowed:
        raise ValueError("The queue contains a target outside positive TESS training stars")
    return requested


def run(args):
    cache = args.cache.resolve()
    if cache.is_relative_to(ROOT):
        raise ValueError("Place the raw cache outside the checkout")
    cache.mkdir(parents=True, exist_ok=True)
    db = database(cache)
    t = pd.read_parquet(ROOT / "data/lightcurves/bronze/targets.parquet")
    queue = getattr(args, "training_queue", None)
    if queue is not None and args.mode != "fetch":
        raise ValueError("Use --training-queue with --mode fetch")
    selected = training_candidates(t, queue) if queue is not None else None
    stars = set(t.loc[t.mission == "TESS", "star_id"])
    db.executemany("INSERT OR IGNORE INTO target VALUES (?,?)",
                   t[["mission", "star_id"]].drop_duplicates().itertuples(index=False, name=None))
    db.commit()
    archive = Archive(args.rate)
    if args.mode in {"inventory", "all"}:
        html = archive.get(SECTORS).decode()
        sectors = sorted({int(x) for x in re.findall(r'href="tesscurl_sector_(\d+)_lc\.sh"', html)})
        if not sectors:
            raise ValueError("No TESS sector indexes found")
        units = [("TESS", n) for n in sectors]
        units.extend(("Kepler", int(n)) for n in sorted(t.loc[t.mission == "Kepler", "star_id"].unique()))
        db.executemany("INSERT OR IGNORE INTO inventory VALUES (?,?,'queued',NULL)", units)
        db.commit()
        pending = db.execute("SELECT mission,unit FROM inventory WHERE mission IN ('Kepler','TESS') AND status!='done' ORDER BY rowid").fetchall()
        def collect(item):
            return discover(archive, *item, stars)
        for item, rows, error in jobs(collect, pending, args):
            if rows is not None:
                db.executemany("INSERT OR IGNORE INTO product(mission,star,segment,id,url,bytes) VALUES (?,?,?,?,?,?)", rows)
            db.execute("UPDATE inventory SET status=?,error=? WHERE mission=? AND unit=?",
                       ("failed" if error else "done", error, *item))
            db.commit()
    if args.mode in {"ffi","all","qlp"}:
        inventory_ffi(db, args.rate)
    if args.mode in {"qlp","all"}:
        inventory_ffi(db,args.rate,qlp=True)
    if args.mode in {"fetch", "all", "ffi", "qlp"}:
        pending = db.execute("SELECT mission,star,segment,id,url,bytes FROM product WHERE status!='ok' ORDER BY star,id").fetchall()
        if selected is not None:
            pending = [row for row in pending if (row[0], row[1]) in selected]
            from collections import Counter
            missing = Counter((row[0], row[1]) for row in pending)
            pending.sort(key=lambda row: (missing[row[0], row[1]], row[1], row[3]))
            print(f"Selected {len(missing)} positive TESS training stars with {len(pending)} pending products", flush=True)
        if args.mode in {"ffi","qlp"}:
            prefix = "hlsp_tess-spoc" if args.mode=="ffi" else "hlsp_qlp"
            pending = [row for row in pending if row[3].startswith(prefix)]
        download_products(archive, cache, db, pending, args)
    print("Inventory", db.execute("SELECT status,count(*) FROM inventory GROUP BY status").fetchall())
    print("Products", db.execute("SELECT status,count(*),sum(bytes) FROM product GROUP BY status").fetchall())


def download_products(archive, cache, db, pending, args):
    """Fetch planned products with the same archive verification and status updates."""
    def fetch(row):
        if shutil.disk_usage(cache).free < args.reserve_gib * 2**30:
            raise OSError("Disk reserve reached; resume on a larger volume")
        return retrieve(archive, cache, row)
    for row, result, error in jobs(fetch, pending, args):
        if error:
            db.execute("UPDATE product SET status='failed',error=? WHERE id=?", (error, row[3]))
        else:
            db.execute("UPDATE product SET segment=?,sha256=?,bytes=?,header_warning=?,status='ok',error=NULL WHERE id=?", (*result, row[3]))
        db.commit()
        if error and "Disk reserve reached" in error:
            raise OSError(error)


def jobs(function, items, args):
    items = iter(items[:args.limit] if args.limit else items)
    with cf.ThreadPoolExecutor(args.workers) as pool:
        active = {}
        def submit():
            item = next(items, None)
            if item is not None:
                active[pool.submit(function, item)] = item
        for _ in range(args.workers):
            submit()
        while active:
            done, _ = cf.wait(active, return_when=cf.FIRST_COMPLETED)
            for future in done:
                item = active.pop(future)
                try:
                    result = future.result()
                    error = None
                except (requests.RequestException, ValueError, OSError, KeyError, ET.ParseError) as exc:
                    result, error = None, f"{type(exc).__name__}: {exc}"
                yield item, result, error
                submit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--mode", choices=["all", "inventory", "fetch", "ffi", "qlp"], default="all")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--rate", type=float, default=4)
    parser.add_argument("--reserve-gib", type=int, default=12)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--training-queue", type=Path, help="Training-only CSV from the frozen identity and coverage audit")
    run(parser.parse_args())
