"""Discord UI for choosing a personal IANA timezone."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import discord
from museum.interaction_ui import AstrixView, AstrixLayoutView, AstrixModal

from museum.community_timezone import validate_timezone
from museum.i18n import normalize_language, ui_text, localize_view, localize_modal
from museum.ui_policy import disable_view, single_flight_view_callback


# 24 commonly used IANA zones across the world's major regions.
TIMEZONE_CHOICES = (
    "UTC",
    "Pacific/Auckland",
    "Australia/Sydney",
    "Pacific/Honolulu",
    "America/Los_Angeles",
    "America/New_York",
    "America/Toronto",
    "America/Sao_Paulo",
    "Atlantic/Azores",
    "Europe/London",
    "Europe/Paris",
    "Europe/Helsinki",
    "Europe/Moscow",
    "Africa/Cairo",
    "Africa/Johannesburg",
    "Africa/Nairobi",
    "Asia/Dubai",
    "Asia/Karachi",
    "Asia/Kolkata",
    "Asia/Dhaka",
    "Asia/Bangkok",
    "Asia/Singapore",
    "Asia/Ho_Chi_Minh",
    "Asia/Tokyo",
)


def _offset_label(zone_name: str) -> str:
    offset = datetime.now(ZoneInfo(zone_name)).strftime("%z")
    if len(offset) == 5:
        offset = f"{offset[:3]}:{offset[3:]}"
    return f"UTC{offset}"


class TimezoneSelectView(AstrixView):
    """Owner-only timezone picker; changes are persisted only after Save."""

    def __init__(self, user_id: int, current_timezone: str,
                 on_save, language: str = "en"):
        super().__init__(timeout=180)
        self.language = normalize_language(language)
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
            placeholder=ui_text(self.language, "Choose a common timezone or search any IANA region"),
            min_values=1,
            max_values=1,
            options=options,
            row=0,
        )
        self.timezone_select.callback = self._select_timezone
        self.save_button = discord.ui.Button(
            label=ui_text(self.language, "Save timezone"), emoji="💾",
            style=discord.ButtonStyle.primary, row=1, disabled=True,
        )
        self.clear_button = discord.ui.Button(
            label=ui_text(self.language, "Use server default"), emoji="↩️",
            style=discord.ButtonStyle.secondary, row=1,
        )
        self.save_button.callback = self._save
        self.clear_button.callback = self._clear
        self.add_item(self.timezone_select)
        self.add_item(self.save_button)
        self.add_item(self.clear_button)
        self.search_button = discord.ui.Button(
            label=ui_text(self.language, "Search any IANA timezone"),
            emoji="🔎",
            style=discord.ButtonStyle.secondary,
            row=2,
        )
        self.search_button.callback = self._open_search
        self.add_item(self.search_button)
        localize_view(self, self.language)

    def build_embed(self):
        zone = ZoneInfo(self.current_timezone)
        now_local = datetime.now(zone).strftime("%Y-%m-%d · %H:%M %Z")
        selected = self.selected_timezone or self.current_timezone
        description = (
            f"**{ui_text(self.language, 'Current:')}** `{self.current_timezone}`\n"
            f"**{ui_text(self.language, 'Local time:')}** {now_local}\n\n"
            f"{ui_text(self.language, 'Choose a timezone from the dropdown. The list contains 24 common locations across the Americas, Europe, Africa, Asia and Oceania; daylight-saving offsets are calculated automatically. Use Search for any IANA timezone.')}\n"
            f"**{ui_text(self.language, 'Selected:')}** `{selected}`"
        )
        return discord.Embed(
            title=ui_text(self.language, "🕒 ASTRIX · TIMEZONE SETTINGS"),
            description=description,
            color=discord.Color.from_rgb(85, 200, 232),
        )

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message(
                ui_text(self.language, "Only the player who opened this timezone menu can use it."),
                ephemeral=True,
            )
            return False
        return True

    @single_flight_view_callback
    async def _select_timezone(self, interaction: discord.Interaction):
        self.selected_timezone = self.timezone_select.values[0]
        self.save_button.disabled = False
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @single_flight_view_callback
    async def _save(self, interaction: discord.Interaction):
        if not self.selected_timezone:
            return await interaction.response.send_message(
                ui_text(self.language, "Choose a timezone first."), ephemeral=True
            )
        await self.on_save(interaction, self.selected_timezone)

    @single_flight_view_callback
    async def _clear(self, interaction: discord.Interaction):
        await self.on_save(interaction, None)

    @single_flight_view_callback
    async def _open_search(self, interaction: discord.Interaction):
        await interaction.response.send_modal(
            TimezoneSearchModal(self.user_id, self.on_save, self.language)
        )

    async def on_timeout(self):
        disable_view(self)
        if self.message:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass

class TimezoneSearchModal(AstrixModal, title="Find a timezone"):
    """Allow any valid IANA timezone, beyond the 24 quick picks."""

    timezone_name = discord.ui.Label(
        text="IANA timezone",
        component=discord.ui.TextInput(
            placeholder="e.g. Asia/Ho_Chi_Minh or America/New_York",
            min_length=3,
            max_length=80,
            required=True,
        ),
    )

    def __init__(self, user_id: int, on_save, language: str = "en"):
        super().__init__(timeout=180)
        self.language = normalize_language(language)
        self.user_id = str(user_id)
        self.on_save = on_save
        localize_modal(self, self.language)

    @single_flight_view_callback
    async def on_submit(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.user_id:
            return await interaction.response.send_message(
                ui_text(self.language, "Only the player who opened this timezone menu can use it."),
                ephemeral=True,
            )
        try:
            zone_name = validate_timezone(str(self.timezone_name.component.value))
        except ValueError as exc:
            return await interaction.response.send_message(ui_text(self.language, str(exc)), ephemeral=True)
        await self.on_save(interaction, zone_name)
