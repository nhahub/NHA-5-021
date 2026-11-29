#!/usr/bin/env python3
"""Profile a Kepler KOI cumulative table (NASA Exoplanet Archive export).

Produces the facts needed for the W1 source report:
  - missingness summary (core fields and all columns)
  - disposition counts and cross-tab
  - duplicate identifiers
  - one-to-many star -> KOI relationship
  - sanity checks for unusual periods/radii and suspicious zeros

Usage:
    python scripts/profiling/profile_koi.py path/to/koi.csv
    python scripts/profiling/profile_koi.py path/to/koi.csv --out-dir docs/research/fares-ahmed
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

# Core fields mapped to the proposed Silver schema, with the unit
# each one should be documented with (verify against the archive docs).
CORE = {
    "kepoi_name": "KOI identifier (source_record_id)",
    "kepid": "Kepler Input Catalog star ID (star_id)",
    "koi_disposition": "archive disposition",
    "koi_pdisposition": "pipeline disposition",
    "koi_period": "orbital period [days]",
    "koi_prad": "candidate radius [Earth radii]",
    "koi_steff": "stellar effective temperature [K]",
    "koi_srad": "stellar radius [Solar radii]",
    "koi_insol": "insolation flux [Earth flux]",
    "koi_teq": "equilibrium temperature [K]",
    "koi_model_snr": "transit model SNR",
    "koi_num_transits": "number of transits",
    "koi_score": "Kepler vetting score (not ML confidence)",
}

# Numeric fields where 0 or negative values are physically suspicious.
POSITIVE_ONLY = ["koi_period", "koi_prad", "koi_steff", "koi_srad", "koi_insol"]


def load(path: Path) -> pd.DataFrame:
    # NASA Exoplanet Archive CSV downloads start with '#' comment lines.
    df = pd.read_csv(path, comment="#", low_memory=False)
    # Treat blank strings as nulls, never as zero.
    df = df.replace(r"^\s*$", pd.NA, regex=True)
    return df


def missingness(df: pd.DataFrame, cols=None) -> pd.DataFrame:
    cols = list(cols) if cols is not None else list(df.columns)
    out = pd.DataFrame(
        {
            "null_count": df[cols].isna().sum(),
            "null_pct": (df[cols].isna().mean() * 100).round(2),
        }
    )
    return out.sort_values("null_pct", ascending=False)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("csv", type=Path, nargs="?",
                    default=Path(__file__).resolve().parents[2] / "data/Exoplanet_Data/catalogs/Kepler.csv",
                    help="KOI CSV file")
    ap.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parents[2] / "data/Exoplanet_Data/profiles", help="where to write outputs")
    ap.add_argument("--max-radius", type=float, default=25.0,
                    help="flag radii above this many Earth radii (default 25)")
    ap.add_argument("--max-period", type=float, default=1000.0,
                    help="flag periods above this many days (default 1000)")
    args = ap.parse_args()

    df = load(args.csv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    lines = []

    def section(title):
        lines.append(f"\n## {title}\n")

    lines.append("# KOI table profile")
    lines.append(f"\n- File: `{args.csv}`")
    lines.append(f"- Rows: {len(df):,}")
    lines.append(f"- Columns: {df.shape[1]}")

    # --- Which core columns exist? Never assume. ---
    present = [c for c in CORE if c in df.columns]
    absent = [c for c in CORE if c not in df.columns]
    section("Core columns found")
    lines.append(f"- Present: {', '.join(present) or 'none'}")
    lines.append(f"- **Missing from file:** {', '.join(absent) or 'none'}")

    # --- Missingness ---
    if present:
        section("Missingness: core fields")
        core_miss = missingness(df, present)
        core_miss.insert(0, "meaning", [CORE[c] for c in core_miss.index])
        lines.append(core_miss.to_markdown())

    all_miss = missingness(df)
    all_miss.to_csv(args.out_dir / "koi_missingness_all_columns.csv")

    # Fully empty columns are worth knowing about.
    empty_cols = all_miss.index[all_miss["null_pct"] == 100].tolist()
    section("Columns that are 100% null")
    lines.append(", ".join(empty_cols) if empty_cols else "none")

    # --- Dispositions ---
    section("Dispositions")
    for col in ("koi_disposition", "koi_pdisposition"):
        if col in df.columns:
            lines.append(f"**{col}**\n")
            lines.append(df[col].value_counts(dropna=False).to_markdown())
            lines.append("")
    if {"koi_disposition", "koi_pdisposition"} <= set(df.columns):
        lines.append("**Cross-tab (rows: koi_disposition, cols: koi_pdisposition)**\n")
        lines.append(pd.crosstab(df["koi_disposition"].fillna("NULL"),
                                 df["koi_pdisposition"].fillna("NULL")).to_markdown())

    # --- Duplicates ---
    section("Duplicates")
    if "kepoi_name" in df.columns:
        dup_koi = df[df["kepoi_name"].duplicated(keep=False)]
        lines.append(f"- Rows sharing a `kepoi_name`: {len(dup_koi)}")
        if len(dup_koi):
            dup_koi.sort_values("kepoi_name").to_csv(args.out_dir / "koi_duplicate_ids.csv", index=False)
            lines.append("  (written to koi_duplicate_ids.csv)")
    lines.append(f"- Fully identical rows: {int(df.duplicated().sum())}")

    # --- One-to-many: star -> KOIs ---
    section("Star to KOI relationship (one-to-many)")
    if "kepid" in df.columns:
        per_star = df.groupby("kepid").size()
        lines.append(f"- Distinct stars: {per_star.shape[0]:,}")
        lines.append(f"- Stars with more than one KOI: {(per_star > 1).sum():,}")
        lines.append(f"- Max KOIs on one star: {per_star.max()}\n")
        lines.append(per_star.value_counts().sort_index().rename("n_stars").rename_axis("kois_per_star").to_markdown())
        if "koi_disposition" in df.columns:
            mixed = (df.groupby("kepid")["koi_disposition"].nunique() > 1).sum()
            lines.append(f"\n- Stars whose KOIs have different dispositions: {mixed:,}")
    else:
        lines.append("`kepid` not found; cannot analyse.")

    # --- Sanity checks ---
    section("Sanity checks")
    for col in POSITIVE_ONLY:
        if col in df.columns:
            s = pd.to_numeric(df[col], errors="coerce")
            lines.append(f"- `{col}`: zero={int((s == 0).sum())}, negative={int((s < 0).sum())}"
                         " (zero may mean unknown encoded as 0; investigate)")
    if "koi_prad" in df.columns:
        s = pd.to_numeric(df["koi_prad"], errors="coerce")
        lines.append(f"- `koi_prad` > {args.max_radius} Earth radii: {int((s > args.max_radius).sum())}")
        lines.append(f"- `koi_prad` range: {s.min()} to {s.max()}")
    if "koi_period" in df.columns:
        s = pd.to_numeric(df["koi_period"], errors="coerce")
        lines.append(f"- `koi_period` > {args.max_period} days: {int((s > args.max_period).sum())}")
        lines.append(f"- `koi_period` range: {s.min()} to {s.max()}")

    # Error columns: check sign convention (err1 upper, err2 lower).
    for base in ("koi_period", "koi_prad", "koi_steff", "koi_srad"):
        e1, e2 = f"{base}_err1", f"{base}_err2"
        if e1 in df.columns and e2 in df.columns:
            u = pd.to_numeric(df[e1], errors="coerce")
            l = pd.to_numeric(df[e2], errors="coerce")
            lines.append(f"- `{base}` errors: err1<0 in {int((u < 0).sum())} rows, "
                         f"err2>0 in {int((l > 0).sum())} rows (expected 0 and 0 if err1 upper / err2 lower)")

    # --- Rows to use as sample records ---
    section("Candidate sample records (complete core data, one per disposition)")
    needed = [c for c in ("koi_period", "koi_prad", "koi_steff", "koi_srad") if c in df.columns]
    if needed and "koi_disposition" in df.columns:
        complete = df.dropna(subset=needed)
        samples = complete.groupby("koi_disposition").head(1)
        show = [c for c in ["kepoi_name", "kepid", "koi_disposition", *needed] if c in samples.columns]
        lines.append(samples[show].to_markdown(index=False))
        lines.append("\n**One missing-data example:**\n")
        missing_rows = df[df[needed].isna().any(axis=1)].head(1)
        if len(missing_rows):
            lines.append(missing_rows[[c for c in show if c in missing_rows.columns]].to_markdown(index=False))

    report = "\n".join(lines)
    (args.out_dir / "koi_profile_report.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWrote: {args.out_dir / 'koi_profile_report.md'}")
    print(f"Wrote: {args.out_dir / 'koi_missingness_all_columns.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
