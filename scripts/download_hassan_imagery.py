#!/usr/bin/env python3
"""Download a bounded NASA GIBS sample for HG-01; never publish or modify originals."""

import argparse
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
WMTS_CAPABILITIES = "https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/1.0.0/WMTSCapabilities.xml"
LAYER = "MODIS_Terra_CorrectedReflectance_TrueColor"
DATES = ("2024-06-01", "2024-06-15", "2024-07-01")
BBOX = (29.0, 29.0, 33.0, 32.0)  # WMS 1.1.1: west, south, east, north.
SIZE = (1200, 900)
LIMITS = {"requests": 20, "total_bytes": 50 * 1024**2,
          "response_bytes": 10 * 1024**2, "timeout_seconds": 30}
SAFE_HEADERS = ("Content-Type", "Content-Length", "Date", "ETag", "Last-Modified")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def wms_url(request, **parameters):
    return ENDPOINT + "?" + urlencode({"SERVICE": "WMS", "VERSION": "1.1.1",
                                      "REQUEST": request, **parameters})


def image_url(date, layer=LAYER):
    return wms_url("GetMap", LAYERS=layer, STYLES="", SRS="EPSG:4326",
                   BBOX=",".join(str(value) for value in BBOX), WIDTH=SIZE[0],
                   HEIGHT=SIZE[1], FORMAT="image/png", TRANSPARENT="TRUE", TIME=date)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Count every request; do not follow unexpected hosts.


