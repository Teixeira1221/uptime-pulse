from pulse import history
from pulse.notify import state_changes
from pulse.render import render


def entry(status, t, latency=100, error=None):
    return {
        "name": "API",
        "url": "https://api.example",
        "checked_at": t,
        "status": status,
        "http_status": 200,
        "latency_ms": latency,
        "ssl_days_left": 80,
        "error": error,
    }


def test_uptime_and_latency():
    entries = [
        entry("up", "1"),
        entry("degraded", "2", 300),
        entry("down", "3", None),
        entry("up", "4", 200),
    ]
    assert history.uptime_percent(entries) == 75.0
    assert history.avg_latency(entries) == 200
    assert history.uptime_percent([]) is None


def test_incidents_group_consecutive_failures():
    entries = [
        entry("up", "t1"),
        entry("down", "t2", error="HTTP 500"),
        entry("down", "t3"),
        entry("up", "t4"),
        entry("down", "t5"),
    ]
    found = history.incidents(entries)
    assert len(found) == 2
    assert found[0] == {"start": "t2", "end": "t3", "reason": "HTTP 500", "checks": 2}
    assert found[1]["ongoing"] is True


def test_append_caps_history(monkeypatch):
    monkeypatch.setattr(history, "MAX_ENTRIES_PER_SITE", 3)
    hist = {}
    for i in range(5):
        history.append(hist, [entry("up", str(i))])
    assert [e["checked_at"] for e in hist["API"]] == ["2", "3", "4"]


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "h.json"
    history.save({"API": [entry("up", "1")]}, path)
    assert history.load(path)["API"][0]["status"] == "up"
    assert history.load(tmp_path / "missing.json") == {}


def test_state_changes_only_on_transition():
    hist = {"API": [entry("up", "1")]}
    assert state_changes(hist, [entry("up", "2")]) == []
    down = state_changes(hist, [entry("down", "2", error="Timeout")])
    assert len(down) == 1 and "DOWN" in down[0]
    recovered = state_changes({"API": [entry("down", "1")]}, [entry("up", "2")])
    assert "back UP" in recovered[0]
    assert state_changes({}, [entry("down", "1")]) == []  # first check ever: no alert


def test_render_page():
    html = render(
        {
            "API": [
                entry("up", "2026-01-01T10:00:00+00:00"),
                entry("down", "2026-01-01T10:30:00+00:00", error="HTTP <500>"),
            ]
        },
        "My Status",
    )
    assert "<title>My Status</title>" in html
    assert "Some services are down" in html
    assert "HTTP &lt;500&gt;" in html  # escaped
    assert "50.00%" in html
