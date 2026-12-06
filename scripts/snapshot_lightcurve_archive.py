"""Export compact, local-only acquisition evidence from one consistent SQLite snapshot."""
import argparse
import json
from pathlib import Path
import sqlite3

import pandas as pd


def snapshot(cache, output):
    db = sqlite3.connect((cache / "manifest.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("BEGIN")
    products = pd.read_sql_query("SELECT * FROM product ORDER BY mission,star,id", db)
    targets = pd.read_sql_query("SELECT * FROM target ORDER BY mission,star", db)
    unfinished = db.execute("SELECT COUNT(*) FROM inventory WHERE status != 'done'").fetchone()[0]
    db.close()
    output.mkdir(parents=True, exist_ok=True)
    verified = products[products.status.eq("ok")]
    counts = products.groupby(["mission", "star"]).size().rename("products")
    successes = verified.groupby(["mission", "star"]).size().rename("verified")
    targets = targets.join(counts, on=["mission", "star"]).join(successes, on=["mission", "star"])
    targets[["products", "verified"]] = targets[["products", "verified"]].fillna(0).astype(int)
    targets["status"] = "in progress"
    targets.loc[targets.products.eq(targets.verified) & targets.products.gt(0), "status"] = "complete"
    targets.loc[targets.products.eq(0), "status"] = "inventory incomplete" if unfinished else "no matching product"
    targets.to_parquet(output / "targets.parquet", index=False, compression="zstd")
    for mission, group in products.groupby("mission"):
        group.to_parquet(output / f"{mission}-products.parquet", index=False, compression="zstd")
    summary = dict(inventory_units_pending=unfinished, products=len(products), verified=len(verified),
                   verified_bytes=int(verified.bytes.sum()), targets=targets.groupby(["mission", "status"]).size().unstack(fill_value=0).to_dict("index"),
                   product_status=products.groupby(["mission", "status"]).size().unstack(fill_value=0).to_dict("index"))
    (output / "snapshot.json").write_bytes((json.dumps(summary, indent=2) + chr(10)).encode("utf8"))
    print(json.dumps(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    snapshot(args.cache, args.output)
