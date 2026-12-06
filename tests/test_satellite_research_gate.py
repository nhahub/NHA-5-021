"""Offline regressions for the research alignment and exposure filters."""
import unittest

import numpy as np
try:
    import cv2
except ImportError:
    cv2 = None


@unittest.skipIf(cv2 is None, "Research registration requires OpenCV")
class ResearchGateTests(unittest.TestCase):
    def setUp(self):
        from scripts import robust_city_gate
        self.gate = robust_city_gate
        self.a = np.random.default_rng(42).integers(40,180,(256,256,3),dtype=np.uint8)
        self.valid = np.ones((256,256),bool)

    def test_small_translation_recovers_direction(self):
        shifted = np.roll(self.a,2,axis=1)
        result = self.gate.consensus(self.a,shifted,self.valid)
        np.testing.assert_allclose(result["shift"],[2,0],atol=.15)

    def test_empty_evidence_and_empty_validation_stratum(self):
        info = {"shift_px":None}
        why = "insufficient_alignment_evidence"
        result = self.gate.revise(self.a,self.a,self.valid & False,info,why)
        self.assertEqual(result["reason"],why)
        y,x = np.indices(self.valid.shape)
        self.assertFalse(self.gate.shadow_fit(self.a,self.a//2,(x+2*y)%3!=0))

    def test_smooth_shadow_withheld_but_local_edit_retained(self):
        exposure = np.linspace(.74,1,256)[None,:,None]
        shaded = np.uint8(self.a*exposure)
        info = {"shift_px":[0.,0.]}
        self.assertEqual(self.gate.revise(self.a,shaded,self.valid,info,None)["reason"],"robust_smooth_exposure")
        changed = shaded.copy()
        changed[110:135,80:110] = [20,180,30]
        self.assertIsNone(self.gate.revise(self.a,changed,self.valid,info,None)["reason"])
