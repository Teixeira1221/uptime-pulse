"""Run the checks for each monitored site."""

from __future__ import annotations

import asyncio
import socket
import ssl
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx


@dataclass
class Site:
    name: str
    url: str
    expect_status: int = 200
    keyword: str | None = None  # text that must appear on the page
    max_latency_ms: int = 3000  # slower than this counts as "degraded"


@dataclass
class CheckResult:
    name: str
    url: str
    checked_at: str
    status: str  # "up" | "degraded" | "down"
    http_status: int | None
    latency_ms: int | None
    ssl_days_left: int | None
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def ssl_days_left(hostname: str, port: int = 443, timeout: float = 10.0) -> int | None:
    """Days until the TLS certificate of ``hostname`` expires."""
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((hostname, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as tls:
                cert = tls.getpeercert()
    except (OSError, ssl.SSLError):
        return None
    expires = datetime.fromtimestamp(
        ssl.cert_time_to_seconds(cert["notAfter"]), tz=timezone.utc
    )
    return (expires - datetime.now(timezone.utc)).days


def classify(
    site: Site,
    http_status: int | None,
    latency_ms: int | None,
    body: str,
    error: str | None,
) -> tuple[str, str | None]:
    """Turn raw measurements into up / degraded / down plus a reason."""
    if error:
        return "down", error
    if http_status != site.expect_status:
        return "down", f"HTTP {http_status} (expected {site.expect_status})"
    if site.keyword and site.keyword.lower() not in body.lower():
        return "down", f"Keyword not found: {site.keyword!r}"
    if latency_ms is not None and latency_ms > site.max_latency_ms:
        return "degraded", f"Slow response: {latency_ms} ms"
    return "up", None


async def check_site(
    client: httpx.AsyncClient, site: Site, check_ssl: bool = True
) -> CheckResult:
    started = time.perf_counter()
    http_status = latency = None
    body, error = "", None
    try:
        resp = await client.get(site.url, follow_redirects=True)
        latency = int((time.perf_counter() - started) * 1000)
        http_status, body = resp.status_code, resp.text
    except httpx.TimeoutException:
        error = "Timeout"
    except httpx.HTTPError as exc:
        error = f"{type(exc).__name__}: {exc}"[:200]

    status, reason = classify(site, http_status, latency, body, error)

    days = None
    parsed = urlparse(site.url)
    if check_ssl and parsed.scheme == "https" and parsed.hostname:
        days = await asyncio.to_thread(ssl_days_left, parsed.hostname)
        if days is not None and days < 14 and status == "up":
            status, reason = "degraded", f"SSL certificate expires in {days} days"

    return CheckResult(
        name=site.name,
        url=site.url,
        checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        status=status,
        http_status=http_status,
        latency_ms=latency,
        ssl_days_left=days,
        error=reason,
    )


async def check_all(
    sites: list[Site], timeout: float = 15.0, check_ssl: bool = True
) -> list[CheckResult]:
    headers = {
        "User-Agent": "uptime-pulse/1.0 (+https://github.com/Teixeira1221/uptime-pulse)"
    }
    async with httpx.AsyncClient(timeout=timeout, headers=headers) as client:
        return await asyncio.gather(*(check_site(client, s, check_ssl) for s in sites))
