"""Freeze a finite, reproducible work queue from an already inventoried MAST archive."""
import argparse
import json
from pathlib import Path
import sqlite3

import pandas as pd

from build_restored_lightcurves import DATA, IDENTIFIERS, attach_identity, physical_stars, targets


def plan(cache, gold):
    cohort = targets()
    ids, _ = physical_stars(cohort, IDENTIFIERS)
    frame = attach_identity(cohort, ids)
    excluded = set(pd.read_parquet(gold / "signals.parquet").physical_group)
    for folder in (DATA / "legacy_sample").iterdir():
        for file in folder.glob("*.parquet"):
            mission, star = file.stem.split("_")
            excluded.update(frame.loc[frame.mission.eq(mission) & frame.star_id.eq(int(star)), "physical_group"])
    with sqlite3.connect((cache / "manifest.sqlite").resolve().as_uri() + "?mode=ro", uri=True) as db:
        if db.execute("SELECT count(*) FROM inventory WHERE status!='done'").fetchone()[0]:
            raise ValueError("Inventory incomplete")
        rows = db.execute("""SELECT mission, star, id, status FROM product ORDER BY mission,star,id""")
        products = {}
        for mission, star, name, status in rows:
            products.setdefault((mission, star), []).append((name, status))
    pools = {}
    # Single signals only. Keep a balanced diagnostic panel from both standard product families.
    single = frame[~frame.physical_group.duplicated(keep=False)]
    for row in single.sort_values("signal_id").sample(frac=1, random_state=42).itertuples():
        if (row.split_conflict or row.split not in ("train", "validation")
                or row.label == "to_score" or row.physical_group in excluded):
            continue
        entries = products.get((row.mission, row.star_id), [])
        if not entries or any(s != "queued" or name.startswith("hlsp_") for name, s in entries):
            continue
        low, high = (10, 18) if row.mission == "Kepler" else (2, 6)
        if low <= len(entries) <= high:
            key = row.mission, row.split, row.label
            pools.setdefault(key, []).append([name for name, _ in entries])
    if len(pools) != 8:
        raise ValueError("Incomplete strata")
    print({str(k): len(v) for k, v in pools.items()})
    return [list(batch) for batch in zip(*(pools[k] for k in sorted(pools)))][:32]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "gold", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(plan(args.cache, args.gold), indent=1) + "\n", encoding="utf8", newline="\n")
