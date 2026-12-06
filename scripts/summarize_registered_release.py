"""Apply committed gates to saved results; resample paired location counts without another inference pass."""

from pathlib import Path
import argparse, json
import numpy as np
from evaluate_registered_change import metrics


def summarize(folder):
    gates = json.loads((folder / "gates.json").read_bytes())
    report = json.loads((folder / "registered-final.json").read_bytes())
    control = json.loads((folder / "registered-controls.json").read_bytes())["summary"]
    g = gates["vegetation"]
    baseline, challenger = report["pooled"]
    counts = report["location_counts"]
    names = sorted(counts[baseline])
    assert set(names) == set(counts[challenger])
    values = [np.asarray([counts[k][n] for n in names]) for k in (baseline, challenger)]
    config = gates["bootstrap"]
    rng = np.random.default_rng(config["seed"])
    differences = {k: [] for k in report["pooled"][baseline]}
    for indices in rng.integers(len(names), size=(config["replicates"], len(names))):
        a, b = [metrics(v[indices].sum(0)) for v in values]
        for name in differences:
            if a[name] is not None and b[name] is not None:
                differences[name].append(b[name] - a[name])
    a, b = [report["pooled"][k] for k in (baseline, challenger)]
    intervals = {
        k: dict(
            delta=b[k] - a[k],
            ci95=np.quantile(v, [0.025, 0.975]).tolist(),
            defined=len(v),
        )
        for k, v in differences.items()
    }
    checks = {
        k: b[k] - a[k]
        >= g[
            "minimum_test_f1_delta"
            if k == "f1"
            else "minimum_test_precision_and_recall_delta"
        ]
        for k in ("f1", "recall", "precision")
    }
    checks.update(
        shift_flag_rate=control["shift"]["flags"] / control["shift"]["interior"]
        < g["maximum_shift_unchanged_interior_flag_rate_exclusive"],
        originals=all(
            control[k]["evaluated"] == 0 and control[k]["total"] == 20
            for k in ("shift", "dim", "tint")
        )
        and control["identity"]["evaluated"] == 20
        and control["identity"]["flags"] == 0,
        cities=control["real"]["evaluated"] == 20,
        mixed=all(
            control[k]["below_5pct_or_withheld"] / control[k]["total"] >= 0.95
            for k in ("mixed", "local_shift", "half_tint", "gradient")
        ),
        retained_edits=control["localized_edit"]["evaluated"]
        / control["localized_edit"]["total"]
        >= 0.95,
    )
    (folder / "registered-release-decision.json").write_text(
        json.dumps(
            dict(
                checks=checks,
                vegetation_eligible=all(checks.values()),
                paired_location_delta=intervals,
                water="acquisition_incomplete",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    summarize(p.parse_args().folder)
