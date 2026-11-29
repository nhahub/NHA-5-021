"""Select inference resolution on validation locations using one fixed reference grid."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

from compare_yolo_pair import load_pair_model
from train_yolo_pair_change import ROOT, date_scores, load_rows, save_json
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.yolo_pairs import NAMES, bits_from_cover, digest, paired_grid, reference_pair


def accumulate(counts, pred, truth, valid):
    for i in range(4):
        matched = ((pred & (1 << i)) != 0) & valid
        positive = ((truth & (1 << i)) != 0) & valid
        counts[i] += [np.sum(matched & positive), np.sum(matched & ~positive), np.sum(~matched & positive)]


def metrics(counts, n, pixels):
    per_class = {}
    for name, values in zip(NAMES, counts):
        tp, fp, fn = map(int, values)
        per_class[name] = dict(tp=tp, fp=fp, fn=fn, iou=tp/(tp+fp+fn) if tp+fp+fn else None,
            precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn) if tp+fn else None)
    return dict(classes=per_class, macro_iou=float(np.mean([v["iou"] for v in per_class.values() if v["iou"] is not None])),
                pairs=n, valid_pixels=pixels)


@torch.inference_mode()
def score_sizes(model, rows, sizes, device):
    counts = {s:np.zeros((4, 3), dtype=np.int64) for s in sizes}
    pixels = 0
    for row in rows:
        base, labels = reference_pair(ROOT, row, 256)
        truth = bits_from_cover(*labels)
        valid = labels[0] != 255
        pixels += int(valid.sum())
        with Image.open(resolve_data_path(ROOT,row["before_rgb_path"])) as a, Image.open(resolve_data_path(ROOT,row["after_rgb_path"])) as b:
            for s in sizes:
                inputs = base if s == 256 else paired_grid(a, b, s)[0]
                scores, _ = date_scores(model, torch.from_numpy(inputs)[None].to(device).float()/255)
                covers = F.interpolate(scores[0], size=(256,256), mode="bilinear", align_corners=False).argmax(1).cpu().numpy()
                accumulate(counts[s], bits_from_cover(*covers), truth, valid)
    return {s:metrics(counts[s],len(rows),pixels) for s in sizes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    origin = args.run/"best.pt"
    target = args.run/"selected.pt"
    if target.exists(): raise FileExistsError("A resolution was already selected in this run")
    model, size = load_pair_model(origin)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device, memory_format=torch.channels_last)
    rows = load_rows()
    val = score_sizes(model, [r for r in rows if r["split"]=="val"], [size,512,768], device)
    selected = max(val, key=lambda s:val[s]["macro_iou"])
    state = torch.load(origin, map_location="cpu", weights_only=True)
    state.update(size=selected, training_size=size)
    torch.save(state,target)
    selection = dict(validation=val, selected_input_size=selected, checkpoint_sha256=digest(target),
                     evaluation_grid=256, selection="Highest four-change macro IoU on validation, smaller size breaks ties")
    save_json(args.run/"resolution-selection.json",selection)
    print("Validation by input size:", {s:round(v["macro_iou"],4) for s,v in val.items()}, "selected",selected,flush=True)
    test = score_sizes(model, [r for r in rows if r["split"]=="test"], [selected], device)
    save_json(args.run/"selected-test.json", test[selected])
    print("Selected model test mIoU:",test[selected]["macro_iou"],flush=True)


if __name__ == "__main__":
    main()
