"""Export the vegetation bits of the pinned RGB model without changing its weights."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import shutil

import onnx
from onnx.external_data_helper import set_external_data

SOURCE_SHA = "6a2b2107f2283acadf6e49f7d9db3489cdf8ef59bce23b872a238afbaaf1ebce"


def export(source, dest):
    blob = source.read_bytes()
    if sha256(blob).hexdigest() != SOURCE_SHA:
        raise ValueError("Unexpected source model")
    model = onnx.load_model_from_string(blob)
    # The archived export adds water bits after the vegetation gain/loss sum.
    vegetation_sum = "/Add_output_0"
    required = {vegetation_sum}
    nodes = []
    for node in reversed(model.graph.node):
        if required.intersection(node.output):
            nodes.append(node)
            required.update(node.input)
    if not nodes or nodes[0].output[0] != vegetation_sum:
        raise ValueError("Missing vegetation output")
    nodes[0].output[0] = "bits"
    del model.graph.node[:]
    model.graph.node.extend(reversed(nodes))
    weights = [tensor for tensor in model.graph.initializer if tensor.name in required]
    dest.mkdir(parents=True, exist_ok=True)
    storage = dest / "encoder.bin"
    if source.resolve() != storage.resolve():
        shutil.copyfile(source, storage)
    for tensor in weights:
        if len(tensor.raw_data) < 1024:
            continue
        offset = blob.find(tensor.raw_data)
        if offset < 0:
            raise ValueError("Missing tensor bytes")
        set_external_data(tensor, storage.name, offset=offset, length=len(tensor.raw_data))
        tensor.ClearField("raw_data")
    del model.graph.initializer[:]
    model.graph.initializer.extend(weights)
    del model.graph.value_info[:]
    model.doc_string = "Vegetation gain and loss. External initializer SHA-256 " + SOURCE_SHA
    graph = dest / "model.onnx"
    onnx.save_model(model, graph)
    onnx.checker.check_model(str(graph))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.source, args.destination)