class BoundedDownload:
    def __init__(self, output):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=True)
        self.ledger_path = output / "requests.json"
        self.records = json.loads(self.ledger_path.read_text()) if self.ledger_path.exists() else []

    def fetch(self, url, filename):
        destination = self.output / filename
        sidecar = destination.with_suffix(destination.suffix + ".json")
        if destination.exists():
            metadata = json.loads(sidecar.read_text())
            data = destination.read_bytes()
            if metadata["url"] != url or metadata["sha256"] != digest(data):
                raise ValueError(f"Cached file changed or belongs to another request: {filename}")
            return data, metadata
        if sidecar.exists():
            raise ValueError(f"Orphan sidecar; inspect before retrying: {filename}")
        used = sum(row["bytes_received"] for row in self.records)
        if len(self.records) >= LIMITS["requests"] or used >= LIMITS["total_bytes"]:
            raise ValueError("HG-01 request/storage budget exhausted")
        row = {"url": url, "filename": filename, "retrieved_at_utc": utc_now(),
               "bytes_received": 0, "status": None, "outcome": "started"}
        self.records.append(row)
        write_json(self.ledger_path, self.records)
        start = time.monotonic()
        cap = min(LIMITS["response_bytes"], LIMITS["total_bytes"] - used)
        data = bytearray()
        try:
            request = Request(url, headers={"User-Agent": "NVIP-HG01/0.1 (academic source feasibility)",
                                           "Accept-Encoding": "identity"})
            try:
                response = build_opener(NoRedirect()).open(request, timeout=LIMITS["timeout_seconds"])
            except HTTPError as error:
                response = error  # Preserve bounded error evidence too.
            with response:
                row["status"] = response.status
                row["headers"] = {name: response.headers[name] for name in SAFE_HEADERS
                                  if name in response.headers}
                declared = response.headers.get("Content-Length")
                if declared and int(declared) > cap:
                    raise ValueError("Response exceeds the remaining byte budget")
                while True:
                    if time.monotonic() - start > LIMITS["timeout_seconds"]:
                        raise TimeoutError("Download time budget reached")
                    if len(data) == cap:
                        if declared is not None and int(declared) == cap:
                            break
                        raise ValueError("Byte budget reached before end of response could be verified")
                    chunk = response.read(min(65536, cap - len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
                    row["bytes_received"] = len(data)
                    if len(data) > cap:
                        raise ValueError("Response exceeds the byte budget")
            row.update(sha256=digest(data), outcome="saved")
            # Exclusive creation protects already retrieved originals.
            with destination.open("xb") as file:
                file.write(data)
            write_json(sidecar, row)
            return bytes(data), row
        except Exception as error:
            row["outcome"] = type(error).__name__
            raise
        finally:
            row["duration_seconds"] = round(time.monotonic() - start, 3)
            if row["outcome"] == "saved":
                write_json(sidecar, row)
            write_json(self.ledger_path, self.records)


def layer_metadata(data):
    root = ET.fromstring(data)
    for layer in root.findall(".//Layer"):
        if layer.findtext("Name") == LAYER:
            extent = layer.find("Extent[@name='time']")
            if extent is None or not extent.text:
                raise ValueError("Layer has no declared time extent")
            return {"identifier": LAYER, "title": layer.findtext("Title"),
                    "abstract": layer.findtext("Abstract"),
                    "metadata_urls": [element.attrib.get("{http://www.w3.org/1999/xlink}href")
                                      for element in layer.findall("MetadataURL/OnlineResource")],
                    "time_extent": extent.text, "time_attributes": extent.attrib,
                    "layer_xml": ET.tostring(layer, encoding="unicode"),
                    "service_version": root.attrib.get("version")}
    raise ValueError("Requested layer is absent from capabilities")


def validate_date(date, extent):
    requested = datetime.strptime(date, "%Y-%m-%d").date()
    for interval in extent.split(","):
        parts = interval.strip().split("/")
        if len(parts) == 1 and date == parts[0][:10]:
            return
        if len(parts) == 3 and parts[2] == "P1D":
            first = datetime.fromisoformat(parts[0].replace("Z", "+00:00")).date()
            last = datetime.fromisoformat(parts[1].replace("Z", "+00:00")).date()
            if first <= requested <= last:
                return
    raise ValueError(f"Requested date {date} not in the supported daily extent")


def wmts_layer_metadata(data):
    """Service metadata only: tile-set names are not science-product resolution."""
    ns = {"w": "http://www.opengis.net/wmts/1.0", "o": "http://www.opengis.net/ows/1.1"}
    root = ET.fromstring(data)
    for layer in root.findall(".//w:Layer", ns):
        if layer.findtext("o:Identifier", namespaces=ns) == LAYER:
            return {"identifier": LAYER, "title": layer.findtext("o:Title", namespaces=ns),
                    "tile_matrix_sets": [e.text for e in layer.findall("w:TileMatrixSetLink/w:TileMatrixSet", ns)],
                    "formats": [e.text for e in layer.findall("w:Format", ns)],
                    "time_values": [e.text for d in layer.findall("w:Dimension", ns)
                                    if d.findtext("o:Identifier", namespaces=ns) == "Time"
                                    for e in d.findall("w:Value", ns)],
                    "layer_xml": ET.tostring(layer, encoding="unicode"),
                    "scope": "Visualization service metadata; no granule IDs or exact capture times"}
    raise ValueError("Requested layer is absent from WMTS capabilities")


def inspect_image(data, content_type, expected_size=SIZE):
    from PIL import Image, ImageChops, ImageStat
    if content_type.split(";", 1)[0].lower() != "image/png":
        raise ValueError("Expected image/png; server may have returned an XML error")
    with Image.open(BytesIO(data)) as image:
        if image.format != "PNG" or image.size != expected_size:
            raise ValueError("Unexpected image format or dimensions")
        image.verify()
    with Image.open(BytesIO(data)) as image:
        image.load()
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        transparent = alpha.histogram()[0] / (image.width * image.height)
        stats = ImageStat.Stat(image.convert("RGB"))
        red, green, blue = image.convert("RGB").split()
        brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        black = ImageChops.subtract(alpha, brightest).histogram()[255] / (image.width * image.height)
        if transparent == 1 or max(stats.stddev) == 0:
            raise ValueError("Blank image: no usable visual sample")
        return {"width": image.width, "height": image.height, "mode": image.mode,
                "transparent_fraction": transparent,
                "opaque_black_fraction": black,
                "channel_stddev": [round(value, 3) for value in stats.stddev],
                "decoding": "passed", "cloud_mask": None}


def inspect_product_metadata(data, response):
    kind = response.get("headers", {}).get("Content-Type", "").split(";", 1)[0].lower()
    if response["status"] != 200 or "xml" not in kind:
        return {"usable_metadata": False, "reason": "Expected successful XML metadata; received another response type"}
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return {"usable_metadata": False, "reason": "Invalid metadata XML"}
    if root.tag.rsplit("}", 1)[-1] not in {"MD_Metadata", "MI_Metadata"}:
        return {"usable_metadata": False, "reason": "Response is not an ISO product metadata record"}
    return {"usable_metadata": True, "reason": "ISO metadata XML retrieved; science fields still need review"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/Imagery_Data/bronze/raw/hg-01")
    parser.add_argument("--metadata-only", action="store_true")
    parser.add_argument("--negative-check", action="store_true")
    parser.add_argument("--wmts-metadata", action="store_true", help="Also inspect alternate service metadata")
    args = parser.parse_args()
    download = BoundedDownload(args.output)
    capabilities, cap_response = download.fetch(wms_url("GetCapabilities"), "capabilities.xml")
    if cap_response["status"] != 200:
        raise ValueError("Capabilities request did not succeed")
    metadata = layer_metadata(capabilities)
    write_json(args.output / "layer-metadata.json", metadata)
    print(json.dumps({key:metadata[key] for key in ("identifier", "title", "time_extent")}, indent=2))
    alternate_metadata = None
    if args.wmts_metadata:
        data, response = download.fetch(WMTS_CAPABILITIES, "wmts-capabilities.xml")
        if response["status"] != 200:
            raise ValueError("WMTS capabilities request did not succeed")
        alternate_metadata = {"response": response, **wmts_layer_metadata(data)}
        write_json(args.output / "wmts-layer.json", alternate_metadata)
    if args.metadata_only:
        return
    product_metadata = []
    for index, url in enumerate(metadata["metadata_urls"][:1]):
        if urlsplit(url).scheme != "https" or urlsplit(url).netloc != "gibs.earthdata.nasa.gov":
            raise ValueError("Unexpected metadata host; inspect instead of following automatically")
        data, response = download.fetch(url, f"product-metadata-{index}.xml")
        # Preserve the advertised endpoint's response even when unavailable.
        assessment = inspect_product_metadata(data, response)
        product_metadata.append({"response": response, **assessment})
        print(f"Product metadata response: HTTP {response['status']}, {len(data)} bytes; {assessment['reason']}")
    records = []
    for date in DATES:
        validate_date(date, metadata["time_extent"])
        filename = f"nile-delta_terra-modis_{date}.png"
        data, response = download.fetch(image_url(date), filename)
        if response["status"] != 200:
            raise ValueError(f"Image request failed: HTTP {response['status']}")
        inspection = inspect_image(data, response["headers"].get("Content-Type", ""))
        record = {"asset_id": f"gibs:{LAYER}:nile-delta:{date}", "source_id": "NASA_GIBS",
                  "source_record_id": f"WMS:{LAYER}:{date}:EPSG4326:29,29,33,32:1200x900",
                  "source_record_id_note": "Client-composed visualization request key; not a granule ID",
                  "domain": "imagery", "mission": "Terra", "instrument": "MODIS",
                  "observation_time_utc": None, "visualization_date": date,
                  "time_semantics": "Daily visualization label; exact acquisition time unavailable",
                  "target_id": "nile-delta-egypt", "spatial_footprint": {"bbox": BBOX, "crs": "EPSG:4326",
                  "axis_order": "west,south,east,north"}, "source_url": response["url"],
                  "content_format": "PNG", "processing_level": None,
                  "retrieved_at_utc": response["retrieved_at_utc"], "raw_sha256": response["sha256"],
                  "dataset_version": "GIBS best-available snapshot; underlying product version unresolved",
                  "source_metadata_json": {"capabilities_sha256": cap_response["sha256"],
                  "layer_identifier": LAYER, "time_extent": metadata["time_extent"], "http": response},
                  "local_filename": filename, "byte_size": len(data), "inspection": inspection,
                  "pixel_grid_degrees": {"x": (BBOX[2]-BBOX[0])/SIZE[0], "y": (BBOX[3]-BBOX[1])/SIZE[1]},
                  "status": "retrieved; scientific suitability pending"}
        records.append(record)
        print(f"Verified {filename}: {len(data)} bytes, {inspection['width']}x{inspection['height']}")
    write_json(args.output / "manifest.json", {"schema_version": 1, "created_at_utc": utc_now(),
               "limits": LIMITS, "product_metadata_responses": product_metadata,
               "alternate_service_metadata": alternate_metadata, "records": records})
    if args.negative_check:
        data, response = download.fetch(image_url(DATES[0], "NVIP_INVALID_LAYER_TEST"), "invalid-layer-response.xml")
        try:
            inspect_image(data, response["headers"].get("Content-Type", ""))
        except (ValueError, OSError) as error:
            write_json(args.output / "negative-check.json", {"status": "rejected as expected",
                       "http_status": response["status"], "reason": str(error), "response": response})
            print(f"Invalid layer rejected as expected (HTTP {response['status']})")
        else:
            raise ValueError("Invalid layer unexpectedly returned a usable image")
    print(f"Session totals: {len(download.records)} requests; "
          f"{sum(row['bytes_received'] for row in download.records)} bytes")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ET.ParseError) as error:
        print(f"STOP: {error}", file=sys.stderr)
        sys.exit(1)
