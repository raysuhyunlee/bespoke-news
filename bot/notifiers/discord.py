"""Discord notifier: posts ranked items, attaches 👍/👎, learns from reactions,
and serves /feed slash commands."""

from __future__ import annotations

import asyncio

import discord
from discord import app_commands
from discord.ext import commands
from loguru import logger

from llm.base import LLMClient
from settings import Feed, Settings, load_feeds, save_feeds

from ..fetcher import NewsItem
from ..notifier import Notifier
from ..tracker import THUMBS_DOWN, THUMBS_UP, record_reaction


class DiscordNotifier(Notifier):
    def __init__(self, settings: Settings, llm_client: LLMClient) -> None:
        self.channel_id = settings.discord_channel_id
        self.guild_id = settings.discord_guild_id
        self.token = settings.discord_token
        self.llm = llm_client

        intents = discord.Intents.default()
        intents.reactions = True
        intents.guilds = True
        self.bot = commands.Bot(command_prefix="!", intents=intents)

        # message_id -> the news item it represents (in-memory; reactions
        # only learn from items posted in the current process lifetime)
        self._messages: dict[int, NewsItem] = {}

        self._register_events()
        self._register_commands()

    async def start(self) -> None:
        await self.bot.start(self.token)

    async def _get_channel(self) -> discord.abc.Messageable:
        channel = self.bot.get_channel(self.channel_id)
        if channel is None:
            channel = await self.bot.fetch_channel(self.channel_id)
        return channel  # type: ignore[return-value]

    async def publish(self, items: list[NewsItem]) -> None:
        if not items:
            logger.info("Nothing to publish")
            return
        channel = await self._get_channel()
        for rank, item in enumerate(items, start=1):
            content = f"{rank}. [{item.title}]({item.url})\n> {item.reason}"
            msg = await channel.send(content)
            await msg.add_reaction(THUMBS_UP)
            await msg.add_reaction(THUMBS_DOWN)
            self._messages[msg.id] = item
        logger.info("Published {} items to channel {}", len(items), self.channel_id)

    def _register_events(self) -> None:
        @self.bot.event
        async def on_ready() -> None:  # noqa: D401
            guild = discord.Object(id=self.guild_id)
            self.bot.tree.copy_global_to(guild=guild)
            await self.bot.tree.sync(guild=guild)
            logger.info("Discord ready as {}", self.bot.user)

        @self.bot.event
        async def on_reaction_add(
            reaction: discord.Reaction, user: discord.abc.User
        ) -> None:
            if user.bot:
                return
            item = self._messages.get(reaction.message.id)
            if item is None:
                return
            emoji = str(reaction.emoji)
            if emoji == THUMBS_UP:
                positive = True
            elif emoji == THUMBS_DOWN:
                positive = False
            else:
                return
            # record_reaction does blocking file IO (+ maybe an LLM call)
            await asyncio.to_thread(record_reaction, self.llm, item, positive)

    def _register_commands(self) -> None:
        feed_group = app_commands.Group(name="feed", description="Manage RSS feeds")

        @feed_group.command(name="add", description="Add an RSS feed")
        @app_commands.describe(url="Feed URL", tags="Comma-separated tags (optional)")
        async def feed_add(
            interaction: discord.Interaction, url: str, tags: str = ""
        ) -> None:
            feeds = load_feeds()
            if any(f.url == url for f in feeds):
                await interaction.response.send_message(
                    f"Already subscribed: {url}", ephemeral=True
                )
                return
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            feeds.append(Feed(url=url, tags=tag_list))
            save_feeds(feeds)
            await interaction.response.send_message(f"Added feed: {url}", ephemeral=True)

        @feed_group.command(name="remove", description="Remove an RSS feed")
        @app_commands.describe(url="Feed URL to remove")
        async def feed_remove(interaction: discord.Interaction, url: str) -> None:
            feeds = load_feeds()
            kept = [f for f in feeds if f.url != url]
            if len(kept) == len(feeds):
                await interaction.response.send_message(
                    f"Not found: {url}", ephemeral=True
                )
                return
            save_feeds(kept)
            await interaction.response.send_message(
                f"Removed feed: {url}", ephemeral=True
            )

        @feed_group.command(name="list", description="List subscribed RSS feeds")
        async def feed_list(interaction: discord.Interaction) -> None:
            feeds = load_feeds()
            if not feeds:
                await interaction.response.send_message("No feeds.", ephemeral=True)
                return
            lines = [
                f"- {f.url}" + (f"  [{', '.join(f.tags)}]" if f.tags else "")
                for f in feeds
            ]
            await interaction.response.send_message(
                "**Feeds:**\n" + "\n".join(lines), ephemeral=True
            )

        self.bot.tree.add_command(feed_group)
