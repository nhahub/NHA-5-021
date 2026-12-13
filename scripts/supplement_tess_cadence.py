"""Plan and fetch a bounded TESS training supplement for underrepresented cadence groups."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3

import pandas as pd

from build_restored_lightcurves import ROOT, targets
from lightcurve_identity import IDENTIFIERS, attach_identity, physical_stars
from restore_lightcurve_archive import (
    Archive, FFI_ID, QLP_ID, TESS, database, download_products,
)

SEED = 41
MAX_PRODUCTS = 40
NEEDED = {("TESS-QLP", "planet"): 2, ("TESS-2min", "not_planet"): 24}


def family(product_id):
    for pattern, name in [(TESS, "TESS-2min"), (FFI_ID, "TESS-FFI"), (QLP_ID, "TESS-QLP")]:
        if pattern.fullmatch(product_id):
            return name
    raise ValueError(f"Unexpected TESS product type for {product_id}")


def training_stars():
    bronze = targets()
    mapping, _ = physical_stars(bronze, IDENTIFIERS)
    rows = attach_identity(bronze, mapping)
    rows = rows[rows.mission.eq("TESS") & rows.split.eq("train") & ~rows.split_conflict]
    stars = {}
    for star, signals in rows[rows.label.isin(["planet", "not_planet"])].groupby("star_id"):
        if signals.label.nunique() == 1:
            stars[int(star)] = (str(signals.label.iloc[0]), str(signals.physical_group.iloc[0]))
    return stars


def inventory(db, stars):
    products = pd.read_sql_query(
        "SELECT mission,star,segment,id,url,bytes,status FROM product WHERE mission='TESS' ORDER BY star,id", db
    )
    info = {}
    for star, rows in products[products.star.isin(stars)].groupby("star", sort=False):
        sources = {family(product_id) for product_id in rows.id}
        if len(sources) != 1:
            raise ValueError(f"TESS star {star} mixes product collections")
        label, group = stars[int(star)]
        info[int(star)] = (label, group, sources.pop(), rows)
    return info


def make_selection(entries):
    chosen = []
    used_groups = set()
    budget = MAX_PRODUCTS
    missing_by_group = Counter()
    for selection, limit in NEEDED.items():
        options = []
        for star, (label, group, source, rows) in entries.items():
            if (source, label) != selection:
                continue
            pending = sorted(rows.id[rows.status.ne("ok")])
            if pending:
                missing_by_group[selection] += 1
                tie = hashlib.sha256(f"{SEED}:{star}".encode()).hexdigest()
                options.append((len(pending), tie, star, group, pending))
        count = 0
        for size, _, star, group, pending in sorted(options):
            if count == limit or size > budget:
                break
            if group in used_groups:
                continue
            chosen.append({
                "star_id": star, "label": selection[1], "physical_group": group,
                "product_family": selection[0], "products": pending,
            })
            used_groups.add(group)
            budget -= size
            count += 1
    return {
        "mission": "TESS", "split": "train", "seed": SEED,
        "product_limit": MAX_PRODUCTS, "selected_products": MAX_PRODUCTS - budget,
        "pending_eligible_stars": {
            "|".join(key): missing_by_group[key] for key in NEEDED
        },
        "stars": chosen,
    }


def validate_plan(plan, entries):
    if (plan["mission"], plan["split"], plan["product_limit"]) != ("TESS", "train", MAX_PRODUCTS):
        raise ValueError("Expected a bounded TESS training plan")
    groups = set()
    selected = Counter()
    pending = []
    product_count = 0
    for row in plan["stars"]:
        star = row["star_id"]
        if star not in entries:
            raise ValueError("The plan contains a target outside audited training stars")
        label, group, source, products = entries[star]
        key = (source, label)
        if group in groups or (row["label"],row["physical_group"],row["product_family"]) != (label,group,source):
            raise ValueError("Selected target identity or label changed")
        selected[key] += 1
        if key not in NEEDED or selected[key] > NEEDED[key]:
            raise ValueError("Unexpected cadence or label selection")
        groups.add(group)
        requested = row["products"]
        if not requested or len(requested) != len(set(requested)) or not set(requested).issubset(products.id):
            raise ValueError("Unexpected product membership")
        product_count += len(requested)
        remaining = products[products.status.ne("ok")]
        if not set(remaining.id).issubset(requested):
            raise ValueError("The plan must complete every selected star")
        for product in remaining.itertuples(index=False):
            segment = None if pd.isna(product.segment) else int(product.segment)
            size = None if pd.isna(product.bytes) else int(product.bytes)
            pending.append((product.mission, int(product.star), segment, product.id, product.url, size))
    if product_count != plan["selected_products"] or not 0 < product_count <= MAX_PRODUCTS:
        raise ValueError("Invalid product budget")
    return pending


def run(args):
    cache = args.cache.resolve()
    if cache.is_relative_to(ROOT) or not (cache / "manifest.sqlite").is_file():
        raise ValueError("Use the existing archive directory outside the checkout")
    stars = training_stars()
    if args.fetch:
        plan_bytes = args.plan.read_bytes()
        actual_hash = hashlib.sha256(plan_bytes).hexdigest()
        if not args.sha256 or args.sha256 != actual_hash:
            raise ValueError("The frozen acquisition plan checksum must match")
        plan = json.loads(plan_bytes)
        with database(cache) as db:
            pending = validate_plan(plan, inventory(db, stars))
            print(f"Fetching {len(pending)} pending products from {len(plan['stars'])} planned training stars.", flush=True)
            download_products(Archive(args.rate), cache, db, pending, args)
            remaining = validate_plan(plan, inventory(db, stars))
            print(f"{len(remaining)} planned products still pending.", flush=True)
            if remaining:
                raise SystemExit(1)
    else:
        with sqlite3.connect((cache / "manifest.sqlite").resolve().as_uri() + "?mode=ro", uri=True) as db:
            db.execute("PRAGMA query_only=ON")
            plan = make_selection(inventory(db, stars))
        args.plan.write_bytes((json.dumps(plan, indent=2) + "\n").encode("utf-8"))
        print("Plan SHA-256", hashlib.sha256(args.plan.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--sha256")
    parser.add_argument("--rate", type=float, default=2)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--reserve-gib", type=int, default=12)
    parser.set_defaults(limit=None)
    run(parser.parse_args())
