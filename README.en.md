# x-free-reader

**[简体中文](README.md) · English**

Read X (Twitter) for free: single tweets, full X Articles, account timelines, and batch monitoring. No login, no cookies, no API key, no billing.

Data comes from the public mirror `api.fxtwitter.com`. When direct access is blocked by Cloudflare, it falls back to a headless browser.

## Why

The official X API bills per tweet and dies with `402 credits depleted`. Scraping x.com hits a login wall. This reads the third-party JSON mirror instead: one tweet or ten thousand, the price is the same — the tradeoff is that the mirror is unofficial and may change.

## What it does

| Task | Command |
|---|---|
| One tweet / full article | `xfetch.py status <url-or-id>` |
| Account timeline | `xfetch.py user <@handle> --hours 48` |
| Batch watch | `xfetch.py watch --accounts accounts.txt --out-dir out` |

Not supported: keyword search, reply threads, video files, cover images.

## Install

Python 3.9+, no dependencies for the direct channel:

```bash
git clone https://github.com/nykc2w55fv-boop/x-free-reader.git
cd x-free-reader
python3 scripts/xfetch.py status 2131543712190837060
```

Optional browser fallback (needed behind datacenter/proxy IPs):

```bash
pip3 install playwright
python3 -m playwright install chromium
```

## How it decides success

Not HTTP status. The mirror returns fake `200` with an empty `results` array, and fake `404 User not found` when it is throttling. Success means `code == 200` **and** non-empty results; anything else triggers a retry, then the browser channel.

## Use as an agent skill

- Hermes: copy the repo into `~/.hermes/skills/`.
- Codex / Claude Code: read [AGENTS.md](AGENTS.md) and [SKILL.md](SKILL.md).
- Any other bot: paste `SKILL.md` into the system prompt.

## Tests

Offline, no network:

```bash
python3 -m unittest discover -s tests -v
```

## Limits

- The mirror is unofficial. When X tightens access it can break entirely. Report the failure — do not silently switch to the official API, which costs 30x more.
- Read-only: no posting, liking, or following.
- Public data only.

## License

MIT, see [LICENSE](LICENSE).
