"""Evaluate a translation-only alternative without changing serving code or any trained weights."""

from collections import defaultdict
import argparse, json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from robustness_data import ROOT, partition, example
from evaluate_registered_change import metrics, record
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.registered_inference import RegisteredVegetation
from nvip_imagery.registration import _gray, _phase, warp, feature_shifts
from nvip_imagery.robust_policy import vegetation_flags
from nvip_imagery.yolo_pairs import paired_grid

E = ROOT / "AI/evaluations/2026-12-05"
DATA = ROOT.parent / "project-organization-2026-10-25"
V2 = "v2"
V3 = "v3"
B = "register_then_predict"
POLICIES = [(r, p) for r in (0.15, 0.35, 0.65) for p in (0.8, 0.55, 0.30)]


def score(counts):
    result = metrics(counts)
    p, r = result["tolerant_precision"], result["tolerant_recall"]
    result["tolerant_f1"] = (
        None if p is None or r is None else 2 * p * r / (p + r) if p + r else 0.0
    )
    return result


def smooth_exposure(before, after, valid):
    """Check whether a slowly varying scalar exposure field explains all observed colors."""
    if valid.sum() < 256 or np.array_equal(before[valid], after[valid]):
        return False
    a = before.astype(np.float32)
    b = after.astype(np.float32)
    strength = np.sum(a * a, axis=2)
    cross = np.sum(a * b, axis=2)
    den = cv2.GaussianBlur(strength * valid, (0, 0), 3)
    gain = cv2.GaussianBlur(cross * valid, (0, 0), 3) / np.maximum(den, 1)
    if np.ptp(gain[valid]) < 0.04:
        return False
    err = np.abs(a * gain[:, :, None] - b).max(axis=2)
    return bool(np.quantile(err[valid], 0.999) < 2 and err[valid].max() < 4)


class Ablation:
    def __init__(self):
        self.model = RegisteredVegetation(
            ROOT / "models/rgb-change-v3",
            ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx",
        )

    def outputs(self, ims):
        grid, obs, _ = paired_grid(*ims, 256)
        big, _, _ = paired_grid(*ims, 512)
        raw = self.model.sentinel.run(["bits"], {"images": big})[0]
        flags, valid, _, info, reason = self.model.run(*ims)
        older, later = grid.transpose(0, 2, 3, 1)
        ga, gb = [_gray(x, obs) for x in (older, later)]
        phase, response = _phase(ga, gb)
        residual = info["residual_px"]
        diag = dict(
            response=float(response),
            residual=residual,
            shift=info["shift_px"],
            method=info["method"],
            reason=reason,
        )
        self.water = {V2: raw & 12, V3: flags & 12}
        strict = (flags & 3, valid, reason)
        answer = None
        # Require direct agreement of the resampled observations. A correlation peak alone
        # cannot distinguish a translated image from a translated image with a new object.
        if residual is not None and not reason in (
            "global_color_transform",
            "insufficient_alignment_evidence",
            "unreliable_alignment",
        ):
            shift = np.round(np.array(info["shift_px"]) * 2) / 2
            # Phase correlation can round a half-cell shift to either adjacent cell.
            # Test only its immediate half-cell neighbors against *all* comparable pixels.
            offsets = [(0.0, 0.0), (-0.5, 0.0), (0.5, 0.0), (0.0, -0.5), (0.0, 0.5)]
            for ox, oy in offsets:
                dx, dy = shift + [ox, oy]
                if not 0.5 <= np.hypot(dx, dy) <= 3.01:
                    continue
                moved = warp(older, -dx, -dy)
                support = obs & (warp(obs.astype(np.float32), -dx, -dy) > 0.999)
                equal = support.sum() >= 0.94 * obs.sum() and np.array_equal(
                    moved[support], later[support]
                )
                if equal:
                    # Give both models exactly the same observed footprint and sampling bandwidth.
                    # Otherwise the neutral fill on just one date contaminates neighboring predictions.
                    from_grid = np.where(support[:, :, None], moved, 0)
                    to_grid = np.where(support[:, :, None], later, 0)
                    aligned = (
                        np.stack([from_grid, to_grid]).transpose(0, 3, 1, 2).copy()
                    )
                    logits = self.model.session.run(
                        ["scores"], {"before": aligned[:1], "after": aligned[1:]}
                    )[0][0]
                    shifted = (
                        np.stack(
                            [
                                cv2.resize(
                                    image, (512, 512), interpolation=cv2.INTER_LINEAR
                                )
                                for image in (from_grid, to_grid)
                            ]
                        )
                        .transpose(0, 3, 1, 2)
                        .copy()
                    )
                    prior = self.model.sentinel.run(["bits"], {"images": shifted})[0]
                    prediction = vegetation_flags(
                        logits[0], logits[2], 0.70, prior, 0.15
                    )
                    # Return to the earlier reference grid using nearest labels and valid overlap.
                    mat = np.float32([[1, 0, -dx], [0, 1, -dy]])
                    prediction = cv2.warpAffine(
                        prediction, mat, (256, 256), flags=cv2.INTER_NEAREST
                    )
                    self.water[B] = cv2.warpAffine(prior & 12, mat, (256, 256), flags=cv2.INTER_NEAREST)
                    support = obs & (warp(support.astype(np.float32), dx, dy) > 0.999)
                    answer = (prediction, support, None)
                    diag["verified_translation"] = [float(dx), float(dy)]
                    break
        diag["smooth_exposure"] = (
            not reason and answer is None and smooth_exposure(older, later, obs)
        )
        if reason == "insufficient_alignment_evidence":
            win = cv2.createHanningWindow((ga.shape[1], ga.shape[0]), cv2.CV_32F)
            cross = np.fft.fft2((ga - ga.mean()) * win) * np.conj(
                np.fft.fft2((gb - gb.mean()) * win)
            )
            peak = np.abs(np.fft.ifft2(cross / np.maximum(np.abs(cross), 1e-9))).max()
            diag["phase_peak_height"] = float(peak)
            diag.update(
                tracked_matches=len(feature_shifts(ga, gb, obs)),
                gray_std=[float(g[obs].std()) for g in (ga, gb)],
            )
        return {V2: (raw & 3, obs, None), V3: strict}, answer, diag


