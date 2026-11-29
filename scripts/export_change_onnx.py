"""Export the released two-date model for CPU serving and verify its masks."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import onnx
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.change_prediction import DEFAULT_RELEASE, onnx_session
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.yolo_pairs import digest, paired_grid


def benchmark_parity(model, session, size, grid, data_root, expected_pairs):
    catalog = ROOT / "data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl"
    rows = (json.loads(line) for line in catalog.read_text(encoding="utf-8").splitlines())
    pairs = [row for row in rows if row["split"] == "test" and row["status"] == "eligible_for_benchmark_experiment"]
    if len(pairs) != expected_pairs:
        raise ValueError("The held-out catalog differs from the released benchmark")

    exact_masks = different_pixels = 0
    for row in pairs:
        with Image.open(resolve_data_path(data_root, row["before_rgb_path"])) as before, \
             Image.open(resolve_data_path(data_root, row["after_rgb_path"])) as after:
            images = paired_grid(before, after, size)[0]
        expected = model(torch.from_numpy(images)).numpy()
        actual = session.run(["bits"], {"images": images})[0]
        difference = int(np.count_nonzero(actual != expected))
        exact_masks += difference == 0
        different_pixels += difference
    return {"pairs": len(pairs), "exact_masks": exact_masks, "different_pixels": different_pixels,
            "total_pixels": len(pairs) * grid**2}


def export(release, output, benchmark_root=None):
    metadata = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    weights = release / "model.pt"
    if digest(weights) != metadata["sha256"]:
        raise ValueError("TorchScript source checksum does not match the release")

    torch.set_num_threads(1)
    model = torch.jit.load(str(weights), map_location="cpu").eval()
    size = metadata["input_size"]
    examples = ROOT / "AI/static/examples"
    with Image.open(examples / "satellite-2018.jpg") as before, Image.open(examples / "satellite-2019.jpg") as after:
        example = paired_grid(before, after, size)[0]
    rng = np.random.default_rng(42)
    random_pair = rng.integers(0, 256, (2, 3, size, size), dtype=np.uint8)
    cases = (example, example[::-1].copy(), np.repeat(example[:1], 2, axis=0), random_pair)

    onnx_file = output / "model.onnx"
    with torch.no_grad():
        torch.onnx.export(
            model, torch.from_numpy(example), str(onnx_file), dynamo=False,
            opset_version=18, input_names=["images"], output_names=["bits"],
        )
    onnx.checker.check_model(str(onnx_file))
    session = onnx_session(onnx_file)
    with torch.inference_mode():
        for index, images in enumerate(cases, start=1):
            expected = model(torch.from_numpy(images)).numpy()
            actual = session.run(["bits"], {"images": images})[0]
            np.testing.assert_array_equal(actual, expected, err_msg=f"Mask parity case {index}")

    export_metadata = {
        "source_sha256": metadata["sha256"],
        "sha256": digest(onnx_file),
        "opset": 18,
        "parity_cases": len(cases),
    }
    if benchmark_root is not None:
        with torch.inference_mode():
            export_metadata["held_out_parity"] = benchmark_parity(
                model, session, size, metadata["output_size"], benchmark_root, metadata["benchmark"]["test_pairs"],
            )
        print("Held-out parity:", export_metadata["held_out_parity"])
    (output / "onnx-manifest.json").write_text(json.dumps(export_metadata, indent=2) + "\n", encoding="utf-8")
    print(f"ONNX masks matched exactly on {len(cases)} cases. {onnx_file.stat().st_size:,} bytes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=DEFAULT_RELEASE)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--benchmark-root", type=Path, help="Checkout containing the local DynamicEarthNet RGB inputs")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    export(args.release, args.output, args.benchmark_root)
