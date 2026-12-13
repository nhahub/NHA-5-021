"""Validate and package the processed Gold light curves for a GitHub release."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import zipfile

import pandas as pd


def package(gold, target, card):
    validation = json.loads((gold / "validation.json").read_bytes())
    panel = pd.read_parquet(gold / "signals.parquet")
    if len(panel) != validation["accepted"] or panel.array.duplicated().any() or panel.signal_id.duplicated().any():
        raise ValueError("Signal metadata is incomplete or contains duplicates")
    fitted = panel[panel.split.isin(["train", "validation", "test"]) & ~panel.split_conflict]
    if fitted.groupby("physical_group").split.nunique().max() != 1:
        raise ValueError("A physical star occurs in multiple eligible splits")

    files = {name: gold / name for name in ("signals.parquet", "outcomes.parquet", "validation.json", "scalers.json")}
    files["README.md"] = card
    expected = {}
    for row in panel.itertuples():
        path = PurePosixPath(row.array)
        folder = PurePosixPath("stars", row.mission, str(row.star_id))
        if row.mission not in {"Kepler", "TESS"} or path.parent != folder or path.suffix != ".npz":
            raise ValueError(f"Unexpected array path for {row.signal_id}")
        files[path.as_posix()] = gold / path
        expected[path.as_posix()] = row.array_sha256
    # Retain product lineage for processed stars and for the documented coverage drops.
    for manifest in (gold / "stars").glob("*/*/signals.json"):
        if manifest.parent.parent.name not in {"Kepler", "TESS"} or not manifest.parent.name.isdecimal():
            raise ValueError("Unexpected star manifest path")
        if not {"products", "rows", "lineage"} <= json.loads(manifest.read_bytes()).keys():
            raise ValueError(f"Incomplete provenance for {manifest.parent.name}")
        files[manifest.relative_to(gold).as_posix()] = manifest
    for name in expected:
        if str(PurePosixPath(name).parent / "signals.json") not in files:
            raise ValueError(f"Missing product lineage for {name}")
    def write_member(archive, name, content):
        info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        archive.writestr(info, content)
    checksums = []
    temp = target.with_suffix(".partial")
    with zipfile.ZipFile(temp, "w") as archive:
        for name, path in sorted(files.items()):
            content = path.read_bytes()
            digest = sha256(content).hexdigest()
            if name in expected and digest != expected[name]:
                raise ValueError(f"Array checksum mismatch for {name}")
            write_member(archive, name, content)
            checksums.append(f"{digest}  {name}\n")
        write_member(archive, "SHA256SUMS", "".join(checksums).encode())
    with zipfile.ZipFile(temp) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive integrity check failed")
    temp.replace(target)
    digest = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_bytes(f"{digest}  {target.name}\n".encode())
    print(f"{len(expected)} checked arrays, {len(files)} payload files, {target.stat().st_size} bytes, SHA-256 {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--card", type=Path, default=Path(__file__).resolve().parents[1] / "data/lightcurves/gold-release.md")
    args = parser.parse_args()
    package(args.gold, args.target, args.card)
