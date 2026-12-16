"""Generate inactive n8n imports for a dedicated Linux host, with no Docker DNS."""
import argparse
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "workflows"
JOBS = {"collect", "resume", "notices", "report", "evaluate", "train"}


def render(folder, source=SOURCE):
    paths = sorted(source.glob("*.json"))
    if {p.stem for p in paths} != JOBS:
        raise ValueError("Expected exactly six NVIP workflows")
    payloads = {}
    seen = set()
    for path in paths:
        job = json.loads(path.read_bytes())
        if job["id"] in seen or job.get("active") is not False or job["settings"]["timezone"] != "Africa/Cairo":
            raise ValueError("Workflow identity, activation or schedule changed")
        seen.add(job["id"])
        requests = [n for n in job["nodes"] if n["type"] == "n8n-nodes-base.httpRequest"]
        if len(requests) != 1:
            raise ValueError("Unexpected job request count")
        params = requests[0]["parameters"]
        route = "/jobs/" + path.stem
        if params["method"] != "POST" or params["url"] != "http://feed:8792" + route:
            raise ValueError("Unexpected job destination")
        params["url"] = "http://127.0.0.1:8792" + route
        payloads[path.name] = json.dumps(job, indent=2, ensure_ascii=False)
    if folder.resolve() == source.resolve() or (folder.exists() and any(folder.iterdir())):
        raise ValueError("Use a fresh output directory")
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in payloads.items():
        (folder / name).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    render(parser.parse_args().folder)
