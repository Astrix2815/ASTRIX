"""Discord UI for choosing a personal IANA timezone."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import discord


# 24 commonly used IANA zones across the world's major regions.
TIMEZONE_CHOICES = (
    "UTC",
    "Pacific/Honolulu",
    "America/Anchorage",
    "America/Los_Angeles",
    "America/Denver",
    "America/Chicago",
    "America/New_York",
    "America/Halifax",
    "America/Sao_Paulo",
    "Atlantic/Azores",
    "Europe/London",
    "Europe/Paris",
    "Europe/Athens",
    "Europe/Moscow",
    "Africa/Cairo",
    "Africa/Johannesburg",
    "Asia/Dubai",
    "Asia/Karachi",
    "Asia/Kolkata",
    "Asia/Dhaka",
    "Asia/Bangkok",
    "Asia/Ho_Chi_Minh",
    "Asia/Shanghai",
    "Asia/Tokyo",
)


def _offset_label(zone_name: str) -> str:
    offset = datetime.now(ZoneInfo(zone_name)).strftime("%z")
    if len(offset) == 5:
        offset = f"{offset[:3]}:{offset[3:]}"
    return f"UTC{offset}"


class TimezoneSelectView(discord.ui.View):
    """Owner-only timezone picker; changes are persisted only after Save."""

    def __init__(self, user_id: int, current_timezone: str,
                 on_save):
        super().__init__(timeout=180)
        self.user_id = str(user_id)
        self.current_timezone = current_timezone
        self.selected_timezone = None
        self.on_save = on_save
        self.message = None

        choices = list(TIMEZONE_CHOICES)
        if current_timezone not in choices:
            choices.append(current_timezone)  # Discord allows at most 25 options.
        options = [
            discord.SelectOption(
                label=f"{_offset_label(name)} · {name.replace('_', ' ')}",
                value=name,
                default=(name == current_timezone),
            )
            for name in choices
        ]
        self.timezone_select = discord.ui.Select(
            placeholder="Choose one of 24 common time zones",
            min_values=1,
            max_values=1,
            options=options,
            row=0,
        )
        self.timezone_select.callback = self._select_timezone
        self.save_button = discord.ui.Button(
            label="Save timezone", emoji="💾",
            style=discord.ButtonStyle.primary, row=1, disabled=True,
        )
        self.clear_button = discord.ui.Button(
            label="Use server default", emoji="↩️",
            style=discord.ButtonStyle.secondary, row=1,
        )
        self.save_button.callback = self._save
        self.clear_button.callback = self._clear
        self.add_item(self.timezone_select)
        self.add_item(self.save_button)
        self.add_item(self.clear_button)

    def build_embed(self):
        zone = ZoneInfo(self.current_timezone)
        now_local = datetime.now(zone).strftime("%A, %d %B %Y · %H:%M %Z")
        selected = self.selected_timezone or self.current_timezone
        description = (
            f"**Current:** `{self.current_timezone}`\n"
            f"**Local time:** {now_local}\n\n"
            "Choose a timezone from the dropdown. The list contains 24 common "
            "locations; daylight-saving offsets are calculated automatically.\n"
            f"**Selected:** `{selected}`"
        )
        return discord.Embed(
            title="🕒 ASTRIX · TIMEZONE SETTINGS",
            description=description,
            color=discord.Color.from_rgb(85, 200, 232),
        )

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message(
                "Only the player who opened this timezone menu can use it.",
                ephemeral=True,
            )
            return False
        return True

    async def _select_timezone(self, interaction: discord.Interaction):
        self.selected_timezone = self.timezone_select.values[0]
        self.save_button.disabled = False
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def _save(self, interaction: discord.Interaction):
        if not self.selected_timezone:
            return await interaction.response.send_message(
                "Choose a timezone first.", ephemeral=True
            )
        await self.on_save(interaction, self.selected_timezone)

    async def _clear(self, interaction: discord.Interaction):
        await self.on_save(interaction, None)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
