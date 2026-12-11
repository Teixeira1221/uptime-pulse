# uptime-pulse

[![CI](https://github.com/Teixeira1221/uptime-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/Teixeira1221/uptime-pulse/actions/workflows/ci.yml)
[![Monitor](https://github.com/Teixeira1221/uptime-pulse/actions/workflows/monitor.yml/badge.svg)](https://github.com/Teixeira1221/uptime-pulse/actions/workflows/monitor.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

**Website monitoring with alerts and a public status page, hosted for free on GitHub Actions and GitHub Pages.**

**▶ Live status page:** https://teixeira1221.github.io/uptime-pulse/

![Status page](docs/status-page.png)

## What it checks

Every 30 minutes, for each site:

| Check | Result |
|---|---|
| HTTP status code | **Down** if it is not the expected code (default `200`) |
| Required keyword on the page | **Down** if the text is missing (catches blank pages and maintenance screens) |
| Response time | **Degraded** when slower than `max_latency_ms` |
| SSL certificate expiry | **Degraded** when it expires in less than 14 days |
| Timeouts and connection errors | **Down** |

All sites are checked in parallel with `asyncio` and `httpx`.

## Features

- **Static status page:** uptime %, the last 60 checks as coloured bars, a response-time chart, SSL days left and an incident log.
- **Alerts when a site goes down or comes back up** on Telegram, Discord or any webhook. You only get one alert per change, not one on every check.
- **No server and no database.** The history is a JSON file published with the page, and each run reads it back from there.
- **Incidents** are built from consecutive failed checks, with start time, duration and reason.

## Quick start

```bash
git clone https://github.com/Teixeira1221/uptime-pulse.git
cd uptime-pulse
pip install -r requirements.txt

python -m pulse check            # check all sites and print the results
python -m pulse run --out public # check + build public/index.html
```

```
🟢 Portfolio                    up          184 ms  SSL 53d
🟢 GitHub API                   up           93 ms  SSL 62d
🔴 Old landing page             down        212 ms           Keyword not found: 'Sign up'
```

## Configuration (`sites.yaml`)

```yaml
title: "My Service Status"
public_url: "https://<user>.github.io/uptime-pulse"   # where history.json is read back from

sites:
  - name: "Shop"
    url: "https://shop.example.com/"
    keyword: "Add to cart"     # optional
    max_latency_ms: 2000       # optional, default 3000
    expect_status: 200         # optional
```

## Host your own status page

1. Fork this repository.
2. Edit `sites.yaml` and set `public_url` to `https://<your-user>.github.io/uptime-pulse`.
3. Go to **Settings → Pages** and set **Source** to **GitHub Actions**.
4. Optional: add `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` or `DISCORD_WEBHOOK_URL` in **Settings → Secrets and variables → Actions**.
5. Start the **Monitor** workflow from the **Actions** tab. After that it runs every 30 minutes.

## Project structure

```
pulse/
├── checks.py    # async HTTP checks, SSL expiry, up/degraded/down rules
├── history.py   # rolling history, uptime %, incidents
├── render.py    # self-contained HTML status page
├── notify.py    # alerts on state changes
├── config.py    # YAML loading and validation
└── cli.py       # `run` and `check` commands
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

## License

MIT © Gabriel Teixeira
