"""Probe the existing per-date semantic logits on the frozen Xinjiang transfer benchmark."""

import numpy as np
from city_round_data import ROOT, save
from followup_ablation import DATA
import check_water_transfer as transfer
import onnx
import onnxruntime as ort
from nvip_imagery.yolo_pairs import paired_grid


def semantic_session():
    graph = onnx.load(ROOT / "models/rgb-change-v3/model.onnx")
    (name,) = [n.output[0] for n in graph.graph.node if n.op_type == "Softmax"]
    graph.graph.output.append(
        onnx.helper.make_tensor_value_info(
            name, onnx.TensorProto.FLOAT, [2, 3, 256, 256]
        )
    )
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    return ort.InferenceSession(
        graph.SerializeToString(), options, providers=["CPUExecutionProvider"]
    ), name


def classes(head, a, b):
    model, name = head
    result = model.run(
        [name],
        {
            "before": a.transpose(2, 0, 1)[None].copy(),
            "after": b.transpose(2, 0, 1)[None].copy(),
        },
    )[0]
    assert result.shape == (2, 3, 256, 256) and np.allclose(result.sum(1), 1, atol=1e-5)
    return result.argmax(1)


def main():
    head = semantic_session()
    transfer.ROOT = DATA
    rows = []
    for row in transfer.select_rows():
        a, b, label, valid = transfer.load_case(row)
        grid, obs, _ = paired_grid(a, b, 256)
        old, new = classes(head, *grid.transpose(0, 2, 3, 1))
        valid = valid & obs
        rec = {"pair": row["pair_id"], "group": row["spatial_group"]}
        for k, p, t in [
            ("gain", (old != 2) & (new == 2), label == 5),
            ("loss", (old == 2) & (new != 2), np.isin(label, [8, 9])),
        ]:
            rec[k] = [
                int((p & t & valid).sum()),
                int((p & ~t & valid).sum()),
                int((~p & t & valid).sum()),
            ]
        rows.append(rec)
    save(
        "water-probe",
        dict(
            method="Frozen v3 per-date 3-class argmax; no retraining, unwarped source grid, common validity.",
            pairs=rows,
            totals={
                k: np.sum([r[k] for r in rows], axis=0).tolist()
                for k in ("gain", "loss")
            },
        ),
    )


if __name__ == "__main__":
    main()
