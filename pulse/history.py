"""Keep a rolling history of results and compute uptime statistics."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

MAX_ENTRIES_PER_SITE = 2000  # ~41 days of checks every 30 minutes


def load(
    path: str | Path | None = None, url: str | None = None
) -> dict[str, list[dict]]:
    """Load history from a local file or from the published status page."""
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    if url:
        try:
            resp = httpx.get(url, timeout=15, follow_redirects=True)
            if resp.status_code == 200:
                return resp.json()
        except (httpx.HTTPError, ValueError):
            pass
    return {}


def append(
    history: dict[str, list[dict]], results: list[dict]
) -> dict[str, list[dict]]:
    for result in results:
        entries = history.setdefault(result["name"], [])
        entries.append(result)
        del entries[:-MAX_ENTRIES_PER_SITE]
    return history


def save(history: dict, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(history, separators=(",", ":")), encoding="utf-8")


def uptime_percent(entries: list[dict]) -> float | None:
    """Share of checks that were not "down". Degraded still counts as available."""
    if not entries:
        return None
    ok = sum(1 for e in entries if e["status"] != "down")
    return round(ok / len(entries) * 100, 2)


def avg_latency(entries: list[dict]) -> int | None:
    values = [e["latency_ms"] for e in entries if e.get("latency_ms") is not None]
    return round(sum(values) / len(values)) if values else None


def incidents(entries: list[dict]) -> list[dict]:
    """Group consecutive "down" checks into incidents (start, end, reason, checks)."""
    found, current = [], None
    for e in entries:
        if e["status"] == "down":
            if current is None:
                current = {
                    "start": e["checked_at"],
                    "end": e["checked_at"],
                    "reason": e.get("error"),
                    "checks": 0,
                }
            current["end"] = e["checked_at"]
            current["checks"] += 1
        elif current is not None:
            found.append(current)
            current = None
    if current is not None:
        current["ongoing"] = True
        found.append(current)
    return found
