"""Select three satellite change models on validation, then score their exact CPU releases on test."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import onnx
import segmentation_models_pytorch as smp
import torch
from torch import nn
from torch.nn import functional as F

from benchmark_pair_models import GRID, direction, inputs_for, net, restore
from fetch_pair_backbones import TRANSFER_SOURCES
from select_yolo_pair_grid import accumulate, metrics
from train_rgb_change_heads import ARCH, INPUT, RGBTransfer
from train_yolo_pair_change import INDEX, ROOT, date_scores, load_rows, save_json
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.yolo_pairs import bits_from_cover, digest, reference_pair

THRESHOLDS = (0., .55, .70, .85, .95)
NAMES = {"flair": "FLAIR ResNet34", "mobile": "MobileNetV3", "efficient": "EfficientNet-B0",
         "sentinel": "Sentinel-2 ResNet18", "imagenet": "ImageNet ResNet18", "yolo": "YOLO26n-sem",
         "flair-paired": "FLAIR ResNet34 (fine-tuned)", "flair-native": "FLAIR DeepLabV3"}
PREVIOUS = ROOT / "docs/research/hassan-gebril/results/paired-model-benchmark.json"
RULE = ("Maximize the harmonic mean of four-direction change IoU and pooled directional water F0.5 on "
        "validation. Break ties by lower dry-land water false alarm rate, then higher change IoU, "
        "then lower threshold and candidate order. Freeze three distinct checkpoints before test.")


class PreviousLogits(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, images):
        scores, _ = date_scores(self.model, images[None].float() / 255)
        return F.interpolate(scores[0], size=(GRID, GRID), mode="bilinear", align_corners=False)


class FlairLandCover(nn.Module):
    """Evaluate IGN's RGB segmenter on each date using its published normalization and class order."""

    def __init__(self, weights):
        super().__init__()
        if digest(weights) != TRANSFER_SOURCES["flair"][3]:
            raise ValueError("Unexpected FLAIR checkpoint")
        self.model = smp.DeepLabV3(encoder_name="resnet34", encoder_weights=None, classes=19)
        state = torch.load(weights, map_location="cpu", weights_only=True)
        prefix = "model.seg_model."
        self.model.load_state_dict({k[len(prefix):]: v for k, v in state.items() if k.startswith(prefix)}, strict=True)
        self.register_buffer("mean", torch.tensor([105.08, 110.87, 101.82]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([52.17, 45.38, 44.0]).view(1, 3, 1, 1))

    def forward(self, images):
        scores = self.model((images.float() - self.mean) / self.std)
        scores = F.interpolate(scores, size=(GRID, GRID), mode="bilinear", align_corners=False)
        # Zero-based source IDs. Drop all four disabled FLAIR classes. Both crops
        # and plowed fields map to the benchmark's agriculture/vegetation group.
        other = torch.logsumexp(scores[:, [0, 1, 2, 3, 13, 17]], dim=1)
        vegetation = torch.logsumexp(scores[:, 5:12], dim=1)
        water = torch.logsumexp(scores[:, [4, 12]], dim=1)
        return torch.stack((other, vegetation, water), dim=1)


def directional_bits(cover, water, threshold):
    a, b = cover.unbind(0)
    wet_a, wet_b = water.unbind(0)
    gain = (a != 2) & (b == 2) & (wet_b >= threshold) & (wet_a <= 1 - threshold)
    loss = (a == 2) & (b != 2) & (wet_a >= threshold) & (wet_b <= 1 - threshold)
    return (((a != 1) & (b == 1)).byte() + 2 * ((a == 1) & (b != 1)).byte()
            + 4 * gain.byte() + 8 * loss.byte())


class Release(nn.Module):
    def __init__(self, scorer, threshold):
        super().__init__()
        self.scorer = scorer
        self.threshold = threshold

    def forward(self, images):
        logits = self.scorer(images)
        return directional_bits(logits.argmax(1), logits.softmax(1)[:, 2], self.threshold)


class Counts:
    def __init__(self):
        self.counts = np.zeros((4, 3), np.int64)
        self.pixels = self.exact = self.pairs = 0
        self.dry = self.false_water = self.dry_pairs = self.dry_pair_pixels = self.dry_pair_false = 0
        self.directions = {"vegetation": 0, "water": 0}

    def add(self, bits, labels, fully_dry):
        valid = labels[0] != 255
        truth = bits_from_cover(*labels)
        accumulate(self.counts, bits, truth, valid)
        self.pixels += int(valid.sum())
        self.exact += int(((truth == bits) & valid).sum())
        self.pairs += 1
        dry = valid & (labels[0] != 2) & (labels[1] != 2)
        false_water = int((dry & ((bits & 12) != 0)).sum())
        self.dry += int(dry.sum())
        self.false_water += false_water
        if fully_dry:
            self.dry_pairs += 1
            self.dry_pair_pixels += int(valid.sum())
            self.dry_pair_false += false_water
        for name, gain, loss in (("vegetation", 1, 2), ("water", 4, 8)):
            self.directions[name] += int(direction(net(truth, valid, gain, loss)) == direction(net(bits, valid, gain, loss)))

    def result(self):
        summary = metrics(self.counts, self.pairs, self.pixels)
        tp, fp, fn = (int(n) for n in self.counts[2:].sum(0))
        fhalf = 1.25 * tp / max(1.25 * tp + fp + .25 * fn, 1)
        iou = summary["macro_iou"]
        return dict(**summary, exact_accuracy=self.exact / self.pixels, water_precision=tp / max(tp + fp, 1),
                    water_recall=tp / max(tp + fn, 1), water_f05=fhalf, direction_correct=self.directions,
                    dry_pixels=self.dry, dry_false_water=self.false_water, dry_fpr=self.false_water / max(self.dry, 1),
                    fully_dry_pairs=self.dry_pairs, fully_dry_pixels=self.dry_pair_pixels,
                    fully_dry_false_water=self.dry_pair_false, selection_score=2 * iou * fhalf / max(iou + fhalf, 1e-12))


def rank_key(result, threshold):
    return result["selection_score"], -result["dry_fpr"], result["macro_iou"], -threshold


def load_candidates(args, device):
    prior = json.loads(PREVIOUS.read_text())["candidates"]
    training = json.loads((args.heads / "training.json").read_text())
    if training["index_sha256"] != digest(INDEX):
        raise ValueError("Different training catalog")
    models, sizes, lineage = {}, {}, {}
    for name in NAMES:
        if name in ARCH:
            origin = TRANSFER_SOURCES[name]
            head = args.heads / f"{name}-head.pt"
            if digest(head) != training["sources"][name]["head_sha256"]:
                raise ValueError("Transfer head checksum mismatch")
            model = RGBTransfer(name, args.sources / f"{name}.pth")
            model.head.load_state_dict(torch.load(head, weights_only=True, map_location="cpu"))
            sizes[name] = INPUT
            lineage[name] = dict(source=f"https://huggingface.co/{origin[0]}/tree/{origin[1]}",
                                 upstream_sha256=origin[3], head_sha256=digest(head))
        elif name == "flair-paired":
            config = json.loads((args.flair_pair.parent / "config.json").read_text())
            if config["weights_sha256"] != TRANSFER_SOURCES["flair"][3] or config["source_index_sha256"] != digest(INDEX):
                raise ValueError("Unexpected FLAIR fine-tuning sources")
            native, epoch = restore(args.flair_pair)
            model = PreviousLogits(native)
            sizes[name] = INPUT
            lineage[name] = dict(source=config["pretrained_source"], checkpoint_sha256=digest(args.flair_pair),
                                 upstream_sha256=config["weights_sha256"], best_epoch=epoch, epochs=config["epochs"])
        elif name == "flair-native":
            origin = TRANSFER_SOURCES["flair"]
            model = FlairLandCover(args.sources / "flair.pth")
            sizes[name] = INPUT
            lineage[name] = dict(source=f"https://huggingface.co/{origin[0]}/tree/{origin[1]}",
                                 upstream_sha256=origin[3], segmentation_models_pytorch=smp.__version__)
        else:
            checkpoint = args.yolo if name == "yolo" else args.resnets / name / "best.pt"
            if digest(checkpoint) != prior[name]["checkpoint_sha256"]:
                raise ValueError(f"Unexpected prior checkpoint for {name}")
            model = PreviousLogits(restore(checkpoint)[0])
            sizes[name] = prior[name]["size"]
            lineage[name] = dict(source=prior[name]["training"]["pretrained_source"], checkpoint_sha256=digest(checkpoint))
        models[name] = model.eval().to(device)
    return models, sizes, lineage


@torch.inference_mode()
def evaluate(rows, models, sizes, thresholds, device, sessions=None):
    scores = {key: {t: Counts() for t in values} for key, values in thresholds.items()}
    for i, row in enumerate(rows):
        _, labels = reference_pair(ROOT, row, GRID)
        cover_counts = np.array(row["transition_counts"]).reshape(7, 7)
        fully_dry = (cover_counts[5].sum() + cover_counts[:, 5].sum()) == 0
        pairs = {s: inputs_for(row, s) for s in set(sizes.values())}
        for name, model in models.items():
            pair = pairs[sizes[name]]
            if sessions and name in sessions:
                bits = sessions[name].run(["bits"], {"images": pair.numpy()})[0]
                scores[name][thresholds[name][0]].add(bits, labels, fully_dry)
                continue
            logits = model(pair.to(device))
            cover, water = logits.argmax(1), logits.softmax(1)[:, 2]
            for threshold in thresholds[name]:
                bits = directional_bits(cover, water, threshold).cpu().numpy()
                scores[name][threshold].add(bits, labels, fully_dry)
        if (i + 1) % 30 == 0:
            print(f"{row['split']} {i + 1}/{len(rows)}", flush=True)
    return {k: {t: item.result() for t, item in values.items()} for k, values in scores.items()}


@torch.inference_mode()
def export(scorer, threshold, size, val, folder, scratch):
    folder.mkdir(parents=True, exist_ok=False)
    model = Release(scorer.cpu().eval(), threshold)
    a = inputs_for(val[0], size)
    b = inputs_for(next(row for row in val if row["aoi"] != val[0]["aoi"]), size)
    traced_path = scratch / f"{folder.name}.pt"
    traced = torch.jit.trace(model, a, check_trace=False)
    traced.save(str(traced_path))
    traced = torch.jit.load(str(traced_path)).eval()
    path = folder / "model.onnx"
    torch.onnx.export(traced, a, str(path), input_names=["images"], output_names=["bits"], opset_version=18, dynamo=False)
    onnx.checker.check_model(str(path))
    session = onnx_session(path)
    sample_masks = []
    differences = []
    for pair in (a, b, b.flip(0), b[:1].repeat(2, 1, 1, 1)):
        expected = model(pair).numpy()
        actual = session.run(["bits"], {"images": pair.numpy()})[0]
        assert np.array_equal(expected, traced(pair).numpy())
        differences.append(int(np.count_nonzero(actual != expected)))
        if differences[-1] > GRID**2 * .0005:
            raise ValueError(f"Export changed too many cells: {differences}")
        sample_masks.append(actual)
    original, reverse, identical = sample_masks[1:]
    reversed_bits = ((original & 5) << 1) + ((original & 10) >> 1)
    if np.any(identical) or not np.array_equal(reverse, reversed_bits):
        raise ValueError("Temporal swap or identical-image invariant failed")
    times = []
    for _ in range(5):
        start = time.perf_counter()
        session.run(["bits"], {"images": a.numpy()})
        times.append(1000 * (time.perf_counter() - start))
    source = digest(traced_path)
    save_json(folder / "onnx-manifest.json", dict(source_sha256=source, sha256=digest(path),
              opset=18, parity_cells_per_case=GRID**2, differing_cells=differences))
    return session, source, float(np.median(times))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("sources", "heads", "resnets", "yolo", "out"):
        parser.add_argument("--" + arg, required=True, type=Path)
    parser.add_argument("--flair-pair", required=True, type=Path)
    parser.add_argument("--resume", action="store_true", help="Reuse the frozen validation selection and verified exports")
    parser.add_argument("--allow-unverified-quality", action="store_true")
    args = parser.parse_args()
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    args.out.mkdir(parents=True, exist_ok=args.resume)
    torch.set_num_threads(2)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    models, sizes, lineage = load_candidates(args, device)
    rows = load_rows()
    val = [r for r in rows if r["split"] == "val"]
    selection = args.out / "selection.json"
    if args.resume and selection.exists():
        frozen = json.loads(selection.read_text())
        if (frozen["sources"] != lineage or frozen["sizes"] != sizes or frozen["rule"] != RULE
                or frozen["index_sha256"] != digest(INDEX)):
            raise ValueError("Checkpoint or benchmark changed after validation")
        choices, ranking = frozen["thresholds"], frozen["ranking"]
    else:
        validation = evaluate(val, models, sizes, {k: THRESHOLDS for k in models}, device)
        choices = {k: max(v, key=lambda t: rank_key(v[t], t)) for k, v in validation.items()}
        ranking = sorted(models, key=lambda k: rank_key(validation[k][choices[k]], choices[k]), reverse=True)
        frozen = dict(rule=RULE, index_sha256=digest(INDEX), thresholds=choices, ranking=ranking, validation=validation,
                      sources=lineage, sizes=sizes, validation_locations=len({r["aoi"] for r in val}))
        save_json(selection, frozen)
    print("Frozen validation order:", ranking, flush=True)
    releases = args.out / "release"
    artifacts, sessions = {}, {}
    for name in ranking[:3]:
        model_id = f"change-{name}-v2"
        folder = releases / model_id
        if args.resume and (folder / "onnx-manifest.json").exists():
            meta = json.loads((folder / "onnx-manifest.json").read_text())
            source = digest(args.out / f"{model_id}.pt")
            if meta["source_sha256"] != source or meta["sha256"] != digest(folder / "model.onnx"):
                raise ValueError("Saved export checksum mismatch")
            session = onnx_session(folder / "model.onnx")
            sample = inputs_for(val[0], sizes[name]).numpy()
            session.run(["bits"], {"images": sample})
            times = []
            for _ in range(5):
                start = time.perf_counter()
                session.run(["bits"], {"images": sample})
                times.append(1000 * (time.perf_counter() - start))
            elapsed = float(np.median(times))
        else:
            session, source, elapsed = export(models[name], choices[name], sizes[name], val, folder, args.out)
        sessions[name] = session
        artifacts[name] = dict(model_id=model_id, sha256=source, input_size=sizes[name], output_size=GRID,
                               water_threshold=choices[name], median_cpu_ms=elapsed, **lineage[name])
        print("Exported", model_id, flush=True)
    # Frozen finalists run through the same CPU ONNX implementation used by the web service.
    test = [r for r in rows if r["split"] == "test"]
    # Persist each completed candidate so an interrupted CPU run can resume without refitting.
    sessions["prototype"] = onnx_session(ROOT / "models/paired-land-cover-v1/model.onnx")
    result = {}
    for name in [*ranking, "prototype"]:
        target = args.out / f"test-{name}.json"
        if args.resume and target.is_file():
            result[name] = json.loads(target.read_text())
            continue
        size = sizes["sentinel"] if name == "prototype" else sizes[name]
        threshold = choices.get(name, 0.)
        scored = evaluate(test, {name: models.get(name)}, {name: size}, {name: [threshold]}, device, sessions)
        result[name] = scored[name][threshold]
        save_json(target, result[name])
        print("Scored", name, flush=True)
    baseline = result.pop("prototype")
    report = dict(**frozen, dataset="DynamicEarthNet compressed RGB", test=result, deployed_v1=baseline,
                  test_locations=len({r["aoi"] for r in test}), training=json.loads((args.heads / "training.json").read_text()))
    save_json(args.out / "benchmark.json", report)
    options = []
    for name, item in artifacts.items():
        score = result[name]
        item["benchmark"] = dict(dataset=report["dataset"], test_pairs=score["pairs"], test_locations=report["test_locations"],
                                 change_miou=score["macro_iou"], exact_pixel_accuracy=score["exact_accuracy"],
                                 water_precision=score["water_precision"], water_recall=score["water_recall"],
                                 dry_land_false_alarm_rate=score["dry_fpr"], direction_correct=score["direction_correct"],
                                 class_iou={k: v["iou"] for k, v in score["classes"].items()})
        save_json(releases / item["model_id"] / "manifest.json", item)
        options.append({"id": item["model_id"], "label": NAMES[name]})
    save_json(releases / "catalog.json", dict(default=options[0]["id"], models=options))
    print("Test results:", [(k, round(result[k]["macro_iou"], 4), round(result[k]["dry_fpr"], 4)) for k in ranking], flush=True)


if __name__ == "__main__":
    main()
