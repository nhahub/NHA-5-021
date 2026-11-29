"""SYNTHETIC TEST FIXTURES for mixed-type source band storage."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
AVAILABLE = importlib.util.find_spec("rasterio") is not None
if AVAILABLE:
    import rasterio
    from rasterio.transform import from_origin
    from download_delta_landsat import write_native_window, save_previews
    from PIL import Image


@unittest.skipUnless(AVAILABLE,"Optional geospatial dependencies are not installed")
class NativeStorageContracts(unittest.TestCase):
    def test_uint8_qa_profile_cannot_truncate_uint16_reflectance(self):
        # Reproduces a source stack whose final aerosol band has a uint8 profile.
        stack = np.arange(9*16*16,dtype=np.uint16).reshape(9,16,16)+10000
        stack[8] = 64
        profile = {"dtype":"uint8","count":1,"crs":"EPSG:32636",
                   "transform":from_origin(1000,2000,30,30)}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"synthetic.tif"
            write_native_window(path,stack,profile,source_item="SYNTHETIC",
                                acquisition_datetime="2000-01-01T00:00:00Z")
            with rasterio.open(path) as src:
                self.assertEqual(src.dtypes,("uint16",)*9)
                np.testing.assert_array_equal(src.read(),stack)
                self.assertEqual(src.scales[:6],(0.0000275,)*6)
                self.assertEqual(src.offsets[:6],(-0.2,)*6)
                self.assertEqual(src.transform,profile["transform"])
        self.assertEqual(profile["dtype"],"uint8")

    def test_already_truncated_arrays_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                write_native_window(Path(directory)/"invalid.tif",np.zeros((9,16,16),np.uint8),{},
                                    source_item="SYNTHETIC",acquisition_datetime="2000-01-01T00:00:00Z")

    def test_cached_native_values_rebuild_visible_previews_and_quality_masks(self):
        stack = np.full((9,16,16),10000,np.uint16)
        stack[6:] = 0
        stack[6,0,0] = 8  # Synthetic cloud bit.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            valid = save_previews(stack,root,"synthetic",2000)
            self.assertEqual(int(valid.sum()),255)
            with Image.open(root/"synthetic_2000_rgb.png") as image:
                display = np.asarray(image)
                self.assertGreater(int(display.min()),0)
            with Image.open(root/"synthetic_2000_valid.png") as image:
                self.assertEqual(np.asarray(image)[0,0],0)


if __name__=="__main__": unittest.main()
