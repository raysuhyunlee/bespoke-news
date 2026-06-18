"""Newsletter bot entrypoint.

  uv run main.py --init   generate config/ and .env from templates
  uv run main.py          start the bot (scheduler + Discord, runs forever)
  uv run main.py --now    run one fetch/rank/publish cycle immediately, then keep running
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from loguru import logger

from bot.fetcher import fetch_all
from bot.notifiers.discord import DiscordNotifier
from bot.ranker import rank
from init import run_init
from llm import make_client
from scheduler import build_scheduler
from settings import load_feeds, load_interests, validate_startup


async def run_cycle(notifier: DiscordNotifier, llm_client, settings) -> None:
    """One end-to-end pass: fetch -> rank -> publish. Errors are logged, not fatal."""
    try:
        feeds = load_feeds()
        items = await asyncio.to_thread(fetch_all, feeds, settings.lookback_days)
        if not items:
            logger.info("No items in window; skipping cycle")
            return
        interests = load_interests()
        ranked = await asyncio.to_thread(rank, llm_client, interests, items, settings.top_n)
        await notifier.publish(ranked)
    except Exception as e:  # noqa: BLE001 — keep the bot alive across cycles
        logger.exception("Newsletter cycle failed: {}", e)


async def serve(run_now: bool) -> None:
    settings = validate_startup()
    llm_client = make_client(
        settings.llm_provider, settings.key_for(settings.llm_provider), settings.llm_model
    )
    notifier = DiscordNotifier(settings, llm_client)

    async def job() -> None:
        await run_cycle(notifier, llm_client, settings)

    scheduler = build_scheduler(settings.schedule, job)
    scheduler.start()

    if run_now:
        # defer until the gateway is connected so publish() has a channel
        async def _kickoff() -> None:
            await notifier.bot.wait_until_ready()
            await job()

        asyncio.create_task(_kickoff())

    logger.info("Starting Discord bot…")
    await notifier.start()


def main() -> None:
    parser = argparse.ArgumentParser(prog="newsletter-bot")
    parser.add_argument("--init", action="store_true", help="generate config/ and .env")
    parser.add_argument(
        "--now", action="store_true", help="run one cycle immediately on startup"
    )
    args = parser.parse_args()

    if args.init:
        run_init()
        return

    try:
        asyncio.run(serve(run_now=args.now))
    except KeyboardInterrupt:
        logger.info("Shutting down.")
        sys.exit(0)


if __name__ == "__main__":
    main()
