"""Report observed flag overlap with known interventions, not merely that a model answered."""

from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from PIL import Image
from followup_ablation import Ablation, apply, shifted, E, ROOT, V2, V3, B
from evaluate_registered_change import record


def measure(flags, support, reason, edit, eligible):
    pred = (flags != 0) & support & eligible
    truth = edit & eligible
    return dict(
        withheld=int(bool(reason)),
        cells=int(eligible.sum()),
        answered_cells=int((support & eligible).sum()),
        flagged=int(pred.sum()),
        intersection=int((pred & truth).sum()),
        union=int((pred | truth).sum()),
        edit=int(truth.sum()),
        outside_flags=int((pred & ~truth).sum()),
        outside=int((eligible & ~truth).sum()),
    )


def run():
    model = Ablation()
    policy = json.loads((E / "followup-val.json").read_bytes())["selected"]
    out = ROOT.parents[1] / "output"
    diag = out / "paired-vegetation-holdout"
    real = out / "change-errors-v3"
    data = defaultdict(list)

    def check(kind, name, a, b, edit, eligible):
        base, answer, info = model.outputs([Image.fromarray(a), Image.fromarray(b)])
        pred = {**base, B: apply(base, answer, info, policy)}
        data[kind].append(
            dict(
                city=name,
                models={k: measure(*v, edit, eligible) for k, v in pred.items()},
            )
        )

    for name in json.loads((diag / "selection.json").read_bytes()):
        with Image.open(diag / "test" / name) as im:
            a = np.array(im.convert("RGB"))
        h, w = a.shape[:2]
        empty = np.zeros((h, w), bool)
        full = ~empty
        tint = np.clip(a * np.array([1.08, 0.92, 1]), 0, 255).astype(np.uint8)
        half = a.copy()
        half[:, :128] = tint[:, :128]
        local = a.copy()
        local[:128] = np.roll(a[:128], 2, axis=1)
        mixed = local.copy()
        mixed[:, :128] = np.clip(
            mixed[:, :128] * np.array([1.08, 0.92, 1]), 0, 255
        ).astype(np.uint8)
        edit = empty.copy()
        edit[76:112, 73:119] = True
        positive = half.copy()
        positive[edit] = a[8:44, 35:81].reshape(-1, 3)
        x = np.linspace(0.72, 1.0, 256)[None, :, None]
        yy, xx = np.mgrid[-1:1:256j, -1:1:256j]
        shadow = (1 - 0.30 / (1 + np.exp(-9 * (xx + 0.45 * yy))))[:, :, None]
        for kind, b in [
            ("identity", a),
            ("tint", tint),
            ("dim", np.uint8(a * 0.8)),
            ("half_tint", half),
            ("local_shift", local),
            ("mixed", mixed),
            ("gradient", np.uint8(a * x)),
            ("shadow", np.uint8(a * shadow)),
            ("localized_edit", positive),
        ]:
            check(kind, name, a, b, edit if kind == "localized_edit" else empty, full)
        interior = empty.copy()
        interior[8:-8, 8:-8] = True
        for dx in (0.5, 1, 2, 3):
            check("shift_" + str(dx), name, a, shifted(a, dx), empty, interior)
    for name in json.loads((real / "selection.json").read_bytes())["test"]:
        imgs = []
        m = []
        for n in (name, name.replace("_2019_", "_2024_")):
            with Image.open(real / "test" / n) as im:
                imgs.append(np.array(im.convert("RGB")))
            with Image.open(real / "test" / ("m_" + n)) as im:
                m.append(np.array(im) >= 2)
        check("real", name, *imgs, m[0] != m[1], np.ones(m[0].shape, bool))
    summary = {}

    def ratio(a, b):
        return a / b if b else None

    for kind, rows in data.items():
        summary[kind] = {}
        for k in (V2, V3, B):
            counts = {
                q: sum(r["models"][k][q] for r in rows) for q in rows[0]["models"][k]
            }
            summary[kind][k] = dict(
                **counts,
                abstention_rate=counts["withheld"] / len(rows),
                iou=ratio(counts["intersection"], counts["union"]),
                edit_recall=ratio(counts["intersection"], counts["edit"]),
                outside_fpr=ratio(counts["outside_flags"], counts["outside"]),
                flag_rate_answered=ratio(counts["flagged"], counts["answered_cells"]),
                flag_rate_all=ratio(counts["flagged"], counts["cells"]),
                pairs_with_flags=sum(r["models"][k]["flagged"] > 0 for r in rows),
            )
    (E / "followup-localization.json").write_text(
        json.dumps(dict(summary=summary, pairs=data), indent=1) + "\n"
    )


if __name__ == "__main__":
    run()
