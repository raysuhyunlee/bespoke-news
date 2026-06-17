"""--init: generate config/ from config.example/ and an .env from .env.example."""

from __future__ import annotations

import shutil
from pathlib import Path

from settings import CONFIG_DIR, EXAMPLE_DIR, ROOT

INSTRUCTIONS = """\
Config files created at config/.
Please edit the following before running:
  - config/feeds.yaml      -> add your RSS feeds
  - config/interests.md    -> describe your interests
  - config/settings.yaml   -> set your Discord channel ID and LLM provider
  - .env                   -> add your API keys (copy from .env.example)
Then run: uv run main.py
"""


def run_init() -> None:
    if CONFIG_DIR.exists():
        print(f"config/ already exists at {CONFIG_DIR} — leaving it untouched.")
    else:
        shutil.copytree(EXAMPLE_DIR, CONFIG_DIR)
        print(f"Copied {EXAMPLE_DIR.name}/ -> {CONFIG_DIR.name}/")

    env_path = ROOT / ".env"
    env_example = ROOT / ".env.example"
    if not env_path.exists() and env_example.exists():
        shutil.copyfile(env_example, env_path)
        print("Created .env from .env.example")

    print("\n" + INSTRUCTIONS)
