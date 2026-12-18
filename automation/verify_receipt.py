"""Verify a single completed resume run against the public snapshot without logging raw output."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys


def verify(receipt, health=None):
    if not isinstance(receipt, dict):
        raise ValueError("Missing job result")
    stage = receipt.get("stage")
    if receipt.get("state") not in ("ok", "deferred"):
        if stage not in ("startup", "collection", "notices", "indexing", "publication"):
            stage = "unknown"
        status = receipt.get("http")
        detail = f" (HTTP {status})" if type(status) is int and 400 <= status <= 599 else ""
        raise ValueError(f"Paper job failed during {stage}{detail}")
    snapshot = receipt.get("snapshot")
    if not isinstance(snapshot, dict) or snapshot.get("status") not in ("published", "unchanged"):
        raise ValueError("Missing Azure publication receipt")
    for key, minimum, maximum in (("papers", 1, 400), ("passages", 0, 1600)):
        count = snapshot.get(key)
        if type(count) is not int or not minimum <= count <= maximum:
            raise ValueError("Invalid publication counts")
    stamp = snapshot.get("captured_at")
    try:
        captured = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - captured).total_seconds()
    except (AttributeError, ValueError, TypeError):
        raise ValueError("Invalid capture time") from None
    if not -300 <= age <= 1800:
        raise ValueError("Receipt is outside this run's time window")
    if health is not None:
        live = health.get("paper_snapshot") if isinstance(health, dict) else None
        if (not isinstance(live, dict) or live.get("current") is not True or
                any(snapshot[key] != live.get(key) for key in ("captured_at", "papers", "passages"))):
            raise ValueError("Live snapshot differs from the publication receipt")
    return snapshot


if __name__ == "__main__":
    try:
        row = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
        live_check = len(sys.argv) == 3
        live_health = json.loads(Path(sys.argv[2]).read_text(encoding="utf8")) if live_check else {}
        if live_check and not isinstance(live_health, dict):
            raise ValueError("Invalid health response")
        result = verify(row, live_health if live_check else None)
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        sys.exit("Expected one completed resume job and a readable response.")
    except ValueError as exc:
        sys.exit(str(exc))
    if live_check:
        print("Live index matches this run's timestamp and counts.")
    else:
        print("n8n published", result["papers"], "papers and", result["passages"], "passages.")
        if row["state"] == "deferred":
            known = {"arxiv-astronomy", "arxiv-imagery", "ntrs", "crossref-updates"}
            pending = sorted(known.intersection(row.get("deferred") or []))
            print("::warning::Some sources deferred updates. Check source freshness for",
                  ", ".join(pending) or "the feed")
