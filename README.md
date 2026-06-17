# Bespoke News

Self-hosted Python bot that fetches news from RSS feeds, ranks them with an LLM
against your stated interests, and posts the top items to Discord. Your 👍/👎
reactions continuously refine the interest profile.

```
RSS feeds ──▶ fetch (time-window) ──▶ LLM rank ──▶ Discord post (👍/👎)
                                                          │
              interests.md  ◀── learn keywords ◀── reaction
```

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)
- A Discord bot token + a channel to post in
- An API key for one LLM provider: Anthropic, OpenAI, or Google (Gemini)

## Setup

```bash
uv sync                 # install dependencies
uv run main.py --init   # generate config/ and .env from templates
```

`--init` copies `config.example/` → `config/` and `.env.example` → `.env`, then
prints what to edit:

| File | Edit |
|------|------|
| `config/feeds.yaml` | your RSS feeds (`url` + optional `tags`) |
| `config/interests.md` | natural-language description of what you care about |
| `config/settings.yaml` | Discord channel ID, schedule, `top_n`, LLM provider/model |
| `.env` | `DISCORD_TOKEN`, `DISCORD_GUILD_ID`, and your provider's API key |

`config/` and `.env` are gitignored — they hold your secrets and personal data.

### LLM provider

Set the provider and model in `config/settings.yaml`:

```yaml
llm:
  provider: "anthropic"      # anthropic | openai | gemini
  model: "claude-sonnet-4-6"
```

Provide the matching key in `.env` (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or
`GOOGLE_API_KEY`). Only the selected provider's key is required; startup fails
fast with a clear message if it's missing.

## Running

```bash
uv run main.py          # start the bot: scheduler + Discord, runs forever
uv run main.py --now    # also run one cycle immediately on startup
```

The bot stays connected to Discord (to serve reactions and slash commands) and
runs a fetch/rank/publish cycle on the cron schedule in `settings.yaml`
(default: Mondays 9 AM, `0 9 * * MON`). Set `SCHEDULE` in `.env` to override the
YAML schedule without editing config.

## Discord bot setup

1. Create an application + bot at <https://discord.com/developers/applications>.
2. Copy the bot token into `.env` as `DISCORD_TOKEN`. Put your server ID in
   `DISCORD_GUILD_ID` (right-click server → Copy Server ID; requires Developer Mode).
3. Copy the target channel's ID into `config/settings.yaml` → `discord.channel_id`.
4. Invite the bot with these scopes/permissions:
   - **Scopes:** `bot`, `applications.commands`
   - **Permissions:** View Channel, Send Messages, Add Reactions, Read Message History
5. **Gateway Intents** (Bot settings): no privileged intents are required — the
   bot uses the default intents plus reactions.

### Slash commands

Synced to your guild on startup:

- `/feed add <url> [tags]` — subscribe to a feed (comma-separated tags optional)
- `/feed remove <url>` — unsubscribe
- `/feed list` — show current feeds

## How reaction learning works

Each posted item gets 👍/👎 auto-attached. When you react:

- 👍 → the item's keywords are appended to `### Positive`
- 👎 → appended to `### Negative`

…under the `## Learned Keywords` section of `config/interests.md`. Keywords come
from the feed/entry tags when present, otherwise the LLM extracts them from the
title. Duplicates are skipped. These learned keywords feed back into the next
ranking pass.

> Note: the message→item mapping is in-memory, so reactions are learned for items
> posted during the current process lifetime. Restarting the bot clears it.

## Project layout

```
bot/
  fetcher.py            RSS fetch & parse (time-window filtered)
  ranker.py             LLM ranking -> top N
  notifier.py           abstract notifier base class
  notifiers/discord.py  Discord publishing + reactions + slash commands
  tracker.py            reaction -> interests.md keyword learning
llm/
  base.py               abstract LLM client
  anthropic_client.py   / openai_client.py / gemini_client.py
  __init__.py           make_client() factory
settings.py             env (pydantic-settings) + YAML config loading/validation
init.py                 --init flow
scheduler.py            APScheduler cron
main.py                 entrypoint
config.example/         committed templates
```

### Extending

- **Add a notifier** (e.g. Slack): subclass `bot/notifier.py:Notifier` and
  implement `publish()`.
- **Add an LLM provider:** subclass `llm/base.py:LLMClient`, implement
  `complete()`, and register it in `llm/__init__.py:make_client`.
