"""Resolve seasonal acquisition candidates without accessing image pixels or reference labels."""
import argparse
import json
from pathlib import Path
import time
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen

HOST = "earth-search.aws.element84.com"


def pick(area, year):
    lon, lat = area["lon"], area["lat"]
    start, end = area["window"]
    query = urlencode(dict(collections="sentinel-2-l2a", limit=100,
                           datetime=f"{year}-{start}T00:00:00Z/{year}-{end}T23:59:59Z",
                           bbox=f"{lon-.0001},{lat-.0001},{lon+.0001},{lat+.0001}"))
    url = "https://" + HOST + "/v1/search?" + query
    items = {}
    while url:
        if urlparse(url).hostname != HOST or urlparse(url).scheme != "https":
            raise ValueError("Unexpected paging URL")
        with urlopen(url, timeout=40) as response:
            page = json.load(response)
        for item in page["features"]:
            prop = item["properties"]
            items[item["id"]] = dict(id=item["id"], date=prop["datetime"],
                                     cloud_percentage=prop.get("eo:cloud_cover", 100),
                                     assets=sorted(set(item["assets"]) & {"visual", "scl", "nir", "swir16"}))
        link = next((r for r in page["links"] if r["rel"] == "next"), None)
        if link and link.get("method", "GET") != "GET":
            raise ValueError("Unexpected paging method")
        url = link["href"] if link else None
    best = min(items.values(), key=lambda x: (x["cloud_percentage"], x["id"]))
    return dict(n=len(items), selected=best)


def main(protocol, output):
    config = json.loads(protocol.read_bytes())
    results = {}
    for area in config["areas"]:
        for year in config["years"]:
            key = f"{area['id']}/{year}"
            for attempt in range(3):
                try:
                    results[key] = pick(area, year)
                    break
                except (ValueError, OSError, KeyError) as e:
                    if attempt == 2:
                        results[key] = dict(error=type(e).__name__)
                    else:
                        time.sleep(2 ** attempt)
            print(key, results[key], flush=True)
            output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
            time.sleep(.5)
    if any("error" in x for x in results.values()):
        raise SystemExit("Incomplete catalog results")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("protocol", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    main(args.protocol, args.output)
