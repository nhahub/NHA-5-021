"""SYNTHETIC TEST FIXTURES: no NASA imagery or network requests in unit tests."""

import importlib.util
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("imagery", ROOT / "scripts/download_hassan_imagery.py")
imagery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(imagery)

try:
    from PIL import Image
except ImportError:
    Image = None


class MetadataTests(unittest.TestCase):
    def test_wmts_layer_metadata_is_not_granule_metadata(self):
        content = f'''<Capabilities xmlns="http://www.opengis.net/wmts/1.0"
          xmlns:o="http://www.opengis.net/ows/1.1"><Contents><Layer>
          <o:Identifier>{imagery.LAYER}</o:Identifier><o:Title>Test fixture</o:Title>
          <TileMatrixSetLink><TileMatrixSet>250m</TileMatrixSet></TileMatrixSetLink>
          <Format>image/jpeg</Format><Dimension><o:Identifier>Time</o:Identifier>
          <Value>2024-06-01/2024-06-15/P1D</Value></Dimension></Layer></Contents></Capabilities>'''
        result = imagery.wmts_layer_metadata(content.encode())
        self.assertEqual(result['tile_matrix_sets'], ['250m'])
        self.assertEqual(result['time_values'], ['2024-06-01/2024-06-15/P1D'])
        self.assertIn('no granule IDs', result['scope'])
        with self.assertRaises(ValueError):
            imagery.wmts_layer_metadata(b'<Capabilities/>')

    def test_http_200_html_is_not_product_metadata(self):
        response = {"status": 200, "headers": {"Content-Type": "text/html"}}
        result = imagery.inspect_product_metadata(b"<html>directory listing</html>", response)
        self.assertFalse(result["usable_metadata"])
        response["headers"]["Content-Type"] = "application/xml"
        result = imagery.inspect_product_metadata(b"<ServiceExceptionReport/>", response)
        self.assertFalse(result["usable_metadata"])

    def test_date_in_declared_daily_range_and_gap(self):
        extent = "2024-06-01/2024-06-10/P1D,2024-06-15/2024-07-01/P1D"
        imagery.validate_date("2024-06-15", extent)
        with self.assertRaises(ValueError):
            imagery.validate_date("2024-06-12", extent)
        with self.assertRaises(ValueError):
            imagery.validate_date("2050-01-01", extent)

    def test_missing_layer_and_missing_time_are_rejected(self):
        for content in ("<WMS_Capabilities/>",
                        f"<WMS_Capabilities><Layer><Name>{imagery.LAYER}</Name></Layer></WMS_Capabilities>"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                imagery.layer_metadata(content.encode())

    def test_all_dates_use_identical_grid_and_explicit_time(self):
        from urllib.parse import parse_qs, urlsplit
        queries = [parse_qs(urlsplit(imagery.image_url(date)).query) for date in imagery.DATES]
        self.assertEqual([query.pop("TIME")[0] for query in queries], list(imagery.DATES))
        self.assertTrue(all(query == queries[0] for query in queries))
        self.assertEqual(queries[0]["VERSION"], ["1.1.1"])
        self.assertEqual(queries[0]["SRS"], ["EPSG:4326"])


class DownloadTests(unittest.TestCase):
    def test_existing_original_is_verified_and_never_requested_again(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = b"SYNTHETIC TEST FIXTURE"
            (root / "sample.bin").write_bytes(data)
            imagery.write_json(root / "sample.bin.json", {"url": "https://example.test",
                                                          "sha256": imagery.digest(data)})
            downloader = imagery.BoundedDownload(root)
            with patch.object(imagery, "build_opener") as network:
                actual, _ = downloader.fetch("https://example.test", "sample.bin")
                self.assertEqual(actual, data)
                network.assert_not_called()
                (root / "sample.bin").write_bytes(b"CORRUPTED SYNTHETIC TEST FIXTURE")
                with self.assertRaises(ValueError):
                    downloader.fetch("https://example.test", "sample.bin")
                network.assert_not_called()

    def test_request_and_total_byte_limits_stop_before_network(self):
        with tempfile.TemporaryDirectory() as directory:
            for records in ([{"bytes_received": 0}] * imagery.LIMITS["requests"],
                            [{"bytes_received": imagery.LIMITS["total_bytes"]}]):
                imagery.write_json(Path(directory) / "requests.json", records)
                downloader = imagery.BoundedDownload(Path(directory))
                with patch.object(imagery, "build_opener") as network, self.assertRaises(ValueError):
                    downloader.fetch("https://example.test", "sample.bin")
                network.assert_not_called()

    def test_oversized_response_is_rejected_without_creating_original(self):
        with tempfile.TemporaryDirectory() as directory:
            downloader = imagery.BoundedDownload(Path(directory))
            with patch.object(imagery, "build_opener") as network:
                response = network.return_value.open.return_value
                response.status = 200
                response.headers = {"Content-Length": str(imagery.LIMITS["response_bytes"] + 1)}
                with self.assertRaises(ValueError):
                    downloader.fetch("https://example.test", "oversized.bin")
                response.read.assert_not_called()
                self.assertFalse((Path(directory) / "oversized.bin").exists())
                self.assertEqual(len(json.loads((Path(directory) / "requests.json").read_text())), 1)

    def test_streamed_response_cannot_exceed_remaining_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            imagery.write_json(root / "requests.json", [{"bytes_received": imagery.LIMITS["total_bytes"] - 3}])
            downloader = imagery.BoundedDownload(root)
            with patch.object(imagery, "build_opener") as network:
                response = network.return_value.open.return_value
                response.status = 200
                response.headers = {}
                response.read.side_effect = BytesIO(b"1234").read
                with self.assertRaises(ValueError):
                    downloader.fetch("https://example.test", "oversized.bin")
                self.assertFalse((root / "oversized.bin").exists())


@unittest.skipIf(Image is None, "Install requirements/requirements-imagery.txt for decoder tests")
class ImageTests(unittest.TestCase):
    def sample(self, transparent=False):
        image = Image.new("RGBA", (2, 2), (0, 0, 0, 0 if transparent else 255))
        if not transparent:
            image.putpixel((1, 1), (255, 100, 20, 255))
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()

    def test_valid_image_decodes(self):
        result = imagery.inspect_image(self.sample(), "image/png", (2, 2))
        self.assertEqual(result["decoding"], "passed")
        self.assertEqual(result["transparent_fraction"], 0)

    def test_xml_error_corrupt_bytes_wrong_size_and_empty_image_are_rejected(self):
        cases = [(b"<ServiceExceptionReport/>", "application/xml", (2, 2)),
                 (b"SYNTHETIC CORRUPT PNG", "image/png", (2, 2)),
                 (self.sample(), "image/png", (3, 3)),
                 (self.sample(transparent=True), "image/png", (2, 2))]
        for data, kind, size in cases:
            with self.subTest(kind=kind, size=size), self.assertRaises((ValueError, OSError)):
                imagery.inspect_image(data, kind, size)


if __name__ == "__main__":
    unittest.main()
