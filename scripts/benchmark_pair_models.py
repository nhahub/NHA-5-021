"""Select a paired change model on validation regions, then measure all finalists on the common test grid."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

from select_yolo_pair_grid import accumulate, metrics, score_sizes
from train_yolo_pair_change import ROOT, INDEX, date_scores, load_rows, new_model, save_json
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.paired_resnet import PairedResNet
from nvip_imagery.yolo_pairs import CONFIG_NAME, bits_from_cover, digest, paired_grid, reference_pair

GRID = 256
SIZES = (256, 512, 768)
MODEL_ID = "paired-land-cover-v1"


def restore(path):
    state = torch.load(path, map_location="cpu", weights_only=True)
    if state["architecture"] == CONFIG_NAME:
        model = new_model()
    elif state["architecture"] == "paired-resnet18-v1":
        model = PairedResNet()
    elif state["architecture"] == "paired-flair-resnet34-v1":
        model = PairedResNet(flair=True)
    else:
        raise ValueError("Unknown model architecture")
    model.load_state_dict(state["model"])
    return model.eval(), state["epoch"]


class ReleaseModel(torch.nn.Module):
    """Single uint8 RGB pair [2,3,size,size] to a 256-square directional bitmask."""

    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, pair):
        scores, _ = date_scores(self.model, pair[None].float() / 255)
        covers = F.interpolate(scores[0], size=(GRID, GRID), mode="bilinear", align_corners=False).argmax(1)
        a, b = covers.unbind(0)
        return (((a != 1) & (b == 1)).byte() + 2 * ((a == 1) & (b != 1)).byte()
                + 4 * ((a != 2) & (b == 2)).byte() + 8 * ((a == 2) & (b != 2)).byte())


def inputs_for(row, size):
    with Image.open(resolve_data_path(ROOT, row["before_rgb_path"])) as a, Image.open(resolve_data_path(ROOT, row["after_rgb_path"])) as b:
        return torch.from_numpy(paired_grid(a, b, size)[0])


def net(bits, valid, gain, loss):
    return 100 * (int(((bits & gain != 0) & valid).sum()) - int(((bits & loss != 0) & valid).sum())) / int(valid.sum())


def direction(share):
    return 0 if abs(share) <= .25 else int(np.sign(share))


def location_intervals(candidates, winner):
    """Resample complete locations together for all models to preserve paired comparisons."""
    locations = sorted(candidates[winner]["test"]["location_counts"])
    rng = np.random.default_rng(42)
    draws = rng.integers(len(locations), size=(2000, len(locations)))
    scores = {}
    for name, info in candidates.items():
        region = info["test"]["location_counts"]
        totals = np.array([region[k] for k in locations])[draws].sum(axis=1)
        union = totals.sum(axis=2)
        iou = np.divide(totals[:, :, 0], union, out=np.full(union.shape, np.nan), where=union > 0)
        scores[name] = np.nanmean(iou, axis=1)
    return {k:dict(macro_iou_95pct=np.quantile(v, [.025, .975]).tolist(),
                   winner_minus_candidate_95pct=np.quantile(scores[winner] - v, [.025, .975]).tolist())
            for k,v in scores.items()}


@torch.inference_mode()
def evaluate_final(model, rows, size, device):
    counts = np.zeros((4, 3), dtype=np.int64)
    total = exact = unchanged = 0
    directions = {kind:dict(correct=0, always_stable_correct=0, absolute_error_pp=0.)
                  for kind in ("vegetation", "water")}
    by_location = {}
    for row in rows:
        base, labels = reference_pair(ROOT, row, GRID)
        inputs = torch.from_numpy(base) if size == GRID else inputs_for(row, size)
        bits = model(inputs.to(device)).cpu().numpy()
        truth = bits_from_cover(*labels)
        valid = labels[0] != 255
        count = np.zeros_like(counts)
        accumulate(count, bits, truth, valid)
        counts += count
        by_location.setdefault(row["aoi"], np.zeros_like(counts))[:] += count
        total += int(valid.sum())
        exact += int(((bits == truth) & valid).sum())
        unchanged += int(((truth == 0) & valid).sum())
        for name, gain, loss in (("vegetation", 1, 2), ("water", 4, 8)):
            predicted, reference = net(bits, valid, gain, loss), net(truth, valid, gain, loss)
            stats = directions[name]
            stats["correct"] += int(direction(predicted) == direction(reference))
            stats["always_stable_correct"] += int(direction(reference) == 0)
            stats["absolute_error_pp"] += abs(predicted - reference)
    for stats in directions.values():
        stats["mean_absolute_error_pp"] = stats.pop("absolute_error_pp") / len(rows)
    result = metrics(counts, len(rows), total)
    f1 = [2 * tp / (2 * tp + fp + fn) for tp, fp, fn in counts if 2 * tp + fp + fn]
    result.update(exact_change_accuracy=exact / total, always_unchanged_accuracy=unchanged / total,
                  macro_f1=float(np.mean(f1)), net_direction=directions,
                  location_counts={k:v.tolist() for k,v in by_location.items()})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("yolo", "sentinel", "imagenet", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(4)
    rows = load_rows()
    val = [r for r in rows if r["split"] == "val"]
    paths = {name:getattr(args, name) for name in ("yolo", "sentinel", "imagenet")}
    results = {}
    for name, path in paths.items():
        model, epoch = restore(path)
        scores = score_sizes(model.to(device, memory_format=torch.channels_last), val, SIZES, device)
        size = max(SIZES, key=lambda s:(scores[s]["macro_iou"], -s))
        results[name] = dict(epoch=epoch, checkpoint_sha256=digest(path), size=size,
                             validation_miou={s:r["macro_iou"] for s,r in scores.items()})
        config = json.loads((path.parent / "config.json").read_text())
        history = json.loads((path.parent / "history.json").read_text())
        results[name].update(training=config, history=[
            dict(epoch=e["epoch"], loss=e["loss"], validation_miou=e["validation"]["macro_iou"])
            for e in history])
        print(name, results[name]["validation_miou"], "selected size", size, flush=True)
        del model
    winner = max(results, key=lambda k:(results[k]["validation_miou"][results[k]["size"]], -results[k]["size"]))
    selection = dict(winner=winner, candidates=results, index_sha256=digest(INDEX), evaluation_grid=GRID,
                     rule="Highest validation mean IoU of four change directions; smaller input then listed candidate order breaks ties.")
    save_json(out / "selection.json", selection)
    print("Validation selection frozen:", winner, flush=True)
    test = [r for r in rows if r["split"] == "test"]
    model, _ = restore(paths[winner])
    release = ReleaseModel(model).eval()
    sample = inputs_for(val[0], results[winner]["size"])
    with torch.inference_mode():
        traced = torch.jit.trace(release, sample)
        traced.save(str(out / "model.pt"))
        shipped = torch.jit.load(str(out / "model.pt"), map_location="cpu").eval()
        # Exercise serialization and temporal ordering on an independent validation location.
        second = inputs_for(next(r for r in val if r["aoi"] != val[0]["aoi"]), results[winner]["size"])
        for x in (sample, second, second.flip(0), second[:1].repeat(2,1,1,1)):
            if not torch.equal(shipped(x), release(x)):
                raise ValueError("Export disagrees with native CPU prediction")
        times = []
        for _ in range(10):
            start = time.perf_counter()
            shipped(second)
            times.append(1000 * (time.perf_counter() - start))
    manifest = dict(
        model_id=MODEL_ID, candidate=winner, sha256=digest(out / "model.pt"), bytes=(out / "model.pt").stat().st_size,
        format="TorchScript", input_size=results[winner]["size"], output_size=GRID,
        input="uint8 [2,3,S,S], earlier then later, RGB", output="uint8 [256,256] directional bits before QA masking",
        environment=str(torch.__version__), cpu_threads=4, median_warm_forward_ms=float(np.median(times)),
        validation_native_export_exact_matches=4, pretrained_source=results[winner]["training"]["pretrained_source"])
    for name, info in results.items():
        if name == winner:
            # Score the exact serialized artifact and CPU path used by the website.
            test_model, test_device = shipped, "cpu"
        else:
            model, _ = restore(paths[name])
            test_model, test_device = ReleaseModel(model.to(device, memory_format=torch.channels_last)).eval(), device
        info["test"] = evaluate_final(test_model, test, info["size"], test_device)
        print(name, "test mIoU", info["test"]["macro_iou"], flush=True)
    selection.update(model_id=MODEL_ID, artifact_sha256=digest(out/"model.pt"),
                     location_bootstrap=location_intervals(results, winner),
                     torch=str(torch.__version__), locations={s:len({r["aoi"] for r in rows if r["split"]==s})
                                                             for s in ("train","val","test")})
    selected_test = results[winner]["test"]
    manifest["benchmark"] = dict(dataset="DynamicEarthNet (compressed RGB)", test_pairs=selected_test["pairs"],
                                 test_locations=selection["locations"]["test"], change_miou=selected_test["macro_iou"],
                                 exact_pixel_accuracy=selected_test["exact_change_accuracy"],
                                 direction_correct={k:v["correct"] for k,v in selected_test["net_direction"].items()})
    save_json(out / "manifest.json", manifest)
    save_json(out / "benchmark.json", selection)


if __name__ == "__main__":
    main()
