#!/usr/bin/env python3
"""Retrieve the complete, pinned Landsat-SCD release and verify publisher MD5.

Only public data are requested. Partial downloads resume, originals are never
overwritten, and archive contents are not executed or automatically extracted.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "data/Imagery_Data/bronze/raw/landsat-scd"
API = "https://api.figshare.com/v2/articles/19946135/versions/1"
URL = "https://ndownloader.figshare.com/files/35495660"
SIZE = 4400617661
MD5 = "c66a53c2c0ef12c8d232418200e4952a"
NAME = "Landsat-SCD_dataset.zip"
CHUNK = 128 * 1024 * 1024


def hashes(path):
    md5, sha = hashlib.md5(), hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
            md5.update(block)
            sha.update(block)
    return md5.hexdigest(), sha.hexdigest()


def get_part(index, start, end, directory):
    path = directory / f"part-{index:03d}"
    expected = end - start + 1
    for attempt in range(5):
        present = path.stat().st_size if path.exists() else 0
        if present == expected:
            return expected
        if present > expected:
            raise ValueError(f"Oversized download part {path}")
        # Unique public query avoids stale CDN range caches and signed redirects.
        url = URL + f"?nvip_part={index}&offset={present}&attempt={attempt}"
        req = Request(url, headers={"Range": f"bytes={start + present}-{end}",
                                    "User-Agent": "NVIP-dataset-collector/1.0"})
        try:
            with urlopen(req, timeout=60) as response:
                if response.status != 206:
                    raise ValueError(f"Server must honor byte ranges: {response.status}")
                wanted = f"bytes {start + present}-{end}/{SIZE}"
                if response.headers.get("Content-Range") != wanted:
                    raise ValueError("Unexpected Content-Range")
                with path.open("ab") as f:
                    while block := response.read(min(1024 * 1024, expected - present + 1)):
                        if present + len(block) > expected:
                            raise ValueError("Response exceeds bounded part size")
                        f.write(block)
                        present += len(block)
            if present != expected:
                raise OSError("Truncated response")
            return expected
        except (OSError, TimeoutError) as exc:
            print(f"Part {index}: retry {attempt + 1}: {type(exc).__name__}", flush=True)
            if attempt == 4:
                raise
            time.sleep(min(2 ** attempt, 8))
    raise RuntimeError("Unreachable")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    final = out / NAME
    if final.exists():
        md5, sha = hashes(final)
        if final.stat().st_size != SIZE or md5 != MD5:
            raise ValueError("Existing archive differs from publisher checksum")
        print(json.dumps({"status": "verified_cached", "bytes": SIZE, "sha256": sha}))
        return
    if shutil.disk_usage(out).free < SIZE * 2 + 2 * 1024 ** 3:
        raise OSError("At least 10.8 GB free space is required for safe assembly")
    metadata_path = out / "publisher-metadata.json"
    if not metadata_path.exists():
        with urlopen(API, timeout=30) as response:
            content = response.read(2 * 1024 * 1024)
        metadata = json.loads(content)
        record = next(x for x in metadata["files"] if x["id"] == 35495660)
        if record["size"] != SIZE or record["computed_md5"] != MD5:
            raise ValueError("Publisher release differs from pinned specification")
        metadata_path.write_bytes(content)
    parts = out / "download-parts"
    parts.mkdir(exist_ok=True)
    specs = [(i, start, min(start + CHUNK, SIZE) - 1)
             for i, start in enumerate(range(0, SIZE, CHUNK))]
    started = time.monotonic()
    resumed_bytes = sum((parts / f"part-{i:03d}").stat().st_size
                        for i, _, _ in specs if (parts / f"part-{i:03d}").exists())
    completed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(get_part, i, start, end, parts) for i, start, end in specs]
        for future in as_completed(futures):
            completed += future.result()
            elapsed = max(time.monotonic() - started, 0.01)
            print(f"Downloaded {completed / SIZE:.1%} ({completed / 1024**2:.0f} MiB); "
                  f"{max(0, completed - resumed_bytes) / elapsed / 1024**2:.2f} MiB/s new data", flush=True)
    temporary = final.with_suffix(".zip.assembling")
    if temporary.exists():
        raise FileExistsError(f"Review incomplete assembly first: {temporary}")
    with temporary.open("xb") as destination:
        for i, _, _ in specs:
            with (parts / f"part-{i:03d}").open("rb") as source:
                shutil.copyfileobj(source, destination, 4 * 1024 * 1024)
    md5, sha = hashes(temporary)
    if temporary.stat().st_size != SIZE or md5 != MD5:
        raise ValueError("Downloaded archive failed publisher MD5 verification")
    temporary.replace(final)
    report = {"dataset": "Landsat-SCD", "version": 1, "url": URL,
              "doi": "10.6084/m9.figshare.19946135.v1", "license": "CC BY 4.0",
              "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
              "bytes": SIZE, "md5": md5, "sha256": sha,
              "publisher_checksum_verified": True,
              "elapsed_seconds": round(time.monotonic() - started, 2)}
    (out / "download-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    # Delete only our verified local chunk files after the immutable archive exists.
    for i, _, _ in specs:
        (parts / f"part-{i:03d}").unlink()
    parts.rmdir()
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
