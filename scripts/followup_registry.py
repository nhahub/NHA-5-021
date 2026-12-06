"""Freeze unseen TERRA-CD city IDs, disjoint source files and a conservative geographic screen."""

import hashlib, io, json, math, re, subprocess, unicodedata, zipfile
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from collect_city_cover_cases import REV, REPO, city, fetch

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "AI/evaluations/2026-12-05"
BASE = "0ccefd64e715d1caaf0a328dea79d0c24d54b92b"
CACHE = ROOT.parents[1] / "output/followup-fresh"
TACO = "29ff5c1efe213b7b8de8cd22bab3901775d5117c"
# Keep unambiguous city names with matched country and (for the US) state, and central tiles only.
REGIONS = {
    "Alabama": ("US", "AL"),
    "Connecticut": ("US", "CT"),
    "Utah": ("US", "UT"),
    "Minnesota": ("US", "MN"),
    "NorthCarolina": ("US", "NC"),
    "NorthDakota": ("US", "ND"),
    "Illinois": ("US", "IL"),
    "Louisianna": ("US", "LA"),
    "Greece": ("GR", None),
    "Spain": ("ES", None),
    "Poland": ("PL", None),
}


def fold(s):
    return re.sub(
        "[^a-z0-9]",
        "",
        unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower(),
    )


def key(s):
    return hashlib.sha256(("followup-fresh-20261205:" + s).encode()).hexdigest()


def distance(a, b):
    lat, lon = map(math.radians, a)
    y, x = map(math.radians, b)
    return 12742 * math.asin(
        min(
            1,
            math.sqrt(
                math.sin((lat - y) / 2) ** 2
                + math.cos(lat) * math.cos(y) * math.sin((lon - x) / 2) ** 2
            ),
        )
    )


def request(url):
    import requests

    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content


def fresh_case(row):
    imgs = []
    masks = []
    for n in (row["tile"], row["tile"].replace("_2019_", "_2024_")):
        for name in (n, "m_" + n):
            p = CACHE / row["partition"] / name
            if hashlib.sha256(p.read_bytes()).hexdigest() != row["hashes"][name]:
                raise ValueError(name)
        with Image.open(CACHE / row["partition"] / n) as im:
            imgs.append(im.convert("RGB"))
        with Image.open(CACHE / row["partition"] / ("m_" + n)) as im:
            v = np.asarray(im)
            assert set(np.unique(v)) <= {0, 1, 2, 3}
            masks.append((v >= 2).astype(np.uint8))
    return imgs, *masks


