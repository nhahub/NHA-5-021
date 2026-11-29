"""Check net cover descriptions and temporal controls for a fixed paired YOLO checkpoint."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

from train_yolo_pair_change import ROOT, date_scores, load_rows, save_json
from compare_yolo_pair import load_pair_model
from nvip_imagery.yolo_pairs import digest, reference_pair


def net_share(covers, cls, valid):
    a, b = covers[:, valid]
    return float(100 * (np.mean(b == cls) - np.mean(a == cls)))


def direction(value, tolerance):
    if abs(value) <= tolerance:
        return "stable"
    return "gain" if value > 0 else "loss"


@torch.inference_mode()
def audit(checkpoint, tolerance):
    model, size = load_pair_model(checkpoint)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device, memory_format=torch.channels_last)
    rows = [r for r in load_rows() if r["split"] == "test"]
    by_class = defaultdict(list)
    identity_errors = swap_errors = pixels = 0
    controls = set()
    detail = []
    for row in rows:
        inputs, labels = reference_pair(ROOT, row, size)
        valid = labels[0] != 255
        x = torch.from_numpy(inputs)[None].to(device).float().div_(255)
        scores, _ = date_scores(model, x)
        covers = scores.argmax(2)[0].cpu().numpy()
        if row["aoi"] not in controls:
            controls.add(row["aoi"])
            reverse = date_scores(model, x.flip(1))[0].argmax(2)[0].cpu().numpy()
            same = date_scores(model, x[:, :1].repeat(1,2,1,1,1))[0].argmax(2)[0].cpu().numpy()
            identity_errors += int(((same[0] != same[1]) & valid).sum())
            swap_errors += int(((reverse != covers[::-1]).any(axis=0) & valid).sum())
            pixels += int(valid.sum())
        info = {"pair_id":row["pair_id"], "aoi":row["aoi"]}
        for i, name in enumerate(("vegetation", "water"), 1):
            truth = net_share(labels, i, valid)
            pred = net_share(covers, i, valid)
            result = dict(reference_pp=truth, predicted_pp=pred,
                          reference_direction=direction(truth, tolerance),
                          predicted_direction=direction(pred, tolerance))
            by_class[name].append(result)
            info[name] = result
        detail.append(info)
    stats = {}
    for name, items in by_class.items():
        correct = sum(r["reference_direction"] == r["predicted_direction"] for r in items)
        ref_counts = Counter(r["reference_direction"] for r in items)
        stats[name] = dict(correct=correct, total=len(items), reference_directions=dict(ref_counts),
                           always_stable_correct=ref_counts["stable"], accuracy=correct/len(items),
                           mean_absolute_net_error_pp=float(np.mean([abs(r["reference_pp"]-r["predicted_pp"]) for r in items])))
    return dict(checkpoint_sha256=digest(checkpoint), split="test", locations=len(controls), grid=size,
                direction_tolerance_pp=tolerance, classes=stats, control_pixels=pixels,
                identical_date_change_pixels=identity_errors, reversed_date_asymmetry_pixels=swap_errors,
                pairs=detail)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=0.25, help="Net changes within this many percentage points are stable")
    args = parser.parse_args()
    if args.tolerance < 0: parser.error("Tolerance must be nonnegative")
    result = audit(args.checkpoint, args.tolerance)
    save_json(args.out, result)
    print(result["classes"])
