"""Compare frozen heads on identical cities, retaining the v3.1 geometric and abstention decisions."""

import argparse
import cv2
import numpy as np
from PIL import Image
from city_round_data import (
    ROOT,
    OUT,
    CACHE,
    E,
    read,
    save,
    files,
    folds,
    images,
    counts,
    flags,
    shadow,
    city,
)
from city_round_water import semantic_session, classes
from nvip_imagery.translation_inference import TranslationVegetation
from nvip_imagery.registered_inference import RegisteredVegetation
from nvip_imagery.robust_policy import registered_grid
from nvip_imagery.yolo_pairs import paired_grid


def exposure(a, b, valid):
    a, b = a.astype(np.float32), b.astype(np.float32)
    xx = (a * a).sum(2) * valid
    xy = (a * b).sum(2) * valid
    gain = cv2.GaussianBlur(xy, (0, 0), 3) / np.maximum(
        cv2.GaussianBlur(xx, (0, 0), 3), 1
    )
    err = np.abs(a * gain[:, :, None] - b).max(2)[valid]
    return dict(
        gain_span=float(np.ptp(gain[valid])),
        q999=float(np.quantile(err, 0.999)),
        worst=float(err.max()),
        cells_at_or_above_four=int((err >= 4).sum()),
    )


class Frozen:
    def __init__(self):
        self.system = TranslationVegetation(
            ROOT / "models/rgb-change-v3.1",
            ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx",
        )
        self.head = semantic_session()

    def run(self, a, b, truth, valid):
        ims = [Image.fromarray(i) for i in (a, b)]
        old = self.system
        grid, obs, _ = paired_grid(*ims, 256)
        big = paired_grid(*ims, 512)[0]
        v2 = old.sentinel.run(["bits"], {"images": big})[0]
        v3, base_support, _, _, _ = RegisteredVegetation.run(old, *ims)
        last, support, _, info, why = old.run(*ims)
        pair = registered_grid(grid, info).transpose(0, 2, 3, 1)
        mats = None
        if info["shift_px"] is not None and not why:
            mats = old.translated_pair(
                *grid.transpose(0, 2, 3, 1), obs, info["shift_px"]
            )
        if mats is not None:
            dx, dy, common, moved = mats
            pair = np.stack([np.where(common[:, :, None], x, 0) for x in (moved, b)])
            source = (
                np.stack([cv2.resize(x, (512, 512)) for x in pair])
                .transpose(0, 3, 1, 2)
                .copy()
            )
        else:
            source = registered_grid(big, info)
        prior = (
            old.sentinel.run(["bits"], {"images": source})[0]
            if support.any()
            else np.zeros_like(last)
        )
        ca, cb = classes(self.head, *pair)
        per = flags(ca == 1, cb == 1)
        if mats is not None:
            transform = np.float32([[1, 0, -dx], [0, 1, -dy]])
            prior, per = [
                cv2.warpAffine(x, transform, (256, 256), flags=cv2.INTER_NEAREST)
                for x in (prior, per)
            ]
        items = [
            ("v2", v2, obs),
            ("v3", v3, base_support),
            ("v3.1", last, support),
            ("E0a", prior, support),
            ("E2-frozen", per, support),
        ]
        result = {n: counts(p[valid], truth[valid], s[valid]) for n, p, s in items}
        return result, pair, support & valid, why


def main(holdout=False, panel="holdout"):
    model = Frozen()
    if holdout:
        if (E / ("city-round-" + panel + "-frozen.json")).exists():
            raise FileExistsError("Holdout predictions already recorded")
        from city_round_holdout import holdout_cases

        rows = []
        for name, a, b, truth, valid in holdout_cases(panel):
            stats, pair, support, why = model.run(a, b, truth, valid)
            np.savez_compressed(
                CACHE / (name + ".npz"),
                pair=pair,
                support=support,
                truth=truth,
                valid=valid,
            )
            rows.append(dict(city=name, counts=stats, reason=why))
        save(panel + "-frozen", rows)
        return
    CACHE.mkdir(exist_ok=True)
    rows = files()
    split = folds(rows)
    result = []

    def check(kind, name, a, b, truth):
        valid = np.ones(truth.shape, bool)
        stats, pair, support, why = model.run(a, b, truth, valid)
        np.savez_compressed(
            CACHE / (name + "-" + kind + ".npz"),
            pair=pair,
            support=support,
            truth=truth,
        )
        row = dict(panel=kind, name=name, city=city(name), counts=stats, reason=why)
        if kind == "shadow":
            row["exposure"] = exposure(
                a, b, paired_grid(Image.fromarray(a), Image.fromarray(b), 256)[1]
            )
        result.append(row)

    for folder, n, panel in rows:
        (a, b), (ma, mb) = images(folder, n)
        check(panel, n, a, b, flags(ma, mb))
    source = OUT / "paired-vegetation-holdout"
    for n in read(source / "selection.json"):
        with Image.open(source / "test" / n) as im:
            a = np.array(im.convert("RGB"))
        empty = np.zeros(a.shape[:2], np.uint8)
        check("shadow", n, a, shadow(a), empty)
        check("identity", n, a, a, empty)
    save("frozen", dict(folds=split, pairs=result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--holdout", action="store_true")
    parser.add_argument("--panel", choices=("holdout", "enriched"), default="holdout")
    args = parser.parse_args()
    main(args.holdout, args.panel)
