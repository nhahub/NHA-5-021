"""Bounded MAST collection and incremental Gold production for the private n8n job."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import traceback
import zipfile
import zlib
import gzip
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd

from build_restored_lightcurves import DATA, ROOT, build, raw_curve
from package_lightcurve_gold import package
from restore_lightcurve_archive import Archive, BUCKET, KEPLER, TESS, database, download_products

sys.path.insert(0, str(ROOT))
from AI.transit import transit_image, visual_features
from lightcurve_challenger import evaluate

QUEUE = DATA / "cloud-queue.json"


def product(name):
    if match := KEPLER.fullmatch(name):
        kic = match[1]
        return "Kepler", int(kic), None, name, f"{BUCKET}/kepler/public/lightcurves/{kic[:4]}/{kic}/{name}", None
    if match := TESS.fullmatch(name):
        sector, tic = match[2], match[3]
        prefix = "/".join(tic[i:i+4] for i in range(0, 16, 4))
        return "TESS", int(tic), int(sector), name, f"{BUCKET}/tess/public/tid/s{sector}/{prefix}/{name}", None
    raise ValueError("Unrecognized MAST product")


def batch(number):
    queue = json.loads(QUEUE.read_bytes())
    if not 1 <= number <= len(queue):
        raise ValueError("Batch outside frozen queue")
    stars, rows = set(), []
    for filenames in queue[number - 1]:
        products = list(map(product, filenames))
        keys = {p[:2] for p in products}
        if len(keys) != 1 or stars & keys or len(set(filenames)) != len(filenames):
            raise ValueError("Invalid star or duplicate observation")
        stars.update(keys)
        rows.extend(products)
    if len(stars) != 8 or len(rows) > 96:
        raise ValueError("Invalid batch size")
    return rows


def collect(work, number):
    rows = batch(number)
    cache = work / "fits"
    cache.mkdir(parents=True, exist_ok=True)
    db = database(cache)
    try:
        db.executemany("INSERT OR IGNORE INTO product(mission,star,segment,id,url,bytes) VALUES (?,?,?,?,?,?)", rows)
        state = dict(db.execute("SELECT id,sha256 FROM product"))
        if set(state) != {r[3] for r in rows}:
            raise ValueError("Different batch in cache")
        pending = []
        for row in rows:
            mission, star, _, name, *_ = row
            path = cache / mission / str(star) / (name + ".gz")
            if state[name] and path.exists():
                try:
                    if hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == state[name]:
                        continue
                except (OSError, EOFError, zlib.error):
                    pass
            pending.append(row)
        download_products(Archive(2), cache, db, pending, SimpleNamespace(workers=3, reserve_gib=2, limit=None))
        failures = db.execute("SELECT id,error FROM product WHERE status!='ok'").fetchall()
        if failures:
            raise RuntimeError(f"{len(failures)} products incomplete. First failure {failures[0]}")
        products = pd.read_sql_query("SELECT * FROM product ORDER BY mission,star,id", db)
        products.to_csv(work / "products.csv", index=False, lineterminator="\n")
        return dict(batch=number, verified=len(rows), fetched=len(pending))
    finally:
        db.close()


def gold(work, number):
    cache = work / "fits"
    products = pd.read_csv(work / "products.csv")
    if sorted(products.id) != sorted(r[3] for r in batch(number)):
        raise ValueError("Incomplete product manifest")
    output = work / "gold"
    build(SimpleNamespace(output=output, cache=cache, legacy=False, products=work / "products.csv"))
    signals = pd.read_parquet(output / "signals.parquet")
    outcomes = pd.read_parquet(output / "outcomes.parquet")
    if len(outcomes) != 8 or signals.split_conflict.any() or not signals.split.isin(["train", "validation"]).all():
        raise ValueError("Unexpected cohort or partition")
    card = work / "README.md"
    card.write_text(f"NVIP incremental Gold batch {number}. NASA Kepler and TESS via MAST. "
                    "Standard mission light curves. See validation.json and per-star signals.json. "
                    "Scalers are batch-local. Refit on combined training rows before modelling. "
                    "Validation stars are reserved. No claim of representative prevalence.\n")
    package(output, work / "gold.zip", card)
    # Use the deployed renderer, never reconstruct a chart from interpolated Gold bins.
    charts = []
    for row in signals.itertuples():
        parts = products[products.mission.eq(row.mission) & products.star.eq(row.star_id)]
        curve = raw_curve(cache, parts, row.mission, row.star_id)
        item = dict(signal=row.signal_id, group=row.physical_group, mission=row.mission,
                    split=row.split, label=row.label)
        try:
            image = transit_image(curve.time, curve.flux, curve.quality, curve.segment,
                                  row.period_days, row.epoch, row.duration_hr)
            visual_features(image)
            item["pixels"] = image.tobytes().hex()
        except ValueError as exc:
            item["excluded"] = str(exc)
        charts.append(item)
    (work / "charts.json.gz").write_bytes(gzip.compress(json.dumps(charts).encode(), mtime=0))
    return dict(batch=number, accepted=len(signals), dropped=len(outcomes)-len(signals),
                charts=sum("pixels" in r for r in charts))


FILES = ("gold.zip", "gold.zip.sha256", "products.csv", "charts.json.gz", "candidate.json", "evaluation.json")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(path, number):
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist()) != sorted([*FILES, "receipt.json"]):
            raise ValueError("Unexpected batch contents")
        receipt = json.loads(z.read("receipt.json"))
        if (receipt["number"] != number or receipt["queue"] != digest(QUEUE.read_bytes())
                or receipt["sha256"] != {name: digest(z.read(name)) for name in FILES}):
            raise ValueError("Corrupt or incompatible checkpoint")
        return receipt


def seal(work, number):
    receipt = dict(number=number, queue=digest(QUEUE.read_bytes()),
                   sha256={name: digest((work / name).read_bytes()) for name in FILES})
    path = work.parent / f"batch-{number:03}.zip"
    if path.exists():
        raise FileExistsError(path)
    tmp = path.with_suffix(".partial")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(work / name, name)
        archive.writestr("receipt.json", json.dumps(receipt, indent=2))
    verify(tmp, number)
    tmp.replace(path)
    return dict(batch=number, sha256=digest(path.read_bytes()))


def resume(root):
    numbers = []
    for n, path in enumerate(sorted(root.glob("batch-*.zip")), 1):
        if path.name != f"batch-{n:03}.zip":
            raise ValueError("Checkpoint gap")
        verify(path, n)
        numbers.append(n)
    return len(numbers) + 1


def serve(root):
    if root.resolve().is_relative_to(ROOT):
        raise ValueError("Use an external working directory")
    number = resume(root)
    total = len(json.loads(QUEUE.read_bytes()))
    if number > total:
        print("Queue complete")
        return
    work = root / f"{number:03}"
    steps = [("/collect", lambda: collect(work, number)), ("/gold", lambda: gold(work, number)),
             ("/compare", lambda: evaluate(root, number, total)), ("/seal", lambda: seal(work, number))]

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if not steps or self.path != steps[0][0]:
                self.send_error(409)
                return
            try:
                result = steps[0][1]()
            except Exception:
                traceback.print_exc()
                self.send_error(500)
                return
            steps.pop(0)
            data = json.dumps(result, allow_nan=False).encode()
            print(data.decode(), flush=True)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 8794), Handler) as server:
        (root / "ready").write_text(str(number))
        while steps:
            server.handle_request()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    serve(args.root.resolve())
