"""Development-only building change U-Net. No website weights or held-out data."""
import argparse
import hashlib
import json

from diagnose_building_transitions import (
    ROOT, Path, np, building_ids, checked_pair_mask, require_benchmark_acknowledgement,
    resolve_data_path, select, summarize,
)


def reverse(labels):
    return np.where(labels == 1, 2, np.where(labels == 2, 1, labels)).astype('uint8')


def choose_training(rows):
    chosen = []
    for group in ('10', '11', '12'):
        pool = [r for r in rows if r['split'] == 'train' and r['spatial_group'] == group]
        ordered = sorted(pool, key=lambda r: hashlib.sha256(('building-fit-' + r['pair_id']).encode()).digest())
        if len(ordered) < 36:
            raise ValueError('Missing training pairs')
        chosen.extend(ordered[:36])
    return chosen


def read(archive, row):
    from PIL import Image
    arrays = []
    for field, key in [('before','A'), ('after','B'), ('label','label'), ('valid_mask',None)]:
        file = resolve_data_path(archive, row[field + '_path'])
        if key and hashlib.sha256(file.read_bytes()).hexdigest() != row['sha256'][key]:
            raise ValueError('Archive mismatch')
        with Image.open(file) as img:
            arrays.append(np.asarray(img).copy())
    valid = checked_pair_mask(*arrays)
    valid[:32] = valid[-32:] = False
    valid[:, :32] = valid[:, -32:] = False
    label = building_ids(arrays[2])
    label[~valid] = 255
    return arrays[0], arrays[1], label


def batch(pool, rng, balanced=False):
    from nvip_imagery.spatial_change import paired_input
    xs, ys = [], []
    for i in range(8):
        a, b, y, changed, any_valid = pool[rng.integers(len(pool))]
        candidates = changed if i < 3 and changed.size else any_valid
        cy, cx = divmod(int(rng.choice(candidates)), y.shape[1])
        top, left = np.clip([cy-48, cx-48], 0, np.array(y.shape)-96)
        a, b, y = (x[top:top+96, left:left+96] for x in (a,b,y))
        if rng.random() < .5:
            a, b, y = b, a, reverse(y)
        if i == 7 and not balanced:
            b = np.roll(a, int(rng.integers(-2, 3)), axis=1)
            y = np.where(y == 255, 255, 0).astype('uint8')
            y[:, :2] = y[:, -2:] = 255
        if rng.random() < .5:
            a, b, y = a[:, ::-1], b[:, ::-1], y[:, ::-1]
        xs.append(paired_input(a,b,y != 255))
        ys.append(y)
    return np.stack(xs), np.stack(ys)


def assess(net, panel, device):
    import torch
    from nvip_imagery.spatial_change import paired_input
    matrices = {k:np.zeros((3,3),dtype=np.int64) for k in ('forward','identical','shift2')}
    with torch.inference_mode():
        for a,b,y in panel:
            valid = y != 255
            both = valid & np.roll(valid,2,axis=1)
            inputs = np.stack([paired_input(a,b,valid),paired_input(a,a,valid),
                               paired_input(a,np.roll(a,2,axis=1),both)])
            predictions = net(torch.from_numpy(inputs).to(device)).argmax(1).cpu().numpy()
            for k,p in zip(matrices,predictions):
                keep = both if k == 'shift2' else valid
                target = y if k == 'forward' else np.zeros_like(y)
                matrices[k] += np.bincount((target*3+p)[keep], minlength=9).reshape(3,3)
    return {k:summarize(v) for k,v in matrices.items()}


def run(args):
    require_benchmark_acknowledgement(args.allow_unverified_quality)
    import torch
    from nvip_imagery.spatial_change import SmallChangeUNet, masked_loss
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    manifest = ROOT / 'data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl'
    rows = [json.loads(line) for line in manifest.read_bytes().splitlines()]
    train, val = choose_training(rows), select(rows)
    def hashes(selection):
        return {r['decoded_sha256'][band] for r in selection for band in ('A','B')}
    if hashes(train) & hashes(val):
        raise ValueError('Shared date image')
    report = dict(development_only=True, device=device, torch=torch.__version__, steps=args.steps,
                  manifest=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                  train=[r['pair_id'] for r in train], validation=[r['pair_id'] for r in val], results=[])
    pool = []
    for row in train:
        a,b,y = read(args.archive,row)
        pool.append((a,b,y,np.flatnonzero((y==1)|(y==2)),np.flatnonzero(y!=255)))
    panel = [read(args.archive,r) for r in val]
    if args.transfer:
        path = args.archive / 'output/landsat-scd-spatial/best-model.pt'
        ref = ROOT / 'docs/research/hassan-gebril/results/landsat-spatial-v2.json'
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != json.loads(ref.read_bytes())['metrics']['model_sha256']:
            raise ValueError('Checkpoint mismatch')
        report['source_checkpoint'] = digest
        source = torch.load(path,map_location='cpu',weights_only=True)
    print('Loaded training and validation, no shared date hashes', flush=True)
    for seed in (41,42,43):
        rng = np.random.default_rng(seed)
        torch.manual_seed(seed)
        net = SmallChangeUNet(width=16 if args.transfer else 8,num_classes=3).to(device)
        if args.transfer:
            # Start with the original spatial features and relearn the three logits.
            net.load_state_dict({k:v for k,v in source.items() if not k.startswith('output.')}, strict=False)
            for block in (net.enc1, net.enc2, net.enc3, net.bridge):
                block.requires_grad_(False)
        optimizer = torch.optim.AdamW(net.parameters(),lr=.0007 if args.transfer else .002)
        weights = torch.tensor([1., 4., 4.] if args.transfer else [1., 2., 2.], device=device)
        for i in range(args.steps):
            x,y = batch(pool,rng,args.transfer)
            optimizer.zero_grad(set_to_none=True)
            # Flatten spatial axes so the weighted loss uses deterministic 2D NLL on CUDA.
            logits = net(torch.from_numpy(x).to(device)).permute(0,2,3,1).reshape(-1,3)
            loss = masked_loss(logits, torch.from_numpy(y).long().to(device).reshape(-1), weights)
            loss.backward()
            optimizer.step()
            if i % 120 == 119:
                print(seed,i+1,round(loss.item(),4),flush=True)
        result = assess(net.eval(),panel,device)
        print(seed,result['forward'],flush=True)
        report['results'].append(dict(seed=seed,metrics=result))
    args.output.write_text(json.dumps(report,indent=1,allow_nan=False)+'\n',encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--allow-unverified-quality',action='store_true')
    parser.add_argument('--transfer',action='store_true')
    parser.add_argument('--steps',type=int,default=480)
    run(parser.parse_args())
