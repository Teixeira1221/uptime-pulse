from __future__ import annotations

from pathlib import Path

import yaml

from .checks import Site


class ConfigError(ValueError):
    pass


def load_config(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    sites = []
    for i, raw in enumerate(data.get("sites", []), start=1):
        if not isinstance(raw, dict) or not raw.get("name") or not raw.get("url"):
            raise ConfigError(f"Site #{i} needs 'name' and 'url'")
        sites.append(
            Site(
                name=str(raw["name"]),
                url=str(raw["url"]),
                expect_status=int(raw.get("expect_status", 200)),
                keyword=raw.get("keyword"),
                max_latency_ms=int(raw.get("max_latency_ms", 3000)),
            )
        )
    if not sites:
        raise ConfigError("No sites configured")
    names = [s.name for s in sites]
    if len(names) != len(set(names)):
        raise ConfigError("Site names must be unique")
    return {
        "title": data.get("title", "Status"),
        "public_url": data.get("public_url"),
        "sites": sites,
    }
