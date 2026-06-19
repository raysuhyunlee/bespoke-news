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
uv run main.py --init   # generate config/ from templates
```

`--init` copies `config.example/` → `config/`, then prints what to edit:

| File | Edit |
|------|------|
| `config/feeds.yaml` | your RSS feeds (`url` + optional `tags`) |
| `config/interests.md` | natural-language description of what you care about |
| `config/settings.yaml` | all settings: Discord IDs/token, API keys, LLM provider/model, `schedule`, `top_n` |

`config/` is gitignored — it holds your secrets and personal data.

### LLM provider

Set the provider and model in `config/settings.yaml`:

```yaml
llm:
  provider: "anthropic"      # anthropic | openai | gemini
  model: "claude-sonnet-4-6"
```

Provide the matching key under `llm` in `config/settings.yaml`
(`anthropic_api_key`, `openai_api_key`, or `google_api_key`). Only the selected
provider's key is required; startup fails fast with a clear message if it's missing.

## Running

```bash
uv run main.py          # start the bot: scheduler + Discord, runs forever
uv run main.py --now    # also run one cycle immediately on startup
```

The bot stays connected to Discord (to serve reactions and slash commands) and
runs a fetch/rank/publish cycle on the cron schedule from `schedule` in
`config/settings.yaml` (default: Mondays 9 AM, `0 9 * * MON`). The fetch window
defaults to the schedule interval (e.g. weekly → last 7 days), so each run covers
exactly the time since the previous one; set `lookback_days` to override it.

## Discord bot setup

1. Create an application + bot at <https://discord.com/developers/applications>.
2. Copy the bot token into `config/settings.yaml` as `discord.token`. Put your
   server ID in `discord.guild_id` (right-click server → Copy Server ID; requires
   Developer Mode).
3. Copy the target channel's ID into `config/settings.yaml` as `discord.channel_id`.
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

