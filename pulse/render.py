"""Render the static status page (one self-contained HTML file)."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape

from .history import avg_latency, incidents, uptime_percent

BARS = 60
COLORS = {"up": "#22c55e", "degraded": "#f59e0b", "down": "#ef4444", None: "#2a2f3a"}
LABELS = {"up": "Operational", "degraded": "Degraded", "down": "Down"}


def _bars(entries: list[dict]) -> str:
    recent = entries[-BARS:]
    padded = [None] * (BARS - len(recent)) + recent
    out = []
    for e in padded:
        if e is None:
            out.append(f'<i style="background:{COLORS[None]}" title="No data"></i>')
            continue
        tip = f"{e['checked_at'][:16].replace('T', ' ')} UTC · {LABELS[e['status']]}"
        if e.get("latency_ms") is not None:
            tip += f" · {e['latency_ms']} ms"
        if e.get("error"):
            tip += f" · {e['error']}"
        out.append(
            f'<i style="background:{COLORS[e["status"]]}" title="{escape(tip)}"></i>'
        )
    return "".join(out)


def _sparkline(entries: list[dict], width: int = 160, height: int = 36) -> str:
    values = [
        e["latency_ms"] for e in entries[-BARS:] if e.get("latency_ms") is not None
    ]
    if len(values) < 2:
        return ""
    hi, lo = max(values), min(values)
    span = (hi - lo) or 1
    step = width / (len(values) - 1)
    pts = " ".join(
        f"{i * step:.1f},{height - 4 - (v - lo) / span * (height - 8):.1f}"
        for i, v in enumerate(values)
    )
    return (
        f'<svg class="spark" viewBox="0 0 {width} {height}" width="{width}" height="{height}" aria-hidden="true">'
        f'<polyline points="{pts}" fill="none" stroke="#60a5fa" stroke-width="2" stroke-linejoin="round"/></svg>'
    )


def render(history: dict[str, list[dict]], title: str = "Status") -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    current = {
        name: entries[-1]["status"] for name, entries in history.items() if entries
    }
    if not current:
        overall, overall_cls = "No data yet", "degraded"
    elif all(s == "up" for s in current.values()):
        overall, overall_cls = "All systems operational", "up"
    elif any(s == "down" for s in current.values()):
        overall, overall_cls = "Some services are down", "down"
    else:
        overall, overall_cls = "Some services are degraded", "degraded"

    cards, incident_rows = [], []
    for name, entries in history.items():
        if not entries:
            continue
        last = entries[-1]
        up = uptime_percent(entries)
        avg = avg_latency(entries)
        ssl_days = last.get("ssl_days_left")
        ssl_txt = f"SSL {ssl_days} d" if ssl_days is not None else ""
        cards.append(f"""
      <article class="card">
        <header>
          <div><h2>{escape(name)}</h2><a href="{escape(last["url"])}" rel="noopener">{escape(last["url"])}</a></div>
          <span class="pill {last["status"]}">{LABELS[last["status"]]}</span>
        </header>
        <div class="bars">{_bars(entries)}</div>
        <footer>
          <span><b>{up:.2f}%</b> uptime</span>
          <span><b>{avg if avg is not None else "–"}</b> ms avg</span>
          <span>{ssl_txt}</span>
          {_sparkline(entries)}
        </footer>
      </article>""")
        for inc in reversed(incidents(entries)[-5:]):
            state = "Ongoing" if inc.get("ongoing") else "Resolved"
            incident_rows.append(
                f"<tr><td>{escape(name)}</td><td>{inc['start'][:16].replace('T', ' ')}</td>"
                f"<td>{inc['checks']}</td><td>{escape(inc['reason'] or '')}</td><td>{state}</td></tr>"
            )

    incidents_html = (
        "<table><thead><tr><th>Service</th><th>Started (UTC)</th><th>Failed checks</th><th>Reason</th><th>State</th>"
        "</tr></thead><tbody>" + "".join(incident_rows) + "</tbody></table>"
        if incident_rows
        else '<p class="muted">No incidents recorded. 🎉</p>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="Live uptime and response times, checked automatically by uptime-pulse.">
<style>
  :root {{ color-scheme: dark; --bg:#0b0e14; --card:#121722; --line:#1f2633; --text:#e6e9ef; --muted:#8b93a7; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }}
  main {{ max-width: 880px; margin: 0 auto; padding: 48px 20px 64px; }}
  h1 {{ font-size: 28px; margin: 0 0 6px; letter-spacing: -.02em; }}
  .muted {{ color: var(--muted); }}
  .banner {{ margin: 28px 0; padding: 18px 20px; border-radius: 12px; font-weight: 600;
             display:flex; gap:10px; align-items:center; }}
  .banner.up {{ background: #0f2a1a; border:1px solid #1d5c35; }}
  .banner.degraded {{ background: #2a220f; border:1px solid #6b531a; }}
  .banner.down {{ background: #2a1111; border:1px solid #6b1d1d; }}
  .dot {{ width:10px; height:10px; border-radius:50%; background: currentColor; box-shadow: 0 0 0 4px rgba(255,255,255,.06); }}
  .banner.up .dot {{ color:#22c55e; }} .banner.degraded .dot {{ color:#f59e0b; }} .banner.down .dot {{ color:#ef4444; }}
  .card {{ background: var(--card); border:1px solid var(--line); border-radius: 12px; padding: 18px 20px; margin-bottom: 14px; }}
  .card header {{ display:flex; justify-content:space-between; gap:12px; align-items:flex-start; }}
  .card h2 {{ font-size: 16px; margin: 0; }}
  .card a {{ color: var(--muted); font-size: 13px; text-decoration: none; word-break: break-all; }}
  .pill {{ font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }}
  .pill.up {{ background:#0f2a1a; color:#4ade80; }} .pill.degraded {{ background:#2a220f; color:#fbbf24; }}
  .pill.down {{ background:#2a1111; color:#f87171; }}
  .bars {{ display:grid; grid-template-columns: repeat({BARS}, 1fr); gap: 2px; margin: 16px 0 12px; }}
  .bars i {{ height: 30px; border-radius: 2px; display:block; }}
  .bars i:hover {{ opacity:.7; }}
  .card footer {{ display:flex; gap: 20px; align-items:center; color: var(--muted); font-size: 13px; flex-wrap: wrap; }}
  .card footer b {{ color: var(--text); }}
  .spark {{ margin-left:auto; }}
  h3 {{ margin: 36px 0 12px; font-size: 18px; }}
  table {{ width:100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align:left; padding: 8px 10px; border-bottom:1px solid var(--line); }}
  th {{ color: var(--muted); font-weight: 500; }}
  .foot {{ margin-top: 40px; font-size: 13px; }}
  .foot a {{ color: #60a5fa; }}
</style>
</head>
<body>
<main>
  <h1>{escape(title)}</h1>
  <p class="muted">Updated {now} · each bar is one check</p>
  <div class="banner {overall_cls}"><span class="dot"></span>{overall}</div>
  {"".join(cards)}
  <h3>Recent incidents</h3>
  {incidents_html}
  <p class="foot muted">Powered by <a href="https://github.com/Teixeira1221/uptime-pulse">uptime-pulse</a>
  · checks run on GitHub Actions</p>
</main>
</body>
</html>
"""
