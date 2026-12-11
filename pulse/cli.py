"""uptime-pulse command line.

python -m pulse run   [-c sites.yaml] [--history public/history.json] [--out public]
python -m pulse check [-c sites.yaml]          # print results only
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from . import __version__, history
from .checks import check_all
from .config import ConfigError, load_config
from .notify import send, state_changes
from .render import render

log = logging.getLogger("pulse")
ICONS = {"up": "🟢", "degraded": "🟡", "down": "🔴"}


def _print(results) -> None:
    for r in results:
        latency = f"{r.latency_ms} ms" if r.latency_ms is not None else "–"
        ssl_txt = f"SSL {r.ssl_days_left}d" if r.ssl_days_left is not None else ""
        log.info(
            "%s %-28s %-9s %8s  %-9s %s",
            ICONS[r.status],
            r.name,
            r.status,
            latency,
            ssl_txt,
            r.error or "",
        )


def cmd_check(args) -> int:
    cfg = load_config(args.config)
    results = asyncio.run(check_all(cfg["sites"], check_ssl=not args.no_ssl))
    _print(results)
    return 1 if any(r.status == "down" for r in results) else 0


def cmd_run(args) -> int:
    cfg = load_config(args.config)
    out = Path(args.out)
    remote = (
        f"{cfg['public_url'].rstrip('/')}/history.json"
        if cfg.get("public_url")
        else None
    )
    hist = {} if args.fresh else history.load(args.history, remote)

    results = asyncio.run(check_all(cfg["sites"], check_ssl=not args.no_ssl))
    _print(results)
    dicts = [r.to_dict() for r in results]

    for message in state_changes(hist, dicts):
        log.info(message)
        if not args.no_alerts:
            send(message)

    # Drop history for sites that were removed from the config.
    names = {s.name for s in cfg["sites"]}
    hist = {k: v for k, v in hist.items() if k in names}
    history.append(hist, dicts)

    out.mkdir(parents=True, exist_ok=True)
    history.save(hist, out / "history.json")
    (out / "index.html").write_text(render(hist, cfg["title"]), encoding="utf-8")
    log.info("Status page written to %s", out / "index.html")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pulse", description="Website monitoring with a static status page."
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for name, func, help_text in (
        ("run", cmd_run, "Check, update history and build the page"),
        ("check", cmd_check, "Check and print results only"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("-c", "--config", default="sites.yaml")
        p.add_argument(
            "--no-ssl", action="store_true", help="Skip the SSL certificate check"
        )
        p.set_defaults(func=func)
        if name == "run":
            p.add_argument(
                "--history",
                default="public/history.json",
                help="Local history file (if present)",
            )
            p.add_argument(
                "--out", default="public", help="Output folder for the status page"
            )
            p.add_argument("--no-alerts", action="store_true")
            p.add_argument("--fresh", action="store_true", help="Start a new history (ignore the published one)")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        return args.func(args)
    except ConfigError as exc:
        log.error("Config error: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
