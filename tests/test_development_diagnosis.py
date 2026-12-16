"""Protect development-only image splits, labels, and error counts."""
from pathlib import Path
import json
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))


class ImageDiagnosis(unittest.TestCase):
    def test_change_labels_and_reversed_order(self):
        from diagnose_building_transitions import building_ids, summarize
        from train_building_development import reverse
        mapped = building_ids(np.arange(10))
        np.testing.assert_array_equal(mapped, [0,0,1,0,1,0,2,2,0,0])
        np.testing.assert_array_equal(reverse(np.array([0,1,2,255])), [0,2,1,255])
        with self.assertRaises(ValueError):
            building_ids(np.array([10]))
        result = summarize(np.array([[99,1,0],[1,4,0],[0,2,0]]))
        self.assertAlmostEqual(result['gain']['precision'],4/7)
        self.assertEqual(result['loss']['recall'],0)
        self.assertIsNone(result['loss']['precision'])

    def test_split_and_archive_agreement(self):
        from diagnose_building_transitions import select
        from train_building_development import choose_training
        path = ROOT/'data/Imagery_Data/gold/catalogs/landsat-scd-pairs-v2.jsonl'
        rows = [json.loads(x) for x in path.read_bytes().splitlines()]
        train, val = choose_training(rows), select(rows)
        self.assertEqual((len(train),len(val)), (108,36))
        self.assertEqual(set(x['split'] for x in train), {'train'})
        self.assertEqual(set(x['split'] for x in val), {'validation'})
        self.assertEqual(select(rows[::-1]), val)
        self.assertFalse({x['spatial_group'] for x in train} & {x['spatial_group'] for x in val})
        def hashes(items):
            return {r['decoded_sha256'][k] for r in items for k in ('A','B')}
        self.assertFalse(hashes(train) & hashes(val))

    def test_boundary_band_counts_directions_and_unsupported(self):
        try:
            import torch
            import cv2
        except ImportError:
            self.skipTest('Imagery runtime needed')
        from diagnose_vegetation_coverage import errors,check
        first = np.zeros((12,12),bool)
        second = first.copy()
        second[:,6:] = True
        truth = second.astype('uint8')
        bits = truth.copy()
        bits[1,6] = 0
        bits[2,9] = 2
        bits[3,5] = 1
        support = np.ones_like(first)
        support[4,10] = False
        self.assertEqual(errors(bits, truth, support, [first,second]), [2,1,1,1,1,1,72,24,24])
        cohort = dict(train=['A_W_2019_1.tif'],validation=['B_W_2019_1.tif'],test=['C_W_2019_1.tif'])
        check(cohort, cohort['train']+['A_N_2019_2.tif'])
        for invalid in (cohort['train'],cohort['test'],cohort['validation']):
            with self.assertRaises(ValueError):
                check(cohort, cohort['train']+invalid)
