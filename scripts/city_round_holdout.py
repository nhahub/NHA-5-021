"""Read only selected HRSCD-Clean ZIP members using the pinned archive's byte ranges."""

import concurrent.futures
from hashlib import sha256
import io
import struct
import time
import zipfile
import requests
from city_round_data import E, OUT, read, save

REV = "b4ff0fe0c32fe105ab453592c55b173b6b624ece"
URL = (
    "https://huggingface.co/datasets/EPFL-ECEO/HRSCD_clean/resolve/"
    + REV
    + "/HRSCD_Clean.zip"
)
STORE = OUT / "city-round-hrscd"
SIZE = 60253646660


def byte_range(start, end):
    for attempt in range(4):
        try:
            response = requests.get(
                URL + f"?slice={start}-{end}",
                headers={"Range": f"bytes={start}-{end}"},
                timeout=60,
            )
            response.raise_for_status()
            if (
                response.headers.get("Content-Range") != f"bytes {start}-{end}/{SIZE}"
                or len(response.content) != end - start + 1
            ):
                raise ValueError("Archive range mismatch")
            return response.content
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(1 + attempt)


class RemoteZip(io.RawIOBase):
    def __init__(self):
        self.pos = 0

    def seek(self, pos, whence=0):
        self.pos = pos if whence == 0 else (self.pos if whence == 1 else SIZE) + pos
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        if n < 0:
            n = SIZE - self.pos
        if not n:
            return b""
        if n > 2_000_000:
            spans = [
                (x, min(self.pos + n - 1, x + 1_999_999))
                for x in range(self.pos, self.pos + n, 2_000_000)
            ]
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                data = b"".join(pool.map(lambda span: byte_range(*span), spans))
        else:
            data = byte_range(self.pos, self.pos + n - 1)
        self.pos += len(data)
        return data

    def seekable(self):
        return True


def fetch(info):
    dest = STORE / info.filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        start = info.header_offset
        blob = byte_range(start, min(SIZE - 1, start + info.compress_size + 4095))
        sig = blob[:4]
        if sig != b"PK\x03\x04":
            raise ValueError("Missing ZIP local header")
        size = 30 + sum(struct.unpack_from("<HH", blob, 26))
        binary = blob[size : size + info.compress_size]
        import zlib

        data = zlib.decompress(binary, -15) if info.compress_type == 8 else binary
        if (zlib.crc32(data) & 0xFFFFFFFF) != info.CRC or len(data) != info.file_size:
            raise ValueError("Invalid ZIP member")
        dest.write_bytes(data)
    return sha256(dest.read_bytes()).hexdigest()


def acquire():
    if (E / "city-round-holdout-registry.json").exists():
        raise FileExistsError("Original holdout registry already frozen")
    STORE.mkdir(exist_ok=True)
    with zipfile.ZipFile(RemoteZip()) as z:
        dirs = sorted({n.rsplit("/", 1)[0] for n in z.namelist() if n.endswith(".tif")})
        print(dirs[:120], flush=True)
        paths = set(z.namelist())
        chosen = []
        for folder in dirs:
            if "/test/" not in folder or not folder.endswith("/landcovers1"):
                continue
            root = folder.rsplit("/", 1)[0]
            mods = ["images1", "images2", "landcovers1", "landcovers2"]
            if not all(root + "/" + k in dirs for k in mods):
                continue
            ids = [
                n.split("/")[-1]
                for n in paths
                if n.startswith(folder + "/") and n.endswith(".tif")
            ]
            ranked = sorted(
                ids,
                key=lambda n: sha256(
                    ("city-round-hrscd:" + root + "/" + n).encode()
                ).digest(),
            )
            for n in ranked[:32]:
                chosen.append(
                    (root, n, [z.getinfo(root + "/" + m + "/" + n) for m in mods])
                )
        if not chosen:
            raise ValueError("No complete test cohort; inspect archive modality names")
        items = [x for _, _, members in chosen for x in members]
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            hashes = dict(zip((x.filename for x in items), pool.map(fetch, items)))
        save(
            "holdout-registry",
            dict(
                revision=REV,
                source=URL,
                selection="First 32 paired tiles per available HRSCD geographic test partition in fixed hash order; full unpruned release; no imagery or reference labels used to select.",
                rows=[
                    dict(
                        root=r,
                        tile=n,
                        hashes={m.filename: hashes[m.filename] for m in members},
                    )
                    for r, n, members in chosen
                ],
            ),
        )


if __name__ == "__main__":
    acquire()


def holdout_cases(panel="holdout"):
    import numpy as np
    from PIL import Image
    from city_round_data import flags

    registry = read(E / ("city-round-" + panel + "-registry.json"))
    for row in registry["rows"]:
        root, n = row["root"], row["tile"]
        pair = []
        labels = []
        dimensions = set()
        for folder in ("images1", "images2", "landcovers1", "landcovers2"):
            name = root + "/" + folder + "/" + n
            path = STORE / name
            if sha256(path.read_bytes()).hexdigest() != row["hashes"][name]:
                raise ValueError("Source checksum mismatch: " + name)
            with Image.open(path) as im:
                dimensions.add(im.size)
                if folder.startswith("images"):
                    pair.append(
                        np.asarray(
                            im.convert("RGB").resize(
                                (256, 256), Image.Resampling.BILINEAR
                            )
                        )
                    )
                else:
                    mask = np.asarray(im.resize((256, 256), Image.Resampling.NEAREST))
                    if mask.ndim != 2 or not set(np.unique(mask)) <= {
                        0,
                        1,
                        2,
                        3,
                        4,
                        5,
                        255,
                    }:
                        raise ValueError(
                            "Unverified HRSCD legend: " + str(np.unique(mask))
                        )
                    labels.append(mask)
        assert len(dimensions) == 1
        old, new = labels
        valid = np.isin(old, [1, 2, 3, 5]) & np.isin(new, [1, 2, 3, 5])
        yield (
            ("Rennes-" if panel == "holdout" else "Rennes-val-") + n.split(".")[0],
            *pair,
            flags(np.isin(old, [2, 3]), np.isin(new, [2, 3])),
            valid,
        )
