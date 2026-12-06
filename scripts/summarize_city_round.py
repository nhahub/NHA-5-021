"""Summarize paired comparisons at city level; keep seed and geographic variation distinct."""

import numpy as np
from city_round_data import E, SEEDS, read, save


def percentage(x, y):
    return np.divide(100 * x, y, out=np.full(np.shape(x), np.nan), where=y != 0)


def pooled(array):
    tp, p, t, hit, fp, stable = array.T
    return dict(
        f1=percentage(2 * tp, p + t),
        localization=percentage(hit, t),
        stable=percentage(fp, stable),
    )


def analyze():
    base = read(E / "city-round-frozen.json")
    cross = {
        r["name"] + r["panel"]: r for r in read(E / "city-round-crossfit.json")["rows"]
    }
    data = base["pairs"]
    keys = [*data[0]["counts"], *next(iter(cross.values()))["models"]]
    real = [r for r in data if r["panel"] in ("real20", "burned7")]
    assert len(real) == len({r["city"] for r in real}) == 27
    draws = np.random.default_rng(20261205).integers(27, size=(2000, 27))
    ref = None
    results = {}
    for key in keys:

        def rows(rs):
            return np.asarray(
                [
                    [
                        r["counts"][key]
                        if key in r["counts"]
                        else cross[r["name"] + r["panel"]]["models"][key][str(s)][
                            "counts"
                        ]
                        for r in rs
                    ]
                    for s in SEEDS
                ]
            )

        v = rows(real)
        sample = np.stack([pooled(seed[draws].sum(1))["f1"] for seed in v]).mean(0)
        if key == "v2":
            ref = sample
        loc = rows([r for r in real if r["panel"] == "real20"])
        sh = rows([r for r in data if r["panel"] == "shadow"]).sum(1)
        identity = rows([r for r in data if r["panel"] == "identity"]).sum(1)
        stats = {k: float(x.mean()) for k, x in pooled(loc.sum(1)).items()}

        def strict(arr):
            return float(pooled(arr.sum(1))["f1"].mean())

        ci = np.quantile(sample - ref, [0.025, 0.975]).tolist()
        results[key] = dict(
            cv_f1=strict(v),
            city_delta_ci=ci,
            panel20=stats,
            fold_f1=[
                strict(v[:, [base["folds"][r["city"]] == i for r in real], :])
                for i in range(3)
            ],
            shadow_flags_by_seed=sh[:, 1].tolist(),
            shadow_fpr=float(percentage(sh[:, 1], sh[:, 5]).mean()),
            identity_flags_by_seed=identity[:, 1].tolist(),
        )
        if key not in data[0]["counts"]:
            raw = [
                sum(
                    cross[r["name"] + r["panel"]]["models"][key][str(s)][
                        "raw_shadow_flags"
                    ]
                    for r in data
                    if r["panel"] == "shadow"
                )
                for s in SEEDS
            ]
            results[key]["shadow_flags_without_gate_by_seed"] = raw
    floors = read(E / "city-round-audit.json")["noise_points"]
    for key, r in results.items():
        for metric, v, threshold in [
            ("cv_f1", r["cv_f1"] - results["v2"]["cv_f1"], floors["f1"]),
            (
                "localization",
                r["panel20"]["localization"]
                - results["v3.1"]["panel20"]["localization"],
                floors["localization"],
            ),
            (
                "stable",
                r["panel20"]["stable"] - results["v3.1"]["panel20"]["stable"],
                floors["stable"],
            ),
            (
                "shadow",
                r["shadow_fpr"] - results["v3.1"]["shadow_fpr"],
                floors["shadow"],
            ),
        ]:
            r[metric + "_comparison"] = dict(
                delta_points=v,
                interpretation="no difference"
                if abs(v) < threshold
                else ("higher" if v > 0 else "lower"),
            )
        r["development_gates"] = bool(
            r["cv_f1_comparison"]["interpretation"] == "higher"
            and r["city_delta_ci"][0] > 0
            and r["localization_comparison"]["interpretation"] == "higher"
            and r["stable_comparison"]["delta_points"] <= 0
            and r["shadow_comparison"]["delta_points"] <= 0
            and not any(r["identity_flags_by_seed"])
        )
    save("comparison", results)
    for k, r in results.items():
        print(
            k,
            *(
                round(x, 2)
                for x in (
                    r["cv_f1"],
                    *r["city_delta_ci"],
                    r["panel20"]["localization"],
                    r["panel20"]["stable"],
                    r["shadow_fpr"],
                )
            ),
            r["development_gates"],
        )


if __name__ == "__main__":
    analyze()
