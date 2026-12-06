"""Plot deterministic training examples with measured and interpolated bins distinguished."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot(gold):
    meta = pd.read_parquet(gold / "signals.parquet")
    eligible = meta[meta.split.eq("train")].sort_values("signal_id")
    selected = eligible.sample(min(len(eligible), 20), random_state=42)
    fig, axes = plt.subplots(5, 4, figsize=(15, 11), sharex=True, constrained_layout=True)
    for ax, row in zip(axes.flat, selected.itertuples()):
        with np.load(gold / row.array, allow_pickle=False) as view:
            x, y, mask = np.linspace(-1, 1, 201), view["local"], view["local_observed"]
            ax.plot(x, y, color="0.75", linewidth=.65)
            ax.scatter(x[mask], y[mask], s=3, color="#175384")
            ax.set_title(f"{row.signal_id}  |  {row.label}", fontsize=8)
            ax.tick_params(labelsize=7)
    for ax in list(axes.flat)[len(selected):]:
        ax.set_visible(False)
    fig.suptitle("Local transit views from training stars")
    fig.supxlabel("Position within the local window (catalog midtransit = 0)")
    fig.supylabel("Flux, centered and scaled by the observed-bin MAD")
    fig.savefig(gold / "training-examples.png", dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gold", type=Path)
    plot(p.parse_args().gold)
