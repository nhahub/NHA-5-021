"""Evaluate existing offline weights in both date orders without refitting."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from train_high_resolution_buildings import UNet, evaluate


class Reversible(torch.nn.Module):
    """Average all gain logits with the corresponding loss logits in reversed time."""

    def __init__(self, models, reverse=True):
        super().__init__()
        self.models = torch.nn.ModuleList(models)
        self.reverse = reverse

    def forward(self, a, b):
        values = []
        for net in self.models:
            values.append(net(a, b))
            if self.reverse:
                values.append(net(b, a)[:, [0, 2, 1]])
        return torch.stack(values).mean(0)


def run(root, results, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    report = json.loads(results.read_bytes())
    cache = root / "silver/processed"
    index = (cache / "index.json").read_bytes()
    if hashlib.sha256(index).hexdigest() != report["index_sha256"]:
        raise ValueError("Unexpected development index")
    pools = {"s2looking": [], "levir": []}
    for r in json.loads(index)["rows"]:
        if r["split"] == "val":
            pools[r["source"]].append((np.load(cache / (r["key"] + ".npy"), allow_pickle=False), None))
    output_rows = []
    for arm in ("direction", "mixed"):
        weights = [r for r in report["results"] if r["arm"] == arm]
        if sorted(r["seed"] for r in weights) != [41, 42, 43]:
            raise ValueError("Incomplete three-seed fit")
        nets = []
        for row in weights:
            file = root / f"{arm}-{row['seed']}.pt"
            if hashlib.sha256(file.read_bytes()).hexdigest() != row["weights_sha256"]:
                raise ValueError("Checkpoint mismatch")
            net = UNet(True)
            net.load_state_dict(torch.load(file, map_location="cpu", weights_only=True))
            nets.append(net.to(device).eval())
        for reverse in (False, True):
            ensemble = Reversible(nets, reverse).eval()
            scores = {k: evaluate(ensemble, v, device, k == "levir") for k, v in pools.items()}
            output_rows.append({"arm": arm, "reverse": reverse, **scores})
            print(
                arm,
                reverse,
                scores["s2looking"]["directional_f1"],
                scores["s2looking"]["loss"]["recall"],
                flush=True,
            )
    output.write_text(
        json.dumps(
            {"development_only": True, "index_sha256": report["index_sha256"], "results": output_rows},
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "results", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.root, args.results, args.output)
