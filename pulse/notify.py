"""Alert when a site changes state (goes down, or recovers)."""

from __future__ import annotations

import logging
import os

import httpx

log = logging.getLogger(__name__)


def state_changes(history: dict[str, list[dict]], results: list[dict]) -> list[str]:
    """Messages for sites whose status differs from their previous check."""
    messages = []
    for r in results:
        previous = history.get(r["name"], [])
        before = previous[-1]["status"] if previous else None
        if before is None or before == r["status"]:
            continue
        if r["status"] == "down":
            messages.append(
                f"🔴 {r['name']} is DOWN — {r.get('error') or 'no details'}\n{r['url']}"
            )
        elif before == "down":
            messages.append(
                f"🟢 {r['name']} is back UP ({r.get('latency_ms')} ms)\n{r['url']}"
            )
    return messages


def send(message: str) -> list[str]:
    sent = []
    with httpx.Client(timeout=15) as client:
        token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
        targets = []
        if token and chat:
            targets.append(
                (
                    "telegram",
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    {"chat_id": chat, "text": message},
                )
            )
        if os.getenv("DISCORD_WEBHOOK_URL"):
            targets.append(
                ("discord", os.environ["DISCORD_WEBHOOK_URL"], {"content": message})
            )
        if os.getenv("WEBHOOK_URL"):
            targets.append(("webhook", os.environ["WEBHOOK_URL"], {"text": message}))
        for name, url, payload in targets:
            try:
                client.post(url, json=payload).raise_for_status()
                sent.append(name)
            except httpx.HTTPError as exc:
                log.warning("%s notification failed: %s", name, exc)
    return sent
