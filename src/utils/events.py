import discord
from discord.ext import commands

from src.config.command_release import CommandReleaseConfig


def setup_events(bot: commands.Bot, release_config: CommandReleaseConfig) -> None:
    is_synced = False

    @bot.event
    async def on_ready():
        nonlocal is_synced
        if not is_synced:
            await bot.tree.sync()
            for guild_id in release_config.test_guild_ids:
                await bot.tree.sync(guild=discord.Object(id=guild_id))
            is_synced = True
        print(f"Logged in as {bot.user}")




