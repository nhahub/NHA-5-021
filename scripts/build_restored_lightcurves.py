"""Build Gold on disk from complete archive stars, or explicitly from the historical sample."""
import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
from importlib.metadata import version
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

from restore_lightcurve_archive import FFI_ID, KEPLER, QLP_ID, TESS, flux_column
from lightcurve_identity import IDENTIFIERS, attach_identity, physical_stars
from lightcurve_views import VERSION, VIEWS, clean, partitions, views

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/lightcurves"
SCALARS = ["period_days", "duration_hr", "depth_ppm", "catalog_snr", "temperature_k",
           "stellar_radius_solar", "log_g", "magnitude"]


def targets():
    t = pd.read_parquet(DATA / "bronze/targets.parquet")
    assigned = partitions(t)
    t["split"] = t.split_group.map(assigned)
    directory = ROOT / "data/Exoplanet_Data/catalogs"
    tables = []
    for mission, fname, keys, cols in [
        ("Kepler", "Kepler.csv", ["kepid", "kepoi_name"],
         ["koi_model_snr", "koi_steff", "koi_srad", "koi_slogg", "koi_kepmag"]),
        ("TESS", "Tess.csv", ["tid", "toi"], ["st_teff", "st_rad", "st_logg", "st_tmag"])
    ]:
        frame = pd.read_csv(directory / fname, comment="#", usecols=keys + cols)
        names = SCALARS[3:] if mission == "Kepler" else SCALARS[4:]
        frame = frame.rename(columns=dict(zip(keys + cols, ["star_id", "signal_name"] + names)))
        frame["signal_name"] = frame.signal_name.astype(str)
        if mission == "TESS":
            frame["signal_name"] = frame.signal_name.astype(float).map(lambda v: f"{v:.2f}")
        group = t[t.mission.eq(mission)].copy()
        if mission == "TESS":
            group["signal_name"] = group.signal_name.astype(float).map(lambda v: f"{v:.2f}")
        tables.append(group.merge(frame, on=["star_id", "signal_name"], how="left", validate="one_to_one"))
    return pd.concat(tables, ignore_index=True)


def raw_curve(cache, products, mission, star):
    from astropy.io import fits
    parts = []
    for row in products.itertuples():
        path = cache / mission / str(star) / (row.id + ".gz")
        with gzip.open(path, "rb") as f:
            raw = f.read()
        if hashlib.sha256(raw).hexdigest() != row.sha256:
            raise ValueError(f"local FITS hash mismatch for {row.id}")
        with fits.open(io.BytesIO(raw)) as hdus:
            h = hdus[1].header
            tess = mission == "TESS"
            if (h["TIMESYS"] != "TDB" or h["TIMEUNIT"] != "d"
                    or h["BJDREFI"] != (2457000 if tess else 2454833)
                    or h.get("BJDREFF", 0) != 0 or h.get("TIMEZERO", 0) != 0):
                raise ValueError(f"unsupported FITS time origin for {row.id}")
            if hdus[0].header["TICID" if tess else "KEPLERID"] != star:
                raise ValueError(f"target identity mismatch for {row.id}")
            d = hdus[1].data
            parts.append(pd.DataFrame(dict(time=d["TIME"].astype(float), flux=d[flux_column(row.id)].astype(float),
                                           quality=d["QUALITY" if tess else "SAP_QUALITY"].astype(int), segment=row.segment)))
    return pd.concat(parts, ignore_index=True)


PRODUCT_COLUMNS = ["mission", "star", "id", "segment", "sha256", "status", "url"]


def matches_product_target(row):
    """Only the expected MAST basename can name a cached FITS file."""
    if row.mission == "Kepler":
        match = KEPLER.fullmatch(row.id)
        return match is not None and int(match[1]) == row.star and row.segment >= 0
    if row.mission == "TESS":
        if match := TESS.fullmatch(row.id):
            return (int(match[3]), int(match[2])) == (row.star, row.segment)
        if match := FFI_ID.fullmatch(row.id):
            return (int(match[1]), int(match[2])) == (row.star, row.segment)
        if match := QLP_ID.fullmatch(row.id):
            return (int(match[2]), int(match[1])) == (row.star, row.segment)
    return False


