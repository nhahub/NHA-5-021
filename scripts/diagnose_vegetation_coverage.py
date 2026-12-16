"""Development-only vegetation coverage experiment. Never opens the held-out city files."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import evaluate_vegetation_unets as base
import numpy as np
import torch
from evaluate_vegetation_unets import counts, data, predict, tensor, train, warp
from PIL import Image


def errors(bits, truth, support, masks):
    """Distance to a reference boundary on either date, Chebyshev distance in grid cells."""
    kernel = np.ones((5, 5), np.uint8)
    edge = np.logical_or.reduce([cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_GRADIENT, kernel) > 0
                                 for m in masks])
    reported = np.where(support, bits & 3, 0)
    missing = (truth != 0) & (reported == 0)
    false = (truth == 0) & (reported != 0)
    wrong = (truth != 0) & (reported != 0) & (truth != reported)
    return [int(x.sum()) for x in (missing, missing & edge, missing & ~support, false, false & edge,
                                    wrong, truth != 0, (truth != 0) & edge, edge & (truth == 0))]


def check(cohort, extra):
    base.inspect_groups(cohort)
    if (len(extra) != len(set(extra)) or not set(cohort['train']) <= set(extra)
            or set(map(data.city, extra)) != set(map(data.city, cohort['train']))
            or set(map(data.city, extra)) & set(map(data.city, cohort['test']))):
        raise ValueError("Expansion must stay within training cities")


def main(root, output, boundaries=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cohort = data.read(root / 'cohorts.json')
    extra = data.read(root / 'expanded-training.json')
    check(cohort, extra)
    seen, digest = {}, hashlib.sha256()
    for partition, names in [('train', extra), ('test', cohort['validation'])]:
        for name in names:
            for fn in [name, name.replace('_2019_', '_2024_')]:
                img = root / partition / fn
                key = data.sha(img)
                if seen.setdefault(key, partition) != partition:
                    raise ValueError('Shared observation across partitions')
                digest.update((fn + key + data.sha(img.with_name('m_' + fn))).encode())
    report = {'development_only': True, 'torch': torch.__version__, 'device': device,
                  'reference_sha256': data.sha(root / 'cohorts.json'), 'expanded_sha256': data.sha(root / 'expanded-training.json'),
                  'input_sha256': digest.hexdigest(), 'train_cities': len(set(map(data.city, extra))),
                  'validation_cities': len(cohort['validation']), 'results': []}
    catalog = base.ChangeModelCatalog()
    pipeline = catalog.select(catalog.default).pipeline
    panels, city_rows = [], {}
    for name, panel, a, b, truth in base.cases(root / 'test', cohort['validation']):
        bits, valid, _, info, reason = pipeline.run(Image.fromarray(a), Image.fromarray(b))
        shift = info["shift_px"]
        second = warp(b, *shift) if info["mode_used"] == "registered_predicted" and shift is not None else b
        pair = tensor([a, np.where(valid[..., None], second, a)], device)
        masks = data.images(root / 'test', name)[1] if panel == 'observed' else None
        panels.append((data.city(name), panel, pair, truth, masks, valid, reason, bits))

    def score(arm, net=None, seed=None, n=None, epochs=None):
        rows, err, controls, answered = {}, [], {}, 0
        for city, group, pair, truth, masks, valid, reason, prod in panels:
            bits = np.zeros_like(truth) if reason else (predict(net, pair) if net else prod)
            if group != 'observed':
                ctrl = controls.setdefault(group, {'answered': 0, 'false_pixels': 0})
                ctrl['answered'] += int(reason is None)
                ctrl['false_pixels'] += int(((bits & 3 != 0) & valid).sum())
                continue
            answered += int(reason is None)
            c = counts(bits, truth, np.ones_like(valid, bool), valid)
            rows[city] = np.array(c['gain'] + c['loss'] + c['localization'] + c['stable'])
            err.append(errors(bits, truth, valid, masks))
        assert len(rows) == len(cohort['validation'])
        city_rows.setdefault(arm, []).append(rows)
        diagnostic = dict(zip(('missed','missed_near_edge','missed_unsupported','false','false_near_edge',
                               'reversed','changed','changed_near_edge','stable_near_edge'),
                               np.sum(err, axis=0).tolist()))
        report['results'].append({'arm': arm, 'seed': seed, 'train_pairs': n, 'epochs': epochs, 'answered': answered,
            'controls': controls, 'metrics': base.metrics(list(rows.values())), 'errors': diagnostic,
            'cities': {k:v.tolist() for k,v in rows.items()}})
        print(arm, seed, report['results'][-1]['metrics']['directional_f1'], diagnostic, flush=True)

    score('production')
    experiments = [('original', cohort['train'], 24), ('expanded', extra, 8), ('longer', extra, 24)]
    if boundaries:
        from train_vegetation_boundaries import Consensus, train_edge
        experiments = [('expanded', extra, 8), ('edge', extra, 8), ('edge_temporal', extra, 8)]
    for arm, names, epochs in experiments:
        rec = [data.images(root / 'train', n) for n in names]
        images = tensor([a for pair, _ in rec for a in pair], device).view(-1, 2, 3, 256, 256)
        masks = torch.from_numpy(np.asarray([m for _, m in rec])).to(device)
        models = []
        for seed in data.SEEDS:
            net = (train_edge(images, masks, seed, epochs, arm == 'edge_temporal')
                   if arm.startswith('edge') else train(images, masks, False, seed, epochs))
            score(arm, net, seed, len(names), epochs)
            if boundaries:
                models.append(net)
        if boundaries:
            score(arm + '_ensemble', Consensus(models), None, len(names), epochs)
            score(arm + '_flips', Consensus(models, True), None, len(names), epochs)
    report['f1_delta_95_vs_production'] = base.paired_intervals(city_rows)
    reference = experiments[0][0]
    report['f1_delta_95_vs_' + reference] = base.paired_intervals(
        dict(production=city_rows[reference], **{k:v for k,v in city_rows.items() if k not in ("production",reference)}))
    output.write_text(json.dumps(report, indent=1, allow_nan=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--boundaries',action='store_true')
    args = cli.parse_args()
    main(args.root, args.output, args.boundaries)
