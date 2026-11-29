#!/usr/bin/env python3
"""Collect the public SitsSCD DynamicEarthNet archive with bounded resumable reads.

The source supplies no independent checksum through this download interface.
Verification therefore covers the pinned byte count, ZIP CRCs and a retained
local SHA-256; it must not be described as a publisher SHA-256 comparison.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILE_ID = "1cMP57SPQWYKMy8X60iK217C28RFBkd2z"
SIZE = 7085823166
# Filled from the first complete collection, independently of any publisher claim.
SNAPSHOT_SHA256 = "38a846be3c54df7b3e22a364aa8711c1839a681676b43f9b7a97b49d943a4870"
NAME = "DynamicEarthNet.zip"
CHUNK = 32 * 1024 * 1024
DEFAULT = ROOT / "data/Imagery_Data/bronze/raw/dynamic-earthnet"
BASE = "https://drive.usercontent.google.com/download"


class DownloadForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input" and a.get("type") == "hidden" and "name" in a:
            self.fields[a["name"]] = a.get("value", "")


def resolve_download():
    url = BASE + "?" + urlencode({"id": FILE_ID, "export": "download"})
    with urlopen(Request(url, headers={"User-Agent": "NVIP-dataset-collector/1.0"}), timeout=45) as r:
        # Direct binary responses can be requested again through bounded ranges.
        if "text/html" not in r.headers.get("Content-Type", ""):
            return url
        body = r.read(1024 * 1024 + 1)
        if len(body) > 1024 * 1024:
            raise ValueError("Unexpected download confirmation size")
    form = DownloadForm()
    form.feed(body.decode("utf-8"))
    if form.fields.get("id") != FILE_ID or "confirm" not in form.fields:
        raise ValueError("Public download unavailable or confirmation changed")
    allowed = {k: v for k, v in form.fields.items() if k in {"id", "export", "confirm", "uuid"}}
    return BASE + "?" + urlencode(allowed)


def get_part(url, index, start, end, directory):
    target = directory / f"part-{index:04d}"
    expected = end - start + 1
    for attempt in range(6):
        present = target.stat().st_size if target.exists() else 0
        if present == expected:
            return expected
        if present > expected:
            raise ValueError("Oversized download part; original preserved for inspection")
        request = Request(url, headers={"Range": f"bytes={start + present}-{end}",
                                       "User-Agent": "NVIP-dataset-collector/1.0"})
        try:
            with urlopen(request, timeout=60) as response:
                wanted = f"bytes {start + present}-{end}/{SIZE}"
                if response.status != 206 or response.headers.get("Content-Range") != wanted:
                    raise ValueError("Server did not honor the exact bounded range")
                with target.open("ab") as out:
                    while block := response.read(min(1024 * 1024, expected - present + 1)):
                        if present + len(block) > expected:
                            raise ValueError("Response exceeds bounded part size")
                        out.write(block)
                        present += len(block)
            if present != expected:
                raise OSError("Truncated part")
            return expected
        except (OSError, URLError, TimeoutError) as exc:
            print(f"Part {index}: retry {attempt + 1} ({type(exc).__name__})", flush=True)
            if attempt == 5:
                raise
            time.sleep(min(2 ** attempt, 8))
    raise RuntimeError("Unreachable")


def verify(path):
    if path.stat().st_size != SIZE:
        raise ValueError("Archive byte count differs from the inspected release")
    print("Checking complete archive SHA-256", flush=True)
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            sha.update(block)
    if SNAPSHOT_SHA256 is not None and sha.hexdigest() != SNAPSHOT_SHA256:
        raise ValueError("Archive differs from the recorded NVIP source snapshot")
    with zipfile.ZipFile(path) as archive:
        members = [i for i in archive.infolist() if not i.is_dir()]
        if len(members) != 109576:
            raise ValueError("Archive contents differ from the inspected release")
        print(f"Checking CRC integrity of {len(members):,} ZIP members", flush=True)
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"ZIP member integrity failure: {bad}")
    return sha.hexdigest(), len(members)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    final = out / NAME
    report_path = out / "download-verification.json"
    started = time.monotonic()
    if final.exists():
        sha, count = verify(final)
        if report_path.exists() and json.loads(report_path.read_text())["sha256"] != sha:
            raise ValueError("Cached archive has changed")
        print(json.dumps({"status": "verified_cached", "sha256": sha, "zip_members_verified": count}), flush=True)
        return
    if shutil.disk_usage(out).free < SIZE * 2 + 3 * 1024 ** 3:
        raise OSError("Insufficient free space for bounded parts, assembly and monthly preparation")
    url = resolve_download()
    parts = out / "download-parts"
    parts.mkdir(exist_ok=True)
    specs = [(i, start, min(start + CHUNK, SIZE) - 1) for i, start in enumerate(range(0, SIZE, CHUNK))]
    initial = sum(p.stat().st_size for p in parts.glob("part-*"))
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = [pool.submit(get_part, url, i, a, b, parts) for i, a, b in specs]
        for job in as_completed(jobs):
            done += job.result()
            elapsed = max(time.monotonic() - started, 0.01)
            print(f"Downloaded {done / SIZE:.1%}; {done / 1e9:.2f} GB; "
                  f"{max(0, done-initial) / elapsed / 1e6:.2f} MB/s new data", flush=True)
    assembling = final.with_suffix(".zip.assembling")
    if assembling.exists():
        raise FileExistsError("Incomplete assembly preserved; inspect before resuming")
    with assembling.open("xb") as destination:
        for i, _, _ in specs:
            with (parts / f"part-{i:04d}").open("rb") as source:
                shutil.copyfileobj(source, destination, 4 * 1024 * 1024)
            if (i + 1) % 16 == 0 or i + 1 == len(specs):
                print(f"Assembled {i + 1}/{len(specs)} downloaded parts", flush=True)
    sha, count = verify(assembling)
    assembling.replace(final)
    report = {"dataset": "DynamicEarthNet", "distribution": "SitsSCD compressed JPEG release",
              "file_id": FILE_ID, "source_url": f"https://drive.google.com/file/d/{FILE_ID}/view",
              "authors_url": "https://github.com/ElliotVincent/SitsSCD",
              "original_data_url": "https://mediatum.ub.tum.de/1650201",
              "license": "CC-BY-SA-4.0 (original data)",
              "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
              "bytes": SIZE, "sha256": sha, "zip_members_crc_verified": count,
              "publisher_checksum_available": False,
              "elapsed_seconds": round(time.monotonic() - started, 2)}
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    # Remove only enumerated collector chunks after the verified archive exists.
    for i, _, _ in specs:
        path = parts / f"part-{i:04d}"
        assert path.resolve().is_relative_to(out)
        path.unlink()
    parts.rmdir()
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
