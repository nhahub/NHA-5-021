"""Fetch only public training and validation labels from the S2Looking authors' ZIP."""

import argparse
import hashlib
import io
import itertools
import json
import re
import time
import zipfile
from pathlib import Path

import requests

ARCHIVE = "1YAUrUp3QtZ6VMM1nSuqOjveIVO9ADOY1"
SIZE = 10959772884
URL = "https://drive.usercontent.google.com/download"


class Tail(io.BytesIO):
    def __init__(self, payload, size):
        self.start = size - len(payload)
        super().__init__(payload)

    def tell(self):
        return super().tell() + self.start

    def seek(self, pos, whence=0):
        super().seek(pos - self.start if whence == 0 else pos, whence)
        return self.tell()


def fetch(session, start, stop):
    """Use an exact range. Never save a sign-in page, error, or an entire ZIP."""
    for attempt in range(4):
        params = {"id": ARCHIVE, "export": "download"}
        try:
            for _ in range(2):
                with session.get(
                    URL,
                    params=params,
                    headers={"Range": f"bytes={start}-{stop - 1}"},
                    stream=True,
                    timeout=(20, 70),
                ) as res:
                    res.raise_for_status()
                    if (
                        res.status_code == 206
                        and res.headers["Content-Range"] == f"bytes {start}-{stop - 1}/{SIZE}"
                    ):
                        chunk = res.content
                        if len(chunk) != stop - start:
                            raise OSError("Incomplete archive range")
                        return chunk
                    if "text/html" not in res.headers.get("Content-Type", ""):
                        raise ValueError("Range unavailable")
                    params = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', res.text))
                    if params.get("id") != ARCHIVE or "confirm" not in params:
                        raise ValueError("Unexpected response from Drive")
        except (OSError, requests.RequestException):
            time.sleep(2**attempt)
    raise RuntimeError("Range download failed")


def materialize(root):
    root.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    tail = root / "official.tail"
    if not tail.is_file():
        tail.write_bytes(fetch(session, SIZE - 3800000, SIZE))
    z = zipfile.ZipFile(Tail(tail.read_bytes(), SIZE))
    files = sorted(z.infolist(), key=lambda item: item.header_offset)
    ends = {item.filename: following.header_offset for item, following in itertools.pairwise(files)}
    ends[files[-1].filename] = z.start_dir
    summary = {}
    for split, count in [("val", 500), ("train", 3500)]:
        for group in ("label1", "label2", "label"):
            group_path = f"S2Looking/{split}/{group}"
            subset = [i for i in files if re.fullmatch(group_path + r"/[0-9]+\.png", i.filename)]
            if len({i.filename for i in subset}) != count or len(subset) != count:
                raise ValueError("Unexpected label list")
            start, stop = subset[0].header_offset, ends[subset[-1].filename]
            if stop - start > 10_000_000 or any(i.file_size > 2_000_000 for i in subset):
                raise ValueError("Unexpected label size")
            cache = root / f"{split}-{group}.bin"
            if not cache.exists():
                cache.write_bytes(fetch(session, start, stop))
            raw = cache.read_bytes()
            if len(raw) != stop - start:
                raise ValueError("Truncated cache")
            z.fp = Tail(raw, stop)
            folder = root / split / group
            folder.mkdir(parents=True, exist_ok=True)
            index = hashlib.sha256()
            for item in subset:
                png = z.read(item)  # includes ZIP CRC verification
                if not png.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError("Unexpected label encoding")
                (folder / Path(item.filename).name).write_bytes(png)
                index.update(item.filename.encode() + hashlib.sha256(png).digest())
            summary[group_path] = {
                "count": count,
                "start": start,
                "end_exclusive": stop,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "files_digest": index.hexdigest(),
            }
            print(group_path, count, flush=True)
    (root / "labels.json").write_text(
        json.dumps({"archive": ARCHIVE, "bytes": SIZE, "groups": summary}, indent=2) + "\n"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    args = cli.parse_args()
    if args.root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        cli.error("Use a destination outside the checkout")
    materialize(args.root)