def apply(base, answer, diag, policy):
    residual, peak = policy
    if answer is None:
        if diag.get("smooth_exposure"):
            flags, support, _ = base[V3]
            return np.zeros_like(flags), np.zeros_like(support), "smooth_exposure"
        return base[V3]
    if diag["residual"] <= residual and diag["response"] >= peak:
        return answer
    flags, support, _ = base[V3]
    return np.zeros_like(flags), np.zeros_like(support), "translation_below_confidence"


def shifted(rgb, dx):
    if dx == int(dx):
        return np.roll(rgb, int(dx), axis=1)
    return cv2.warpAffine(
        rgb,
        np.float32([[1, 0, dx], [0, 1, 0]]),
        (rgb.shape[1], rgb.shape[0]),
        borderMode=cv2.BORDER_WRAP,
    )


def location_bootstrap(groups):
    names = sorted(groups)
    rng = np.random.default_rng(20261205)
    values = {}
    diff = defaultdict(list)
    for indices in rng.integers(len(names), size=(2000, len(names))):
        for k in (V2, V3, B):
            values[k] = score(sum(np.array(groups[names[i]][k]) for i in indices))["f1"]
        for k, j in [(V3, V2), (B, V2), (B, V3)]:
            if values[k] is not None and values[j] is not None:
                diff[k + " minus " + j].append(values[k] - values[j])
    return {
        k: dict(interval=np.quantile(v, [0.025, 0.975]).tolist(), defined=len(v))
        for k, v in diff.items()
    }


