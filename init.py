"""--init: generate config/ from config.example/."""

from __future__ import annotations

import shutil

from settings import CONFIG_DIR, EXAMPLE_DIR

INSTRUCTIONS = """\
Config files created at config/.
Please edit the following before running:
  - config/feeds.yaml      -> add your RSS feeds
  - config/interests.md    -> describe your interests
  - config/settings.yaml   -> Discord IDs/token, API keys, LLM provider/model, schedule
Then run: uv run main.py
"""


def run_init() -> None:
    if CONFIG_DIR.exists():
        print(f"config/ already exists at {CONFIG_DIR} — leaving it untouched.")
    else:
        shutil.copytree(EXAMPLE_DIR, CONFIG_DIR)
        print(f"Copied {EXAMPLE_DIR.name}/ -> {CONFIG_DIR.name}/")

    print("\n" + INSTRUCTIONS)
