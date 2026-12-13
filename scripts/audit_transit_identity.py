"""Cross-reference public TIC identifiers with MAST. Cache batches outside the repository."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import time

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
URL = "https://mast.stsci.edu/api/v0/invoke"


def fetch(batch, cache):
    key = hashlib.sha256(json.dumps(batch).encode()).hexdigest()
    path = cache / (key + ".json")
    if not path.exists():
        params = {"service": "Mast.Catalogs.Filtered.Tic", "format": "json", "page": 1,
                  "pagesize": 2048, "params": {"columns": "ID,KIC,GAIA",
                  "filters": [{"paramName": "ID", "values": list(map(str, batch))}]}}
        for attempt in range(5):
            try:
                response = requests.post(URL, data={"request": json.dumps(params)}, timeout=(10, 75))
                response.raise_for_status()
                payload = response.json()
                if payload.get("status") != "COMPLETE":
                    raise ValueError("MAST query incomplete")
                found = {int(r["ID"]): r for r in payload["data"]}
                if set(found) - set(batch) or len(payload["data"]) >= params["pagesize"]:
                    raise ValueError("Unexpected or truncated TIC response")
                rows = [(tic, found[tic].get("KIC"), found[tic].get("GAIA"), "found")
                        if tic in found else (tic, None, None, "unmatched") for tic in batch]
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(rows))
                tmp.replace(path)
                break
            except (requests.RequestException, ValueError):
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)
    return json.loads(path.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    rows = pd.read_parquet(ROOT / "data/lightcurves/bronze/targets.parquet", columns=["mission","star_id"])
    ids = sorted(set(map(int, rows.loc[rows.mission == "TESS", "star_id"])))
    batches = [ids[i:i + 256] for i in range(0, len(ids), 256)]
    tmp = args.output.with_suffix(".tmp")
    with ThreadPoolExecutor(2) as pool, tmp.open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["tic", "kic", "gaia", "lookup_status"])
        for result in pool.map(lambda batch: fetch(batch, args.cache), batches):
            writer.writerows(result)
    tmp.replace(args.output)
    print("TIC identifiers checked:",len(ids))
