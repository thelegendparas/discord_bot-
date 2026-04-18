import discord
from discord.ext import commands
from discord import app_commands
from dataclasses import dataclass

from src.config.command_release import CommandReleaseConfig
from src.services.user_service import (
    get_user_coins,
    get_user_privilege_level,
    upsert_user_privilege_level,
)
from src.utils.command_logger import log_command_usage


@dataclass
class SlashCommandMeta:
    name: str
    description: str
    default_global: bool


def setup_commands(bot: commands.Bot, release_config: CommandReleaseConfig) -> None:
    @bot.command()
    async def ping(ctx):
        await ctx.send("Pong!")

    set_privilege_meta = SlashCommandMeta(
        name="set_privilege",
        description="Set a user's privilege level.",
        default_global=True,
    )
    show_balance_meta = SlashCommandMeta(
        name="show_balance",
        description="Show a user's coin balance.",
        default_global=True,
    )

    @app_commands.describe(
        member="User whose privilege you want to update",
        privilege_level="New privilege level",
    )
    async def set_privilege(
        interaction: discord.Interaction, member: discord.Member, privilege_level: int
    ):
        requester_level = get_user_privilege_level(interaction.user.id)
        if requester_level < 10:
            log_command_usage(
                actor_id=interaction.user.id,
                actor_name=interaction.user.name,
                command=set_privilege_meta.name,
                status="attempt_denied",
                details={
                    "reason": "insufficient_privilege_level",
                    "required_level": 10,
                    "actual_level": requester_level,
                    "args": {
                        "member_id": member.id,
                        "member_name": member.name,
                        "privilege_level": privilege_level,
                    },
                },
            )
            await interaction.response.send_message(
                "You do not have permission to run this command.",
                ephemeral=True,
            )
            return

        if privilege_level < 0 or privilege_level > 10:
            log_command_usage(
                actor_id=interaction.user.id,
                actor_name=interaction.user.name,
                command=set_privilege_meta.name,
                status="attempt_invalid",
                details={
                    "reason": "privilege_out_of_range",
                    "min_allowed": 0,
                    "max_allowed": 10,
                    "args": {
                        "member_id": member.id,
                        "member_name": member.name,
                        "privilege_level": privilege_level,
                    },
                },
            )
            await interaction.response.send_message(
                "Privilege level must be between 0 and 10.",
                ephemeral=True,
            )
            return

        upsert_user_privilege_level(
            user_id=member.id,
            username=member.name,
            privilege_level=privilege_level,
            actor_id=interaction.user.id,
            actor_name=interaction.user.name,
            command_name=set_privilege_meta.name,
        )
        log_command_usage(
            actor_id=interaction.user.id,
            actor_name=interaction.user.name,
            command=set_privilege_meta.name,
            status="success",
            details={
                "args": {
                    "member_id": member.id,
                    "member_name": member.name,
                    "privilege_level": privilege_level,
                }
            },
        )
        await interaction.response.send_message(
            f"Updated privilege_level for {member.mention} to {privilege_level}.",
            ephemeral=True,
        )

    @app_commands.describe(member="User to view balance for (requires privilege level 5)")
    async def show_balance(
        interaction: discord.Interaction, member: discord.Member | None = None
    ):
        target_member = member or interaction.user
        requester_level = get_user_privilege_level(interaction.user.id)

        if member is not None and member.id != interaction.user.id and requester_level < 5:
            log_command_usage(
                actor_id=interaction.user.id,
                actor_name=interaction.user.name,
                command=show_balance_meta.name,
                status="attempt_denied",
                details={
                    "reason": "insufficient_privilege_level",
                    "required_level": 5,
                    "actual_level": requester_level,
                    "args": {
                        "member_id": member.id,
                        "member_name": member.name,
                    },
                },
            )
            await interaction.response.send_message(
                "You need privilege level 5 or higher to view other users' balances.",
                ephemeral=True,
            )
            return

        coins = get_user_coins(target_member.id)
        coin_emoji = "<:coin:1494440196752539818>"
        balance_embed = discord.Embed(
            title=f"{target_member.display_name}'s Balance",
            description=f"{coin_emoji} **{coins:,}** coins",
            color=discord.Color.gold(),
            timestamp=interaction.created_at,
        )
        balance_embed.set_thumbnail(url=target_member.display_avatar.url)
        balance_embed.set_footer(text=f"Requested by {interaction.user.display_name}")

        log_command_usage(
            actor_id=interaction.user.id,
            actor_name=interaction.user.name,
            command=show_balance_meta.name,
            status="success",
            details={
                "args": {
                    "member_id": target_member.id,
                    "member_name": target_member.name,
                },
                "result": {
                    "coins": coins,
                },
            },
        )
        await interaction.response.send_message(embed=balance_embed)

    if release_config.is_global(
        set_privilege_meta.name, default_global=set_privilege_meta.default_global
    ):
        bot.tree.command(
            name=set_privilege_meta.name,
            description=set_privilege_meta.description,
        )(set_privilege)
    else:
        test_guilds = [discord.Object(id=guild_id) for guild_id in release_config.test_guild_ids]
        bot.tree.command(
            name=set_privilege_meta.name,
            description=set_privilege_meta.description,
            guilds=test_guilds,
        )(set_privilege)

    if release_config.is_global(
        show_balance_meta.name, default_global=show_balance_meta.default_global
    ):
        bot.tree.command(
            name=show_balance_meta.name,
            description=show_balance_meta.description,
        )(show_balance)
    else:
        test_guilds = [discord.Object(id=guild_id) for guild_id in release_config.test_guild_ids]
        bot.tree.command(
            name=show_balance_meta.name,
            description=show_balance_meta.description,
            guilds=test_guilds,
        )(show_balance)
