import asyncio

import httpx
import respx

from pulse.checks import Site, check_all, classify


def site(**kw):
    return Site(name="Shop", url="https://shop.example/", **kw)


def test_classify_up():
    assert classify(site(), 200, 120, "<html>", None) == ("up", None)


def test_classify_wrong_status_is_down():
    status, reason = classify(site(), 503, 80, "", None)
    assert status == "down" and "503" in reason


def test_classify_missing_keyword_is_down():
    status, reason = classify(
        site(keyword="Checkout"), 200, 80, "<p>Maintenance</p>", None
    )
    assert status == "down" and "Checkout" in reason


def test_classify_slow_is_degraded():
    status, _ = classify(site(max_latency_ms=500), 200, 900, "", None)
    assert status == "degraded"


def test_classify_error_is_down():
    assert classify(site(), None, None, "", "Timeout") == ("down", "Timeout")


@respx.mock
def test_check_all_runs_sites_concurrently():
    respx.get("https://ok.example/").mock(
        return_value=httpx.Response(200, text="Welcome")
    )
    respx.get("https://broken.example/").mock(return_value=httpx.Response(500))
    respx.get("https://slow.example/").mock(
        side_effect=httpx.ConnectTimeout("timed out")
    )
    sites = [
        Site("OK", "https://ok.example/", keyword="welcome"),
        Site("Broken", "https://broken.example/"),
        Site("Slow", "https://slow.example/"),
    ]
    results = {r.name: r for r in asyncio.run(check_all(sites, check_ssl=False))}
    assert results["OK"].status == "up"
    assert results["Broken"].status == "down" and results["Broken"].http_status == 500
    assert results["Slow"].status == "down" and results["Slow"].error == "Timeout"
