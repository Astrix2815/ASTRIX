"""Accessible, text-first Discord views for ASTRIX.

Important information is rendered as native Discord text, not embedded in
raster artwork. Every status is written explicitly so color and emoji are
never the only way to understand an entry.
"""
from __future__ import annotations

import discord


class AccessibleTextPager(discord.ui.View):
    """A screen-reader-friendly text list with clearly labelled page buttons."""

    def __init__(
        self,
        *,
        requester_id: int,
        title: str,
        description: str,
        entries: list[str],
        per_page: int = 8,
        empty_message: str = "No entries found.",
    ):
        super().__init__(timeout=1800)
        self.requester_id = str(requester_id)
        self.title_text = title
        self.description_text = str(description or "")[:900]
        self.entries = [str(item) for item in entries]
        self.per_page = max(1, min(12, int(per_page)))
        self.empty_message = empty_message
        self.page = 0
        self.show_details = True
        self._sync_buttons()

    @property
    def total_pages(self) -> int:
        return max(1, (len(self.entries) + self.per_page - 1) // self.per_page)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.requester_id:
            await interaction.response.send_message(
                "These accessible pages belong to another curator. Run the command yourself to open your own view.",
                ephemeral=True,
            )
            return False
        return True

    def _sync_buttons(self) -> None:
        self.previous_page.disabled = self.page <= 0
        self.next_page.disabled = self.page >= self.total_pages - 1
        self.toggle_details.label = "Compact view" if self.show_details else "Show details"

    def build_embed(self) -> discord.Embed:
        start = self.page * self.per_page
        chunk = self.entries[start:start + self.per_page]
        embed = discord.Embed(
            title=self.title_text,
            description=(self.description_text if self.show_details else self.description_text[:220].rstrip() + ("..." if len(self.description_text) > 220 else "")),
            color=discord.Color.from_rgb(85, 200, 232),
        )

        if not chunk:
            embed.add_field(name="Results", value=self.empty_message, inline=False)
        else:
            # Discord fields are limited to 1024 characters. Split by complete
            # entries so assistive readers never receive truncated list items.
            groups: list[list[str]] = []
            current: list[str] = []
            current_len = 0
            for raw_line in chunk:
                if not self.show_details:
                raw_line = raw_line.split(" — ", 1)[0]
            line = raw_line if len(raw_line) <= 600 else raw_line[:597] + "..."
                extra = len(line) + (1 if current else 0)
                if current and current_len + extra > 900:
                    groups.append(current)
                    current = []
                    current_len = 0
                current.append(line)
                current_len += len(line) + (1 if len(current) > 1 else 0)
            if current:
                groups.append(current)
            for index, group in enumerate(groups, 1):
                label = "Entries" if len(groups) == 1 else f"Entries (part {index})"
                embed.add_field(name=label, value="\n".join(group), inline=False)

        shown_start = start + 1 if self.entries else 0
        shown_end = min(start + len(chunk), len(self.entries))
        embed.set_footer(
            text=(
                f"Page {self.page + 1} of {self.total_pages} • "
                f"Showing {shown_start}-{shown_end} of {len(self.entries)} entries • "
                "Use Previous/Next page and Compact/Show details buttons."
            )
        )
        return embed

    @discord.ui.button(
        label="Previous page",
        style=discord.ButtonStyle.secondary,
        custom_id="astrix_accessible_previous",
        row=0,
    )
    async def previous_page(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.page = max(0, self.page - 1)
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(
        label="Next page",
        style=discord.ButtonStyle.secondary,
        custom_id="astrix_accessible_next",
        row=0,
    )
    async def next_page(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.page = min(self.total_pages - 1, self.page + 1)
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


    @discord.ui.button(
        label="Compact view",
        style=discord.ButtonStyle.primary,
        custom_id="astrix_accessible_toggle_details",
        row=1,
    )
    async def toggle_details(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.show_details = not self.show_details
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


def build_accessible_overview_embed(
    *,
    display_name: str,
    player: dict,
    total_entries: int,
    shard_key: str = "astral_shards",
    shard_name: str = "Astral Shards",
    daily_quests: list[dict] | None = None,
    compact: bool = False,
) -> discord.Embed:
    completed = player.get("completed") if isinstance(player.get("completed"), list) else []
    fragments = player.get("fragments") if isinstance(player.get("fragments"), dict) else {}
    team = player.get("team") if isinstance(player.get("team"), list) else []
    stones = player.get("stones") if isinstance(player.get("stones"), dict) else {}
    quest_state = player.get("daily_quests") if isinstance(player.get("daily_quests"), dict) else {}
    progress = quest_state.get("progress") if isinstance(quest_state.get("progress"), dict) else {}
    claimed = set(quest_state.get("claimed") if isinstance(quest_state.get("claimed"), list) else [])

    embed = discord.Embed(
        title="ASTRIX — Accessible Overview",
        description=(
            f"Text-first view for {display_name}. Important information is written "
            "as text; rarity and completion are not communicated by color alone."
        ),
        color=discord.Color.from_rgb(85, 200, 232),
    )
    embed.add_field(
        name="Resources",
        value=(
            f"Coins: {int(player.get('coins', 0) or 0):,}\n"
            f"{shard_name}: {int(player.get(shard_key, 0) or 0):,}\n"
            f"Rough Geode Stones: {int(stones.get('rough', 0) or 0)}\n"
            f"Astral Geode Stones: {int(stones.get('astral', 0) or 0)}\n"
            f"Primordial Relic Cores: {int(stones.get('primordial', 0) or 0)}"
        ),
        inline=False,
    )
    pct = (len(completed) / max(1, int(total_entries))) * 100
    embed.add_field(
        name="Collection Progress",
        value=(
            f"Restored entries: {len(completed)} of {max(0, int(total_entries))} "
            f"({pct:.1f}%)\n"
            f"Entries with partial fragments: {len(fragments)}"
        ),
        inline=False,
    )
    team_lines = [f"Slot {i}: {name}" for i, name in enumerate(team[:4], 1) if name]
    if not compact:
        embed.add_field(
            name="Active Team",
            value="\n".join(team_lines) if team_lines else "No characters assigned.",
            inline=False,
        )
        embed.add_field(
            name="Progression",
            value=(
                f"Museum Level: {int(player.get('museum_lv', 1) or 1)}\n"
                f"Excavation Level: {int(player.get('dig_lv', 1) or 1)}\n"
                f"Daily Streak: {int(player.get('streak', player.get('daily_streak', 0)) or 0)} days\n"
                f"Equipped Title: {player.get('equipped_title') or 'None'}"
            ),
            inline=False,
        )
    
        if daily_quests and not compact:
        quest_lines = []
        for quest in daily_quests:
            qid = str(quest.get("id", ""))
            target = max(1, int(quest.get("target", 1)))
            current = min(target, max(0, int(progress.get(qid, 0) or 0)))
            status = "Claimed" if qid in claimed else (
                "Ready to claim" if current >= target else "In progress"
            )
            quest_lines.append(
                f"{quest.get('name', qid)}: {current}/{target} — {status}"
            )
        embed.add_field(
            name="Daily Quests",
            value="\n".join(quest_lines) if quest_lines else "No daily quests configured.",
            inline=False,
        )
    embed.set_footer(
        text="Text-first view • Commands: a profile, a index, a unlock, a inv, a quest • Use a accessibility off for visual hub."
    )
    return embed