def frozen_products(base, training_file=None, expected_digest=None, cohort=None):
    def read(path):
        frame = pd.read_csv(path, dtype={"sha256": str, "star": "Int64", "segment": "Int64"})
        required = PRODUCT_COLUMNS[:-1]  # Older manifests may omit the URL.
        if frame.empty or not set(required).issubset(frame) or frame[required].isna().any().any():
            raise ValueError("Missing verified product fields in frozen manifest")
        if not frame.status.eq("ok").all() or not frame.sha256.str.fullmatch("[0-9a-f]{64}").all():
            raise ValueError("Expected verified product status and FITS SHA-256")
        if not all(isinstance(row.id, str) and matches_product_target(row) for row in frame.itertuples()):
            raise ValueError("Invalid FITS product basename, mission, star or sector")
        return frame

    rows = read(base)
    if training_file is not None:
        extra = read(training_file)
        if cohort is None:
            raise ValueError("The training supplement requires a partitioned Bronze cohort")
        eligible = cohort.loc[
            cohort.mission.eq("TESS") & cohort.label.eq("planet") & cohort.split.eq("train") & ~cohort.split_conflict,
            "star_id",
        ]
        if not (extra.mission.eq("TESS") & extra.star.isin(eligible)).all():
            raise ValueError("Supplement includes a star outside the eligible TESS training cohort")
        if extra.star.isin(rows.loc[rows.mission.eq("TESS"), "star"]).any():
            raise ValueError("Supplement overlaps a star already present in the frozen manifest")
        rows = pd.concat([rows, extra], ignore_index=True)
    if rows.id.duplicated().any():
        raise ValueError("Duplicate FITS product in frozen manifests")
    if cohort is not None:
        known = set(zip(cohort.mission, cohort.star_id))
        if not set(zip(rows.mission, rows.star)).issubset(known):
            raise ValueError("Frozen manifest contains a star absent from Bronze")
    rows = rows.sort_values(["mission", "star", "id"]).reset_index(drop=True)
    if expected_digest is not None:
        if "url" not in rows or rows.url.isna().any():
            raise ValueError("Expected source URLs for the product checksum")
        canonical = rows[PRODUCT_COLUMNS].to_csv(index=False, lineterminator="\n").encode("utf-8")
        if hashlib.sha256(canonical).hexdigest() != expected_digest:
            raise ValueError("Frozen product manifest SHA-256 mismatch")
    return rows


def inputs(legacy, cache, products_file=None, *, training_file=None, expected_digest=None, cohort=None):
    if legacy:
        for mission, seg in [("Kepler", "quarter"), ("TESS", "sector")]:
            for path in sorted((DATA / "legacy_sample" / mission.lower()).glob("*.parquet")):
                star = int(path.stem.split("_")[-1])
                provenance = [{"id": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}]
                yield mission, star, provenance, lambda: pd.read_parquet(path).rename(columns={seg: "segment"})
    else:
        if products_file is None:
            db = sqlite3.connect((cache / "manifest.sqlite").resolve().as_uri() + "?mode=ro", uri=True, timeout=60)
            db.execute("BEGIN")
            if db.execute("SELECT COUNT(*) FROM inventory WHERE status != 'done'").fetchone()[0]:
                raise ValueError("Finish inventory before processing stars")
            rows = pd.read_sql_query("SELECT mission,star,id,segment,sha256,status FROM product ORDER BY mission,star,id", db)
            db.close()
        else:
            rows = frozen_products(products_file, training_file, expected_digest, cohort)
        for (mission, star), group in rows.groupby(["mission", "star"]):
            if group.status.eq("ok").all():
                yield mission, star, group[["id","sha256"]].to_dict("records"), lambda: raw_curve(cache, group, mission, star)