def build():
    import pyarrow.parquet as pq

    CACHE.mkdir(parents=True, exist_ok=True)
    docs = subprocess.check_output(
        [
            "git",
            "ls-tree",
            "-r",
            "--name-only",
            BASE,
            "AI/evaluations",
            "docs/research",
        ],
        text=True,
    ).splitlines()
    history = " ".join(docs)
    for name in docs:
        if Path(name).suffix in (".json", ".md"):
            history += " " + subprocess.check_output(
                ["git", "show", BASE + ":" + name]
            ).decode("utf8", errors="replace")
    trained_hashes = set(re.findall(r"\b[0-9a-f]{64}\b", history))
    for path in (ROOT.parents[1] / "output").glob("*/train/*201*.tif"):
        if not path.name.startswith("m_"):
            history += " " + path.name
    history = fold(history)

    def norm_locs():
        return {
            json.loads(x)["aoi"]
            for x in (
                ROOT / "data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl"
            )
            .read_text()
            .splitlines()
        }

    table = pq.read_table(
        io.BytesIO(
            request(
                "https://huggingface.co/datasets/isp-uv-es/dynamicearthnet-taco/resolve/"
                + TACO
                + "/.tacocat/sample.parquet"
            )
        )
    ).to_pylist()
    centers = {r["ml:aoi"]: [r["ml:lat"], r["ml:lon"]] for r in table}
    missing = []
    max_error = 0
    for loc in norm_locs():
        x, y, z = map(int, loc.split("_"))
        n = 2**z
        center = [
            math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / n)))),
            (x + 0.5) * 360 / n - 180,
        ]
        if loc in centers:
            max_error = max(max_error, distance(center, centers[loc]))
        else:
            centers[loc] = center
            missing.append(loc)
    if max_error > 8:
        raise ValueError(f"Unverified coordinate convention: {max_error}")
    gaz_raw = request("https://download.geonames.org/export/dump/cities15000.zip")
    gaz = [
        r.split("\t")
        for r in zipfile.ZipFile(io.BytesIO(gaz_raw))
        .read("cities15000.txt")
        .decode()
        .splitlines()
    ]
    api = json.loads(
        request("https://huggingface.co/api/datasets/" + REPO + "/revision/" + REV)
    )
    tiles = {}
    for file in api["siblings"]:
        path = file["rfilename"]
        if "/Images/T2019/" in path:
            name = path.split("/")[-1]
            tiles.setdefault(city(name), []).append((path.split("/")[0], name))
    old = [name.split("_")[-1] for name in tiles if fold(name) in history]
    oldpoints = [
        (r[8], (float(r[4]), float(r[5])))
        for r in gaz
        if fold(r[2]) in set(map(fold, old))
        and r[8] in {p[0] for p in REGIONS.values()}
    ]
    selected = []
    reject = {}
    noted = {}
    for loc in sorted(tiles, key=key):
        region, place = loc.split("_", 1)
        if fold(loc) in history or fold(place) in history:
            reject[loc] = "previous city ID or text mention"
            continue
        if region not in REGIONS:
            reject[loc] = "region not resolved"
            continue
        country, state = REGIONS[region]
        matches = [
            r
            for r in gaz
            if fold(r[2]) == fold(place)
            and r[8] == country
            and (not state or r[10] == state)
        ]
        if len(matches) != 1:
            reject[loc] = "ambiguous or inconsistent provider city"
            continue
        r = matches[0]
        coords = (float(r[4]), float(r[5]))
        dd = min(distance(coords, c) for c in centers.values())
        dt = min(
            (distance(coords, c) for k, c in oldpoints if k == country), default=10000
        )
        options = [(s, n) for s, n in tiles[loc] if "_C_2019_" in n]
        if min(dd, dt) < 50 or not options:
            reject[loc] = "within 50 km exclusion or no city-center tile"
            continue
        if any(distance(coords, v["city_center_lat_lon"]) < 50 for v in selected):
            reject[loc] = "near another fresh city"
            continue
        s, n = min(options, key=lambda v: key(v[1]))
        selected.append(
            dict(
                city=loc,
                geonames_id=r[0],
                city_center_lat_lon=coords,
                nearest_dynamic_km=dd,
                nearest_resolved_prior_city_km=dt,
                partition=s,
                tile=n,
            )
        )
        if len(selected) == 20:
            break

    def download(row):
        fetch(CACHE, row["partition"], row["tile"])
        names = [row["tile"], row["tile"].replace("_2019_", "_2024_")]
        row["hashes"] = {
            p: hashlib.sha256((CACHE / row["partition"] / p).read_bytes()).hexdigest()
            for n in names
            for p in (n, "m_" + n)
        }
        if any(row["hashes"][n] in trained_hashes for n in names):
            raise ValueError("Source image already reported")

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(download, selected))
    if not selected:
        raise ValueError("No verifiable fresh locations")
    out = dict(
        parent=BASE,
        source=REPO,
        revision=REV,
        license=api["cardData"]["license"],
        docs_scanned=docs,
        provider_city_ids=len(tiles),
        removed=reject,
        geonames_snapshot_sha256=hashlib.sha256(gaz_raw).hexdigest(),
        historical_dynamic_centers=centers,
        derived_missing_ids=missing,
        maximum_center_crosscheck_km=max_error,
        taco_revision=TACO,
        selected=selected,
        scope="Publisher city IDs, normalized text and central tile group; city centroid is a spatial screen, not a raster footprint. Xinjiang, Nile Delta and WorldFloods are different named study areas; pretrained encoder corpora cannot be audited tile by tile.",
    )
    (E / "followup-location-registry.json").write_text(json.dumps(out, indent=2) + "\n")
    print([r["city"] for r in selected], flush=True)


if __name__ == "__main__":
    build()
