"""Check saved Gold scalers, physical-star partitions and actual array bytes against the frozen panels."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from build_restored_lightcurves import SCALARS
from report_training_supplement import panel


def verify(folder, frozen):
    rows = pd.read_parquet(folder / "signals.parquet")
    stored = json.loads((folder / "scalers.json").read_bytes())
    report = json.loads((folder / "validation.json").read_bytes())
    if rows.signal_id.duplicated().any() or rows[["physical_group", "split_conflict"]].isna().any().any():
        raise ValueError("Incomplete or duplicate signal identity")
    resolved = rows.loc[~rows.split_conflict & rows.label.ne("to_score")]
    evaluated = resolved.loc[resolved.split.isin(["train", "validation", "test"])]
    if evaluated.groupby("physical_group").split.nunique().gt(1).any():
        raise ValueError("A physical star spans fitted and scored partitions")
    train = evaluated.loc[evaluated.split.eq("train")]
    scaler_counts = {}
    for col in SCALARS:
        values = train[col].dropna()
        center = float(values.median()) if len(values) else 0.0
        iqr = float(values.quantile(.75) - values.quantile(.25)) if len(values) else 0.0
        expected = dict(median=center, iqr=iqr or 1.0, train_observations=len(values))
        if stored[col] != expected:
            raise ValueError(f"Scaler mismatch for {col}")
        scaled = (rows[col].fillna(center) - center) / expected["iqr"]
        np.testing.assert_allclose(rows[col + "_scaled"], scaled, rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(rows[col + "_missing"], rows[col].isna())
        scaler_counts[col] = len(values)
    if report["scaler_training_signals"] != len(train) or report["quarantined_signals"] != int(rows.split_conflict.sum()):
        raise ValueError("Validation and training row counts differ")
    protected = {}
    for split in ["validation", "test"]:
        subset = panel(rows.loc[rows.split.eq(split)])
        checksum = hashlib.sha256(subset.to_csv(index=False, lineterminator="\n").encode()).hexdigest()
        protected[split] = dict(signals=len(subset), sha256=checksum)
        if protected[split] != frozen[split]:
            raise ValueError(f"Membership, label or array checksum changed in {split}")
    for row in rows.itertuples():
        if hashlib.sha256((folder / row.array).read_bytes()).hexdigest() != row.array_sha256:
            raise ValueError(f"Array checksum mismatch for {row.signal_id}")
    return dict(accepted=len(rows), arrays_rehashed=len(rows), scaler_training_signals=len(train),
                physical_training_stars=train.physical_group.nunique(),
                quarantined_signals=int(rows.split_conflict.sum()), group_overlaps=0,
                scaler_sha256=hashlib.sha256((folder / "scalers.json").read_bytes()).hexdigest(),
                observed_training_rows=scaler_counts, protected=protected)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "expanded", "frozen_report", "output"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    reference = json.loads(args.frozen_report.read_bytes())["protected"]
    result = {name: verify(getattr(args, name), reference) for name in ("original", "expanded")}
    args.output.write_bytes((json.dumps(result, indent=2) + "\n").encode())
    print({name: {k: item[k] for k in ("arrays_rehashed", "scaler_training_signals", "quarantined_signals")} for name, item in result.items()})
