"""Resumable research downloads. Keep images outside the checkout, never open test shards."""

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

REPOS = {
    "levir": ("EVER-Z/torchange_levircd", "0e2b4b4f7fd844f33ae7924ce81f3da4ae6d2e3e"),
    "s2looking": ("EVER-Z/torchange_s2looking", "9b28e79ed7629248ec164883e77365e1f30e517b"),
}


def download(dest, row):
    file = dest / row["file"]
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_suffix(".part")
    total = row["bytes"]
    for attempt in range(6):
        try:
            if not file.exists():
                start = partial.stat().st_size if partial.exists() else 0
                if start < total:
                    headers = {"Range": f"bytes={start}-{total - 1}", "Accept-Encoding": "identity"}
                    with requests.get(row["url"], headers=headers, timeout=(20, 80), stream=True) as response:
                        response.raise_for_status()
                        if response.status_code == 206:
                            if response.headers.get("Content-Range") != f"bytes {start}-{total - 1}/{total}":
                                raise ValueError("Unexpected content range")
                        elif response.status_code != 200 or start:
                            raise ValueError("Server did not resume safely")
                        with partial.open("ab") as output:
                            for chunk in response.iter_content(1024 * 1024):
                                output.write(chunk)
            source = file if file.exists() else partial
            with source.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            if source.stat().st_size != total or digest != row["sha256"]:
                raise ValueError("Unexpected size or checksum")
            if source != file:
                partial.replace(file)
            print("Verified", row["file"], total, flush=True)
            return
        except requests.RequestException as e:
            print("Retry", row["file"], type(e).__name__, attempt, flush=True)
            if attempt == 5:
                raise RuntimeError("Download failed. Rerun to resume.") from None
            time.sleep(2**attempt)


def inventory(name, limit):
    repo, rev = REPOS[name]
    r = requests.get(f"https://huggingface.co/api/datasets/{repo}/tree/{rev}/data", timeout=30)
    r.raise_for_status()
    files = sorted(r.json(), key=lambda i: i["path"])
    for split in ("train", "val"):
        selected = [
            i for i in files if i["path"].startswith("data/" + split + "-") and i["path"].endswith(".parquet")
        ]
        if not selected:
            raise ValueError("Expected training and validation files")
        for entry in selected[: limit or None]:
            yield {
                "dataset": name,
                "split": split,
                "file": name + "/" + Path(entry["path"]).name,
                "bytes": entry["size"],
                "sha256": entry["lfs"]["oid"],
                "url": f"https://huggingface.co/datasets/{repo}/resolve/{rev}/{entry['path']}",
            }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--limit", type=int, default=1, help="Shards per source and split, zero for all")
    p.add_argument("--source", choices=REPOS, action="append")
    args = p.parse_args()
    if args.limit < 0 or args.root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        p.error("Use a nonnegative limit and a destination outside Git")
    args.root.mkdir(parents=True, exist_ok=True)
    rows = [row for name in args.source or REPOS for row in inventory(name, args.limit)]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda row: download(args.root, row), rows))
    (args.root / "downloads.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
