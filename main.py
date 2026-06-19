"""Newsletter bot entrypoint.

  uv run main.py --init   generate config/ from templates
  uv run main.py          start the bot (scheduler + Discord, runs forever)
  uv run main.py --now    run one fetch/rank/publish cycle immediately, then keep running
  uv run main.py --test   run one full fetch/rank/publish cycle, then exit
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import timedelta

from loguru import logger

from bot.fetcher import fetch_all
from bot.notifiers.discord import DiscordNotifier
from bot.ranker import rank
from init import run_init
from llm import make_client
from scheduler import build_scheduler, schedule_interval
from settings import load_feeds, load_interests, validate_startup


async def run_cycle(notifier: DiscordNotifier, llm_client, cfg) -> None:
    """One end-to-end pass: fetch -> rank -> publish. Errors are logged, not fatal."""
    try:
        feeds = load_feeds()
        lookback = (
            timedelta(days=cfg.lookback_days)
            if cfg.lookback_days is not None
            else schedule_interval(cfg.schedule)
        )
        items = await asyncio.to_thread(fetch_all, feeds, lookback)
        if not items:
            logger.info("No items in window; skipping cycle")
            return
        interests = load_interests()
        ranked = await asyncio.to_thread(rank, llm_client, interests, items, cfg.top_n)
        await notifier.publish(ranked)
    except Exception as e:  # noqa: BLE001 — keep the bot alive across cycles
        logger.exception("Newsletter cycle failed: {}", e)


async def run_once() -> None:
    """Run one full fetch/rank/publish cycle (incl. Discord), then exit."""
    cfg = validate_startup()
    llm_client = make_client(cfg.llm.provider, cfg.llm.key(), cfg.llm.model)
    notifier = DiscordNotifier(cfg, llm_client)

    async def _kickoff() -> None:
        # wait for the gateway so publish() has a channel, run the cycle, then stop
        await notifier.bot.wait_until_ready()
        await run_cycle(notifier, llm_client, cfg)
        await notifier.bot.close()

    asyncio.create_task(_kickoff())
    logger.info("Running one cycle (test mode)…")
    await notifier.start()


async def serve(run_now: bool) -> None:
    cfg = validate_startup()
    llm_client = make_client(cfg.llm.provider, cfg.llm.key(), cfg.llm.model)
    notifier = DiscordNotifier(cfg, llm_client)

    async def job() -> None:
        await run_cycle(notifier, llm_client, cfg)

    scheduler = build_scheduler(cfg.schedule, job)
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
    parser.add_argument("--init", action="store_true", help="generate config/")
    parser.add_argument(
        "--now", action="store_true", help="run one cycle immediately on startup"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="run one full fetch/rank/publish cycle, then exit",
    )
    args = parser.parse_args()

    if args.init:
        run_init()
        return

    if args.test:
        try:
            asyncio.run(run_once())
        except KeyboardInterrupt:
            logger.info("Shutting down.")
        return

    try:
        asyncio.run(serve(run_now=args.now))
    except KeyboardInterrupt:
        logger.info("Shutting down.")
        sys.exit(0)


if __name__ == "__main__":
    main()
