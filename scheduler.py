"""APScheduler cron wrapper running on the asyncio event loop."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger


def schedule_interval(cron_expr: str) -> timedelta:
    """Gap between two consecutive runs of `cron_expr` — used as the fetch window."""
    trigger = CronTrigger.from_crontab(cron_expr)
    now = datetime.now(trigger.timezone)
    first = trigger.get_next_fire_time(None, now)
    second = trigger.get_next_fire_time(first, first)
    return second - first


def build_scheduler(cron_expr: str, job: Callable[[], Awaitable[None]]) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    trigger = CronTrigger.from_crontab(cron_expr)
    scheduler.add_job(job, trigger, misfire_grace_time=3600, id="newsletter_cycle")
    logger.info("Scheduled newsletter cycle: '{}'", cron_expr)
    return scheduler
