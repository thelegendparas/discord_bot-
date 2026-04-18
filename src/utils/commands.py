import discord
from discord.ext import commands
from discord import app_commands
from dataclasses import dataclass

from src.config.command_release import CommandReleaseConfig
from src.services.user_service import (
    get_guild_leaderboard,
    get_user_coins,
    get_user_guild_rank,
    get_user_privilege_level,
    upsert_user_privilege_level,
)
from src.utils.command_logger import log_command_usage

COIN_EMOJI = "<:coin:1494440196752539818>"
LEADERBOARD_PAGE_SIZE = 10


@dataclass
class SlashCommandMeta:
    name: str
    description: str
    default_global: bool


class LeaderboardView(discord.ui.View):
    def __init__(
        self,
        invoker_id: int,
        guild: discord.Guild,
        entries: list[tuple[int, int]],
        page_size: int = LEADERBOARD_PAGE_SIZE,
        timeout: float = 120.0,
    ):
        super().__init__(timeout=timeout)
        self.invoker_id = invoker_id
        self.guild = guild
        self.entries = entries
        self.page_size = page_size
        self.page = 0
        self.max_page = max(0, (len(entries) - 1) // page_size)
        self.message: discord.Message | None = None
        self._sync_buttons()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.invoker_id:
            await interaction.response.send_message(
                "Only the command invoker can navigate this leaderboard.",
                ephemeral=True,
            )
            return False
        return True

    def _sync_buttons(self) -> None:
        self.prev_button.disabled = self.page <= 0
        self.next_button.disabled = self.page >= self.max_page

    def build_embed(self) -> discord.Embed:
        start = self.page * self.page_size
        end = start + self.page_size
        page_entries = self.entries[start:end]

        lines = []
        for offset, (uid, coins) in enumerate(page_entries, start=start + 1):
            lines.append(f"`#{offset}` <@{uid}> — {COIN_EMOJI} **{coins:,}**")

        embed = discord.Embed(
            title=f"{self.guild.name} Leaderboard",
            description="\n".join(lines) if lines else "No entries.",
            color=discord.Color.gold(),
        )
        if self.guild.icon is not None:
            embed.set_thumbnail(url=self.guild.icon.url)
        embed.set_footer(
            text=(
                f"Page {self.page + 1}/{self.max_page + 1} · "
                f"{len(self.entries)} ranked members"
            )
        )
        return embed

    async def on_timeout(self) -> None:
        for child in self.children:
            if isinstance(child, discord.ui.Button):
                child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="Previous", style=discord.ButtonStyle.secondary)
    async def prev_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        if self.page > 0:
            self.page -= 1
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.secondary)
    async def next_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        if self.page < self.max_page:
            self.page += 1
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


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
    leaderboard_meta = SlashCommandMeta(
        name="leaderboard",
        description="Show the coin leaderboard for this guild.",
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
        balance_embed = discord.Embed(
            title=f"{target_member.display_name}'s Balance",
            description=f"{COIN_EMOJI} **{coins:,}** coins",
            color=discord.Color.gold(),
            timestamp=interaction.created_at,
        )
        balance_embed.set_thumbnail(url=target_member.display_avatar.url)
        balance_embed.set_footer(text=f"Requested by {interaction.user.display_name}")

        rank: int | None = None
        total_ranked = 0
        if interaction.guild is not None:
            guild_member_ids = [
                m.id for m in interaction.guild.members if not m.bot
            ]
            rank, total_ranked, _ = get_user_guild_rank(
                target_member.id, guild_member_ids
            )
            if rank is not None:
                rank_value = f"#{rank} of {total_ranked} in {interaction.guild.name}"
            else:
                rank_value = f"Unranked ({total_ranked} ranked members)"
            balance_embed.add_field(name="Rank", value=rank_value, inline=False)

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
                    "rank": rank,
                    "total_ranked": total_ranked,
                },
            },
        )
        await interaction.response.send_message(embed=balance_embed)

    async def leaderboard(interaction: discord.Interaction):
        if interaction.guild is None:
            log_command_usage(
                actor_id=interaction.user.id,
                actor_name=interaction.user.name,
                command=leaderboard_meta.name,
                status="attempt_invalid",
                details={"reason": "not_in_guild"},
            )
            await interaction.response.send_message(
                "The leaderboard is only available inside a guild.",
                ephemeral=True,
            )
            return

        guild = interaction.guild
        guild_member_ids = [m.id for m in guild.members if not m.bot]
        entries = get_guild_leaderboard(guild_member_ids)

        if not entries:
            empty_embed = discord.Embed(
                title=f"{guild.name} Leaderboard",
                description="No ranked members yet.",
                color=discord.Color.gold(),
            )
            if guild.icon is not None:
                empty_embed.set_thumbnail(url=guild.icon.url)

            log_command_usage(
                actor_id=interaction.user.id,
                actor_name=interaction.user.name,
                command=leaderboard_meta.name,
                status="success",
                details={
                    "result": {
                        "total_ranked": 0,
                        "top3": [],
                    }
                },
            )
            await interaction.response.send_message(embed=empty_embed)
            return

        view = LeaderboardView(
            invoker_id=interaction.user.id,
            guild=guild,
            entries=entries,
        )

        log_command_usage(
            actor_id=interaction.user.id,
            actor_name=interaction.user.name,
            command=leaderboard_meta.name,
            status="success",
            details={
                "result": {
                    "total_ranked": len(entries),
                    "top3": [
                        {"user_id": uid, "coins": coins}
                        for uid, coins in entries[:3]
                    ],
                }
            },
        )

        await interaction.response.send_message(embed=view.build_embed(), view=view)
        view.message = await interaction.original_response()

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

    if release_config.is_global(
        leaderboard_meta.name, default_global=leaderboard_meta.default_global
    ):
        bot.tree.command(
            name=leaderboard_meta.name,
            description=leaderboard_meta.description,
        )(leaderboard)
    else:
        test_guilds = [discord.Object(id=guild_id) for guild_id in release_config.test_guild_ids]
        bot.tree.command(
            name=leaderboard_meta.name,
            description=leaderboard_meta.description,
            guilds=test_guilds,
        )(leaderboard)
