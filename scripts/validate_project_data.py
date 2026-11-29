#!/usr/bin/env python3
"""Offline snapshot, table, coverage and join checks; not scientific acceptance."""
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]


def validate(root=ROOT):
    root = Path(root).resolve()
    inventory = json.loads((root / 'data/registry.json').read_text(encoding='utf-8'))
    failures = []
    assets = inventory['assets']
    paths = [item['path'] for item in assets]
    if len(paths) != len(set(paths)):
        failures.append('Duplicate inventory paths')
    for item in assets:
        path = (root / item['path']).resolve()
        if not path.is_relative_to(root / 'data') or not path.is_file():
            failures.append('Missing or unsafe inventory path: ' + item['path'])
            continue
        raw = path.read_bytes()
        if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
            failures.append('Snapshot bytes changed: ' + item['path'])

    lc = root / 'data/lightcurves'
    manifest = pd.read_parquet(lc / 'metadata/lightcurves_raw_manifest.parquet')
    signals = pd.read_parquet(lc / 'metadata/koi_signals.parquet')
    curve_paths = sorted((lc / 'legacy_sample/kepler').glob('Kepler_*.parquet'))
    ids = set()
    total_points = 0
    required = {'time', 'flux', 'flux_err', 'quality', 'quarter'}
    for path in curve_paths:
        star_id = int(path.stem.split('_')[1])
        ids.add(star_id)
        frame = pd.read_parquet(path)
        if not required.issubset(frame.columns) or frame.empty:
            failures.append('Empty/invalid light curve: ' + path.name)
            continue
        rows = manifest[manifest.star_id == star_id]
        if len(rows) != 1:
            failures.append('Missing/ambiguous coverage row: ' + str(star_id))
            continue
        row = rows.iloc[0]
        values = {'n_points': len(frame),
                  'n_good': int(((frame.quality == 0) & frame.flux.notna()).sum()),
                  'n_quarters': int(frame.quarter.nunique()),
                  'days': float(frame.time.max() - frame.time.min())}
        for column, expected in values.items():
            if column in manifest.columns and abs(float(row[column]) - expected) > 1e-6:
                failures.append(f'Coverage mismatch: {star_id} {column}')
        total_points += len(frame)
    if len(curve_paths) != 200 or len(manifest) != 200 or ids != set(manifest.star_id.astype(int)):
        failures.append('Expected 200 unique Kepler files matching the coverage manifest')
    if not ids.issubset(set(signals.kepid.astype(int))):
        failures.append('Kepler curve missing from signal catalog')
    label_counts = signals.groupby('kepid').label.nunique()
    mixed = {int(value) for value in label_counts[label_counts > 1].index} & ids
    flagged = set(manifest.loc[manifest.mixed_labels, 'star_id'].astype(int))
    if mixed != flagged:
        failures.append('Mixed signal-label flags do not match the signal catalog')
    for path in (lc / 'catalogs').glob('*.parquet'):
        if pq.read_table(path).num_rows == 0:
            failures.append('Empty source catalog: ' + path.name)
    labels = pd.read_parquet(lc / 'metadata/labels.parquet')
    if not set(labels.label.dropna().unique()).issubset({0, 1}):
        failures.append('Unexpected label values')

    targets = pd.read_parquet(lc / 'bronze/targets.parquet')
    plan = pd.read_parquet(lc / 'bronze/download_plan.parquet')
    new_manifest = pd.read_parquet(lc / 'bronze/lc_manifest.parquet')
    silver = pd.read_parquet(lc / 'silver/silver_signals.parquet')
    star_key = ['mission', 'star_id']
    if targets.signal_id.duplicated().any() or silver.signal_id.duplicated().any():
        failures.append('Duplicate signal IDs in Bronze or Silver')
    if plan.duplicated(star_key).any() or new_manifest.duplicated(star_key).any():
        failures.append('Duplicate mission/star keys in the plan or manifest')
    if not set(silver.signal_id).issubset(set(targets.signal_id)):
        failures.append('Silver signal missing from Bronze targets')
    joined = plan.merge(new_manifest, on=star_key, how='inner')
    print(f'Latest light-curve tables: {len(targets)} targets, {len(plan)} planned stars, '
          f'{int(joined.read_ok.sum())} reported successful planned downloads, {len(silver)} Silver signals')

    catalogs = root / 'data/Exoplanet_Data/catalogs'
    for name, key in [('Kepler.csv', 'kepoi_name'), ('Tess.csv', 'toi')]:
        frame = pd.read_csv(catalogs / name, comment='#', low_memory=False)
        if frame.empty or key not in frame:
            failures.append('Missing candidate identifiers in ' + name)
    image_dir = root / 'data/Imagery_Data/bronze/raw/hg-01'
    images = json.loads((image_dir / 'manifest.json').read_text(encoding='utf-8'))['records']
    for record in images:
        path = (image_dir / record['local_filename']).resolve()
        if not path.is_relative_to(image_dir):
            failures.append('Unsafe image path')
            continue
        expected = record.get('raw_sha256', record.get('sha256'))
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            failures.append('Original image hash mismatch: ' + path.name)
    for path in [root / '.gitignore', root / '.gitattributes']:
        if any(line.startswith(('<<<<<<< ', '=======', '>>>>>>> ')) for line in path.read_text().splitlines()):
            failures.append('Unresolved merge marker: ' + path.name)
    print(f'Inventory: {len(assets)} files; Kepler: {len(curve_paths)} curves / {total_points:,} rows; imagery: {len(images)} originals')
    print('Mixed-label stars retained for explicit downstream handling: ' + ', '.join(map(str, sorted(mixed))))
    for failure in failures:
        print('FAIL: ' + failure)
    print('PASS: offline dataset integrity and structure' if not failures else f'FAILED: {len(failures)} issues')
    print('Not scientific acceptance, TESS coverage, trained-model evaluation or deployment validation.')
    return failures


if __name__ == '__main__':
    sys.exit(bool(validate()))