def build(args):
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Store generated arrays outside the checkout")
    output.mkdir(parents=True, exist_ok=True)
    t = targets()
    groups = t.groupby(["mission","star_id"])
    ids, identity = physical_stars(t, IDENTIFIERS)
    products = getattr(args, "products", None)
    cohort = attach_identity(t[["signal_id", "mission", "star_id", "label", "split"]], ids) if products else None
    status, all_rows = [], []
    archive_inputs = inputs(args.legacy, args.cache, products, cohort=cohort,
                            training_file=getattr(args, "training_products", None),
                            expected_digest=getattr(args, "products_sha256", None))
    for mission, star, provenance, read_curve in archive_inputs:
        if (mission, star) not in groups.groups:
            continue
        rows = groups.get_group((mission, star))
        folder = output / "stars" / mission / str(star)
        folder.mkdir(exist_ok=True, parents=True)
        index = folder / "signals.json"
        lineage = hashlib.sha256(json.dumps([VERSION, provenance, rows.to_json()], sort_keys=True).encode()).hexdigest()
        prior = json.loads(index.read_text()) if index.exists() else {}
        if prior.get("lineage") != lineage or any(not (output / r["array"]).exists() for r in prior.get("rows",[]) if "array" in r):
            curve = read_curve()
            try:
                time, flux = clean(curve, rows[["period_days","epoch_lk","duration_days"]].to_numpy())
                skip = None
            except ValueError as e:
                skip = str(e)
            records = []
            for row in rows.itertuples():
                record = dict(signal_id=row.signal_id, mission=mission, star_id=int(star), split=row.split,
                              label=row.label, disposition=row.disposition_raw, epoch=row.epoch_lk, time_system=row.time_system)
                for name in SCALARS:
                    v = getattr(row, name)
                    record[name] = float(v) if pd.notna(v) and np.isfinite(v) else None
                try:
                    if skip:
                        raise ValueError(skip)
                    arrays = views(time, flux, row.period_days, row.epoch_lk, row.duration_days)
                    path = folder / (hashlib.sha256(row.signal_id.encode()).hexdigest()[:20] + ".npz")
                    tmp = path.with_suffix(".tmp.npz")
                    np.savez_compressed(tmp, **arrays)
                    tmp.replace(path)
                    record["array"] = path.relative_to(output).as_posix()
                    for name in VIEWS:
                        record[name + "_coverage"] = float(arrays[name+"_observed"].mean())
                except ValueError as e:
                    record["drop"] = str(e)
                records.append(record)
            prior = dict(lineage=lineage, products=provenance, rows=records)
            tmp = index.with_suffix(".tmp")
            tmp.write_text(json.dumps(prior, allow_nan=False))
            tmp.replace(index)
        origin = "historical" if args.legacy else "Kepler-LC"
        if mission == "TESS" and not args.legacy:
            families = {"TESS-QLP" if x["id"].startswith("hlsp_qlp") else
                        "TESS-FFI" if x["id"].startswith("hlsp_tess-spoc") else "TESS-2min"
                        for x in provenance}
            if len(families)!=1:
                raise ValueError(f"Mixed TESS product families for TIC {star}")
            origin = families.pop()
        for r in prior["rows"]:
            r["product_family"] = origin
            if "array" in r:
                r["array_sha256"] = hashlib.sha256((output / r["array"]).read_bytes()).hexdigest()
        status.extend(prior["rows"])
        all_rows.extend([r for r in prior["rows"] if "array" in r])
    if not all_rows:
        raise ValueError("No signals passed the coverage conditions")
    meta = pd.DataFrame(all_rows)
    if meta.signal_id.duplicated().any() or meta.groupby(["mission","star_id"]).split.nunique().max() != 1:
        raise ValueError("Dataset identity or partition violation")
    meta = attach_identity(meta, ids)
    train = meta[meta.split.eq("train") & meta.label.ne("to_score") & ~meta.split_conflict]
    scaler = {}
    for name in SCALARS:
        values = pd.to_numeric(train[name], errors="coerce").dropna()
        center = float(values.median()) if len(values) else 0.
        scale = float(values.quantile(.75) - values.quantile(.25)) if len(values) else 0.
        scaler[name] = dict(median=center, iqr=scale or 1., train_observations=len(values))
        column = pd.to_numeric(meta[name], errors="coerce")
        meta[name+"_missing"] = column.isna()
        meta[name+"_scaled"] = (column.fillna(center) - center) / (scale or 1.)
    meta.to_parquet(output / "signals.parquet", index=False)
    pd.DataFrame(status).to_parquet(output / "outcomes.parquet", index=False)
    (output/"scalers.json").write_text(json.dumps(scaler, indent=2))
    report = dict(version=VERSION, source="legacy parquet" if args.legacy else "complete MAST stars at build time",
                  accepted=len(meta), evaluated=len(status), stars=len(meta[["mission","star_id"]].drop_duplicates()),
                  cross_split_stars=0, physical_identity=identity, quarantined_signals=int(meta.split_conflict.sum()),
                  scaler_training_signals=len(train), dropped=dict(Counter(r["drop"] for r in status if "drop" in r)),
                  product_families=meta.groupby("product_family").size().to_dict(),
                  mission_labels=meta.groupby(["mission","label"]).size().unstack(fill_value=0).to_dict("index"),
                  partitions=meta.groupby(["split","label"]).size().unstack(fill_value=0).to_dict("index"),
                  mean_observed_bin_fraction={name:meta[name+"_coverage"].mean() for name in VIEWS},
                  libraries={k:version(k) for k in ["numpy","pandas","scipy","scikit-learn","pyarrow"]})
    if not args.legacy:
        report["libraries"]["astropy"] = version("astropy")
    (output/"validation.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cache", type=Path)
    mode.add_argument("--legacy", action="store_true")
    parser.add_argument("--products", type=Path, help="Frozen complete-star product manifest for --cache")
    parser.add_argument("--training-products", type=Path, help="Additional verified products for new TESS training stars")
    parser.add_argument("--products-sha256", help="SHA-256 of the merged, sorted UTF-8 product CSV with LF endings")
    args = parser.parse_args()
    if (args.training_products or args.products_sha256) and not args.products:
        parser.error("--training-products and --products-sha256 require --products")
    if args.products and args.legacy:
        parser.error("--products requires --cache")
    build(args)
