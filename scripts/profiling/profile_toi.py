#!/usr/bin/env python3
"""Profile a TESS TOI table (NASA Exoplanet Archive export).

Companion to profile_koi.py. Produces the facts for the W1 source report:
  - missingness (core fields, all columns, per-row missing patterns)
  - disposition counts, including null labels
  - duplicate identifiers and the star -> TOI one-to-many relationship
  - sanity checks (zero/negative values, unusual radii/periods, error signs,
    very uncertain radii)
  - summary of the rankable candidate subset
  - sample records and version stamps

Usage:
    python scripts/profiling/profile_toi.py path/to/TOI.csv
    python scripts/profiling/profile_toi.py path/to/TOI.csv --out-dir docs/research/fares-ahmed
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

CORE = {
    "toi": "TOI identifier (source_record_id); keep as string",
    "tid": "TESS Input Catalog star ID (star_id)",
    "tfopwg_disp": "TFOPWG disposition code",
    "pl_orbper": "orbital period [days]",
    "pl_rade": "planet radius [Earth radii]",
    "st_teff": "stellar effective temperature [K]",
    "st_rad": "stellar radius [Solar radii]",
    "pl_insol": "insolation flux [Earth flux]",
    "pl_eqt": "equilibrium temperature [K]",
    "pl_trandep": "transit depth",
    "st_dist": "stellar distance",
    "sectors": "observed TESS sectors",
}

# Numeric core fields used for "complete data" checks.
NUMERIC_CORE = ["pl_orbper", "pl_rade", "st_teff", "st_rad"]
POSITIVE_ONLY = ["pl_orbper", "pl_rade", "st_teff", "st_rad", "pl_insol"]
VERSION_COLS = ["toi_created", "rowupdate", "release_date"]

# PROPOSED mapping only. Verify the code meanings against the archive's
# column definition for tfopwg_disp before using it in Silver.
PROPOSED_STATUS = {
    "PC": "candidate",
    "APC": "ambiguous-candidate",
    "CP": "confirmed-planet",
    "KP": "known-planet",
    "FP": "false-positive",
    "FA": "false-alarm",
}


def load(path: Path) -> pd.DataFrame:
    # Keep TOI numbers as strings so 101.10 and 101.1 can never collide.
    df = pd.read_csv(path, comment="#", low_memory=False,
                     dtype={"toi": str, "toidisplay": str})
    return df.replace(r"^\s*$", pd.NA, regex=True)


def missingness(df: pd.DataFrame, cols=None) -> pd.DataFrame:
    cols = list(cols) if cols is not None else list(df.columns)
    out = pd.DataFrame({
        "null_count": df[cols].isna().sum(),
        "null_pct": (df[cols].isna().mean() * 100).round(2),
    })
    return out.sort_values("null_pct", ascending=False)


def num(df, col):
    return pd.to_numeric(df[col], errors="coerce")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("csv", type=Path, nargs="?",
                    default=Path(__file__).resolve().parents[2] / "data/Exoplanet_Data/catalogs/Tess.csv",
                    help="TOI CSV file")
    ap.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parents[2] / "data/Exoplanet_Data/profiles", help="where to write outputs")
    ap.add_argument("--max-radius", type=float, default=25.0, help="flag radii above this (Earth radii)")
    ap.add_argument("--max-period", type=float, default=1000.0, help="flag periods above this (days)")
    ap.add_argument("--rank-codes", default="PC,APC",
                    help="comma-separated tfopwg_disp codes treated as rankable candidates")
    args = ap.parse_args()

    df = load(args.csv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rank_codes = [c.strip() for c in args.rank_codes.split(",") if c.strip()]
    lines = []

    def section(title):
        lines.append(f"\n## {title}\n")

    lines.append("# TOI table profile")
    lines.append(f"\n- File: `{args.csv}`")
    lines.append(f"- Rows: {len(df):,}")
    lines.append(f"- Columns: {df.shape[1]}")

    # --- Core columns present? ---
    present = [c for c in CORE if c in df.columns]
    absent = [c for c in CORE if c not in df.columns]
    section("Core columns found")
    lines.append(f"- Present: {', '.join(present) or 'none'}")
    lines.append(f"- **Missing from file:** {', '.join(absent) or 'none'}")

    # --- Version stamps ---
    section("Version / update stamps")
    for c in VERSION_COLS:
        if c in df.columns:
            s = df[c].dropna().astype(str)
            lines.append(f"- `{c}`: min {s.min() if len(s) else 'n/a'}, max {s.max() if len(s) else 'n/a'}, "
                         f"distinct {s.nunique()}")
        else:
            lines.append(f"- `{c}`: not in file")

    # --- Missingness ---
    if present:
        section("Missingness: core fields")
        core_miss = missingness(df, present)
        core_miss.insert(0, "meaning", [CORE[c] for c in core_miss.index])
        lines.append(core_miss.to_markdown())

    all_miss = missingness(df)
    all_miss.to_csv(args.out_dir / "toi_missingness_all_columns.csv")
    empty_cols = all_miss.index[all_miss["null_pct"] == 100].tolist()
    section(f"Columns that are 100% null ({len(empty_cols)})")
    lines.append(", ".join(empty_cols) if empty_cols else "none")

    # Missing patterns across the numeric core fields.
    num_core = [c for c in NUMERIC_CORE if c in df.columns]
    if num_core:
        section("Missing-field patterns (numeric core fields)")
        miss = df[num_core].isna()
        pattern = miss.apply(lambda r: ", ".join(c for c in num_core if r[c]) or "none", axis=1)
        lines.append(f"- Rows with all of {num_core} missing: {int(miss.all(axis=1).sum())}")
        lines.append(f"- Rows with any missing: {int(miss.any(axis=1).sum())}\n")
        lines.append(pattern.value_counts().rename("rows").rename_axis("missing fields").to_markdown())

    # --- Dispositions ---
    section("Dispositions")
    disp = None
    if "tfopwg_disp" in df.columns:
        disp = df["tfopwg_disp"].fillna("NULL")
        counts = disp.value_counts().rename("count").to_frame()
        counts["proposed_platform_status (VERIFY)"] = [PROPOSED_STATUS.get(c, "unmapped / null label") for c in counts.index]
        lines.append(counts.to_markdown())
        unknown = sorted(set(disp.unique()) - set(PROPOSED_STATUS) - {"NULL"})
        lines.append(f"\n- Codes not in the proposed mapping: {unknown or 'none'}")
        null_rows = df[df["tfopwg_disp"].isna()]
        if len(null_rows):
            keep = [c for c in ["toi", "tid", "pl_orbper", "pl_rade", "st_teff"] if c in null_rows.columns]
            lines.append("\n**Rows with a null disposition (null-label test cases):**\n")
            lines.append(null_rows[keep].to_markdown(index=False, disable_numparse=True))

    # --- Duplicates ---
    section("Duplicates")
    if "toi" in df.columns:
        lines.append(f"- Duplicate `toi` values: {int(df['toi'].duplicated().sum())}")
        dups = df[df["toi"].duplicated(keep=False)]
        if len(dups):
            dups.sort_values("toi").to_csv(args.out_dir / "toi_duplicate_ids.csv", index=False)
            lines.append("  (written to toi_duplicate_ids.csv)")
    lines.append(f"- Fully identical rows: {int(df.duplicated().sum())}")

    # --- One-to-many ---
    section("Star to TOI relationship (one-to-many)")
    if "tid" in df.columns:
        per_star = df.groupby("tid").size()
        lines.append(f"- Distinct stars: {per_star.shape[0]:,}")
        lines.append(f"- Stars with more than one TOI: {(per_star > 1).sum():,}")
        lines.append(f"- Max TOIs on one star: {per_star.max()}\n")
        lines.append(per_star.value_counts().sort_index().rename("n_stars").rename_axis("tois_per_star").to_markdown())
        if "tfopwg_disp" in df.columns:
            mixed = (df.groupby("tid")["tfopwg_disp"].nunique() > 1).sum()
            lines.append(f"\n- Stars whose TOIs have different dispositions: {mixed:,}")

    # --- Sanity checks ---
    section("Sanity checks")
    for col in POSITIVE_ONLY:
        if col in df.columns:
            s = num(df, col)
            lines.append(f"- `{col}`: zero={int((s == 0).sum())}, negative={int((s < 0).sum())}")
    if "pl_rade" in df.columns:
        s = num(df, "pl_rade")
        lines.append(f"- `pl_rade` > {args.max_radius}: {int((s > args.max_radius).sum())}; range {s.min()} to {s.max()}")
    if "pl_orbper" in df.columns:
        s = num(df, "pl_orbper")
        lines.append(f"- `pl_orbper` > {args.max_period}: {int((s > args.max_period).sum())}; range {s.min()} to {s.max()}")
    for base in ("pl_orbper", "pl_rade", "st_teff", "st_rad"):
        e1, e2 = f"{base}err1", f"{base}err2"
        if e1 in df.columns and e2 in df.columns:
            u, l = num(df, e1), num(df, e2)
            lines.append(f"- `{base}` errors: err1<0 in {int((u < 0).sum())} rows, err2>0 in {int((l > 0).sum())} rows "
                         "(expected 0 and 0 if err1 upper / err2 lower)")
    if {"pl_rade", "pl_radeerr1", "pl_radeerr2"} <= set(df.columns):
        rel = (num(df, "pl_radeerr1") - num(df, "pl_radeerr2")) / 2 / num(df, "pl_rade")
        lines.append(f"- Rows where radius relative error > 100%: {int((rel > 1).sum())}")

    # Disposition vs outlier flags.
    if disp is not None:
        if "pl_rade" in df.columns:
            lines.append(f"\n**Disposition vs radius > {args.max_radius}**\n")
            lines.append(pd.crosstab(disp, num(df, "pl_rade") > args.max_radius).to_markdown())
        if "pl_orbper" in df.columns:
            lines.append(f"\n**Disposition vs period > {args.max_period}**\n")
            lines.append(pd.crosstab(disp, num(df, "pl_orbper") > args.max_period).to_markdown())
        lines.append("\n(In these tables, `False` includes rows where the value is null.)")

    # --- Rankable candidate subset ---
    section(f"Rankable candidate subset (codes: {', '.join(rank_codes)})")
    if "tfopwg_disp" in df.columns and num_core:
        cand = df[df["tfopwg_disp"].isin(rank_codes)]
        lines.append(f"- Candidates: {len(cand):,} ({cand['tfopwg_disp'].value_counts().to_dict()})")
        miss_core = int(cand[num_core].isna().any(axis=1).sum())
        lines.append(f"- Missing any of {num_core}: {miss_core}")
        rad_flag = int((num(cand, "pl_rade") > args.max_radius).sum()) if "pl_rade" in cand else 0
        per_flag = int((num(cand, "pl_orbper") > args.max_period).sum()) if "pl_orbper" in cand else 0
        lines.append(f"- Radius > {args.max_radius}: {rad_flag}")
        lines.append(f"- Period > {args.max_period}: {per_flag}")
        clean = cand.dropna(subset=num_core)
        if "pl_rade" in clean:
            clean = clean[num(clean, "pl_rade") <= args.max_radius]
        if "pl_orbper" in clean:
            clean = clean[num(clean, "pl_orbper") <= args.max_period]
        pct = 100 * len(clean) / len(cand) if len(cand) else 0
        lines.append(f"- **Complete and unflagged: {len(clean):,} ({pct:.1f}%)**")

    # --- Sample records ---
    section("Sample records (complete core data, one per disposition code)")
    if "tfopwg_disp" in df.columns and num_core:
        complete = df.dropna(subset=num_core + ["tfopwg_disp"])
        show = [c for c in ["toi", "tid", "tfopwg_disp", *num_core] if c in df.columns]
        lines.append(complete.groupby("tfopwg_disp").head(1)[show].to_markdown(index=False, disable_numparse=True))
        miss_rows = df[df[num_core].isna().any(axis=1)].head(3)
        if len(miss_rows):
            lines.append("\n**Missing-data examples:**\n")
            lines.append(miss_rows[show].to_markdown(index=False, disable_numparse=True))

    report = "\n".join(lines)
    (args.out_dir / "toi_profile_report.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWrote: {args.out_dir / 'toi_profile_report.md'}")
    print(f"Wrote: {args.out_dir / 'toi_missingness_all_columns.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