def run(split, lock=None):
    model = Ablation()
    groups = defaultdict(dict)
    rows = []
    ctrl = defaultdict(lambda: defaultdict(int))
    seen = set()
    water = defaultdict(lambda: defaultdict(int))
    if split in ("val", "test"):
        cases = partition(split)
    elif split == "xinjiang":
        import check_water_transfer as transfer

        transfer.ROOT = DATA
        cases = transfer.select_rows()
    elif split == "fresh":
        cases = json.loads((E / "followup-location-registry.json").read_bytes())[
            "selected"
        ]
    for row in cases:
        if split in ("val", "test"):
            _, valid, ca, cb = example(DATA, row)
            ims = []
            for k in ("before_rgb_path", "after_rgb_path"):
                with Image.open(resolve_data_path(DATA, row[k])) as im:
                    ims.append(im.convert("RGB"))
            loc = row["aoi"]
            name = row["pair_id"]
        elif split == "xinjiang":
            a, b, truth, valid = transfer.load_case(row)
            ims = [a, b]
            ca = np.isin(truth, [1, 2]).astype(np.uint8)
            cb = np.isin(truth, [3, 6, 8]).astype(np.uint8)
            name = row["pair_id"]
            loc = row["spatial_group"]
        else:
            from followup_registry import fresh_case

            ims, ca, cb = fresh_case(row)
            valid = np.ones(ca.shape, bool)
            name = row["tile"]
            loc = row["city"]
        base, answer, diag = model.outputs(ims)
        if split == "val" and loc not in seen:
            seen.add(loc)
            first = paired_grid(*ims, 256)[0][0].transpose(1, 2, 0)
            y, x = np.mgrid[-1:1:256j, -1:1:256j]
            shadow = (1 - 0.30 / (1 + np.exp(-9 * (x + 0.45 * y))))[:, :, None]
            for control in (
                np.uint8(first * 0.8),
                np.uint8(first * np.linspace(0.72, 1, 256)[None, :, None]),
                np.uint8(first * shadow),
            ):
                bb, aa, dd = model.outputs(
                    [Image.fromarray(first), Image.fromarray(control)]
                )
                for policy in POLICIES:
                    if not apply(bb, aa, dd, policy)[2]:
                        ctrl[str(policy)]["lighting_answers"] += 1
            for dx in (0.5, 1, 2, 3):
                bb, aa, dd = model.outputs(
                    [Image.fromarray(first), Image.fromarray(shifted(first, dx))]
                )
                for policy in POLICIES:
                    flags, support, why = apply(bb, aa, dd, policy)
                    selected = flags[8:-8, 8:-8][support[8:-8, 8:-8]]
                    ctrl[str(policy)]["correct_answers"] += int(
                        not why and not selected.any()
                    )
                    ctrl[str(policy)]["false_answers"] += int(bool(selected.any()))
        predictions = {
            **base,
            **(
                {str(k): apply(base, answer, diag, k) for k in POLICIES}
                if split == "val"
                else {B: apply(base, answer, diag, lock)}
            ),
        }
        item = dict(pair=name, location=loc, alignment=diag, models={})
        for k, (flags, support, reason) in predictions.items():
            if split == "xinjiang":
                bits = model.water.get(k, model.water[V3])
                for i, target in enumerate((truth == 5, np.isin(truth, (8, 9)))):
                    predicted = ((bits & (4 << i)) != 0) & support
                    tag = ("gain_", "loss_")[i]
                    water[k][tag+"tp"] += int((valid & predicted & target).sum())
                    water[k][tag+"fp"] += int((valid & predicted & ~target).sum())
                    water[k][tag+"fn"] += int((valid & ~predicted & target).sum())
                dry = valid & np.isin(truth, (1,2,3,4,6,7))
                water[k]["dry"] += int(dry.sum())
                water[k]["dry_fp"] += int((dry & support & (bits != 0)).sum())
            counts = record(flags, ca, cb, valid, support)
            groups[loc][k] = np.add(groups[loc].get(k, [0] * 7), counts).tolist()
            item["models"][k] = dict(counts=counts.tolist(), abstained=bool(reason))
        rows.append(item)
    keys = list(groups[loc])
    pooled = {
        k: dict(
            **score(sum(np.array(g[k]) for g in groups.values())),
            abstention_rate=sum(r["models"][k]["abstained"] for r in rows) / len(rows),
        )
        for k in keys
    }
    result = dict(split=split, pooled=pooled, location_counts=groups, pairs=rows)
    if split == "val":
        eligible = [
            k
            for k in POLICIES
            if not ctrl[str(k)]["false_answers"]
            and not ctrl[str(k)].get("lighting_answers", 0)
            and pooled[str(k)]["recall"] >= pooled[V3]["recall"] - 0.01
        ]
        best = (
            max(eligible, key=lambda k: (ctrl[str(k)]["correct_answers"], -k[0], k[1]))
            if eligible
            else None
        )
        result.update(threshold_selection=ctrl, selected=best)
    if split == "xinjiang":
        result["diagnostic_water_counts"] = water
    if split == "fresh":
        result["paired_location_ci"] = location_bootstrap(groups)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("split", choices=["val", "test", "xinjiang", "fresh"])
    a = p.parse_args()
    dest = E / ("followup-" + a.split + ".json")
    if a.split in ("fresh", "test") and dest.exists():
        raise SystemExit("A final result already exists")
    lock = (
        json.loads((E / "followup-val.json").read_bytes())["selected"]
        if a.split != "val"
        else None
    )
    result = run(a.split, lock)
    dest.write_text(json.dumps(result, indent=1) + "\n")
    print(result["pooled"])
