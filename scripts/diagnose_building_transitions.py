"""Offline Landsat-SCD building transition diagnostic. Uses only validation rows."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from nvip_imagery.landsat_scd import CLASSES, checked_pair_mask
from nvip_imagery.input_contracts import require_benchmark_acknowledgement
from nvip_imagery.data_paths import resolve_data_path


def building_ids(labels):
    if np.any((labels < 0) | (labels >= len(CLASSES))):
        raise ValueError('Unknown class')
    return np.array([0, 0, 1, 0, 1, 0, 2, 2, 0, 0], dtype=np.uint8)[labels]


def select(rows):
    chosen = []
    for group in ('00', '01', '02'):
        eligible = [r for r in rows if r['split'] == 'validation' and r['spatial_group'] == group]
        eligible.sort(key=lambda r: hashlib.sha256(('building-audit-' + r['pair_id']).encode()).digest())
        if len(eligible) < 12:
            raise ValueError('Missing validation group')
        chosen.extend(eligible[:12])
    return chosen


def summarize(matrix):
    def ratio(a, b):
        return float(a / b) if b else None
    result = {'matrix': matrix.tolist(), 'stable_false_rate': ratio(matrix[0, 1:].sum(), matrix[0].sum())}
    for i, label in enumerate(['gain', 'loss'], 1):
        tp, predicted, total = matrix[i, i], matrix[:, i].sum(), matrix[i].sum()
        result[label] = dict(precision=ratio(tp, predicted), recall=ratio(tp, total),
                             f1=ratio(2 * tp, predicted + total), iou=ratio(tp, predicted + total - tp))
    return result


def main(args):
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    import torch
    from PIL import Image
    from nvip_imagery.spatial_change import SmallChangeUNet, paired_input
    torch.set_num_threads(1)
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    path = ROOT / 'docs/research/hassan-gebril/results/landsat-spatial-v2.json'
    ref = json.loads(path.read_bytes())['metrics']
    weights = args.archive / 'output/landsat-scd-spatial/best-model.pt'
    if hashlib.sha256(weights.read_bytes()).hexdigest() != ref['model_sha256']:
        raise ValueError('Checkpoint mismatch')
    net = SmallChangeUNet()
    net.load_state_dict(torch.load(weights, map_location='cpu', weights_only=True))
    net.to(device).eval()
    manifest = ROOT / 'data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl'
    selected = select([json.loads(line) for line in manifest.read_bytes().splitlines()])
    old = np.zeros((3, 3), dtype=np.int64)
    for i, a in enumerate(building_ids(np.arange(10))):
        for j, b in enumerate(building_ids(np.arange(10))):
            old[a, b] += int(ref['confusion_matrix'][i][j])
    matrices = {k:np.zeros_like(old) for k in ['forward', 'reverse_gain_as_loss', 'identical', 'shift2']}
    result = dict(development_only=True, checkpoint=ref['model_sha256'], device=device,
                  manifest=hashlib.sha256(manifest.read_bytes()).hexdigest(), archived_validation=summarize(old),
                  sample=[r['pair_id'] for r in selected])
    with torch.inference_mode():
        for i, row in enumerate(selected):
            arrays = []
            for field, key in [('before','A'), ('after','B'), ('label','label'), ('valid_mask',None)]:
                file = resolve_data_path(args.archive, row[field + '_path'])
                if key and hashlib.sha256(file.read_bytes()).hexdigest() != row['sha256'][key]:
                    raise ValueError('Input digest mismatch')
                with Image.open(file) as img:
                    arrays.append(np.asarray(img).copy())
            a, b, labels, mask = arrays
            valid = checked_pair_mask(*arrays)
            valid[:32] = valid[-32:] = False
            valid[:, :32] = valid[:, -32:] = False
            truth = building_ids(labels)
            shifted = np.roll(a, 2, axis=1)
            both = valid & np.roll(valid, 2, axis=1)
            inputs = np.stack([paired_input(a,b,valid), paired_input(b,a,valid),
                               paired_input(a,a,valid), paired_input(a,shifted,both)])
            raw = net(torch.from_numpy(inputs).to(device)).argmax(1).cpu().numpy()
            forward, backward, identical, moved = building_ids(raw)
            # Reversing a gain provides a hypothesis of loss. Opposing votes cancel.
            symmetric = np.where((forward == 1) & (backward != 1), 1,
                                 np.where((backward == 1) & (forward != 1), 2, 0))
            for key, guess in zip(matrices, [forward, symmetric, identical, moved]):
                keep = both if key == 'shift2' else valid
                actual = np.zeros_like(truth) if key in ('identical', 'shift2') else truth
                matrices[key] += np.bincount((3 * actual + guess)[keep], minlength=9).reshape(3, 3)
            if i % 12 == 11:
                print('Checked', i+1, flush=True)
    result['sample_metrics'] = {k:summarize(m) for k,m in matrices.items()}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(result['sample_metrics'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--allow-unverified-quality', action='store_true')
    main(p.parse_args())
