"""Resolve physical-star groups before fitting a scaler or scoring a light curve."""
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
IDENTIFIERS = ROOT / "AI/evaluations/2026-12-07/tic-identifiers.csv"


def physical_stars(bronze, identifiers):
    catalog = ROOT / "data/Exoplanet_Data/catalogs"
    nodes = set(zip(bronze.mission, bronze.star_id))
    parents = {v: v for v in nodes}

    def root(v):
        while parents[v] != v:
            parents[v] = parents[parents[v]]
            v = parents[v]
        return v

    def union(u, v):
        if u in nodes and v in nodes:
            a, b = sorted([root(u), root(v)])
            parents[b] = a

    tic = pd.read_csv(identifiers, dtype={"gaia": "string", "kic": "Int64"})
    expected = {star for mission, star in nodes if mission == "TESS"}
    if set(tic.tic) != expected or tic.tic.duplicated().any():
        raise ValueError("Expected one lookup outcome for each Bronze TIC")
    for row in tic.dropna(subset=["kic"]).itertuples():
        union(("TESS",row.tic), ("Kepler",int(row.kic)))
    for _, group in tic.dropna(subset=["gaia"]).groupby("gaia"):
        for tid in group.tic.iloc[1:]:
            union(("TESS",group.tic.iloc[0]), ("TESS",tid))

    # A close sky match is a conservative leakage exclusion, not a confirmed identification.
    def coords(mission, name, field):
        df = pd.read_csv(catalog / name, comment="#", usecols=[field,"ra","dec"]).dropna()
        df = df[df[field].isin([s for m,s in nodes if m==mission])].drop_duplicates(field)
        a, d = np.deg2rad(df[["ra","dec"]].to_numpy()).T
        return df[field].to_numpy(), np.column_stack([np.cos(a)*np.cos(d),np.sin(a)*np.cos(d),np.sin(d)])

    k, xyz = coords("Kepler","Kepler.csv","kepid")
    t, other = coords("TESS","Tess.csv","tid")
    radius = 2 * np.sin(np.deg2rad(5 / 3600) / 2)
    near = cKDTree(xyz).query_ball_tree(cKDTree(other), radius)
    for i, neighbors in enumerate(near):
        for j in neighbors:
            union(("Kepler",k[i]), ("TESS",t[j]))
    groups = [root(key) for key in zip(bronze.mission, bronze.star_id)]
    partition = defaultdict(set)
    for key, s in zip(groups, bronze.split):
        if s != "unscored":
            partition[key].add(s)
    conflict = {g for g, splits in partition.items() if len(splits)>1}
    mapping = pd.DataFrame({"signal_id":bronze.signal_id,
                            "physical_group":[f"{m}:{s}" for m,s in groups],
                            "split_conflict":[g in conflict for g in groups]})
    return mapping, dict(tic_queries=len(tic), tic_found=int(tic.lookup_status.eq("found").sum()),
                         direct_kic_links=int(tic.kic.isin(k).sum()), sky_pairs_within_5_arcsec=sum(map(len,near)),
                         conflicting_physical_groups=len(conflict))


def attach_identity(frame, mapping):
    """Recompute older metadata and refuse a conflict with an existing identity assignment."""
    fields = ["physical_group", "split_conflict"]
    old = frame.set_index("signal_id")
    result = frame.drop(columns=fields, errors="ignore").merge(mapping, on="signal_id", how="left", validate="one_to_one")
    if result[fields].isna().any().any():
        raise ValueError("Missing physical identity for a Gold signal")
    indexed = result.set_index("signal_id").loc[old.index]
    for field in fields:
        if field in old and not old[field].equals(indexed[field]):
            raise ValueError("Gold physical identity differs from its reference")
    return result
