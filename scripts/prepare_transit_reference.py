"""Pack a fixed Gold panel and replay the shipped plot classifier on its exact inputs."""
import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from build_restored_lightcurves import inputs, targets
from lightcurve_identity import IDENTIFIERS, attach_identity, physical_stars
from lightcurve_views import VERSION

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.transit import numeric_features, transit_image, visual_features, screen_plot
from AI.inference import Classifier


def pack(args):
    gold = args.gold.resolve()
    rows = pd.read_parquet(gold / "signals.parquet").sort_values("signal_id")
    identity, _ = physical_stars(targets(), IDENTIFIERS)
    rows = attach_identity(rows, identity)
    rows = rows[rows.label.ne("to_score") & ~rows.split_conflict].copy()
    keep = []
    for row in rows.itertuples():
        try:
            numeric_features(row.mission,row.period_days,row.duration_hr,row.depth_ppm)
            keep.append(row.Index)
        except ValueError:
            pass
    rows = rows.loc[keep].reset_index(drop=True)
    groups = rows[rows.split.eq("test")].groupby(["mission","star_id"])
    margin = np.full(len(rows), np.nan)
    decision = np.full(len(rows), "unavailable", dtype="U22")
    model = Classifier("visual")
    for mission, star, _, read in inputs(args.legacy, args.cache):
        if (mission,star) not in groups.groups:
            continue
        curve = read()
        for r in groups.get_group((mission,star)).itertuples():
            try:
                image = transit_image(curve.time,curve.flux,curve.quality,curve.segment,
                                      r.period_days,r.epoch,r.duration_hr)
                feature = visual_features(image)
                margin[r.Index] = model.score(feature)
                decision[r.Index] = screen_plot(model,image)["classification"]
            except ValueError:
                decision[r.Index] = "invalid plot"
    bundle = {}
    for name in ["global","local"]:
        a = []
        for r in rows.itertuples():
            with np.load(gold / r.array, allow_pickle=False) as d:
                a.append(np.stack([np.clip(d[name],-15,15),d[name+"_observed"]]))
        bundle[name] = np.asarray(a, dtype="float32")
    bundle.update(labels=rows.label.eq("planet").to_numpy(), split=rows.split.to_numpy(dtype=str),
                  group=(rows.mission+":"+rows.star_id.astype(str)).to_numpy(dtype=str),
                  ids=rows.signal_id.to_numpy(dtype=str), visual_score=margin, visual_decision=decision,
                  pipeline=np.array(VERSION))
    np.savez_compressed(gold / "reference-panel.npz", **bundle)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gold", type=Path)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--legacy",action="store_true")
    source.add_argument("--cache",type=Path)
    pack(p.parse_args())
