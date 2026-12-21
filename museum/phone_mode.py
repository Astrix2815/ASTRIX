"""Phone-friendly, compact Discord views for ASTRIX.

Important information is rendered as native Discord text, not embedded in
raster artwork. Every status is written explicitly so rarity and completion
are never communicated by color alone.
"""
from __future__ import annotations

import asyncio
import discord
import textwrap
from museum.i18n import normalize_language, ui_text, localize_embed, localize_view, localize_modal
from museum.config import DAILY_QUESTS, SHARD_CURRENCY
from museum.ui_policy import disable_view, defer_interaction, single_flight_view_callback


async def _disable_phone_view_on_timeout(view):
    disable_view(view)
    message = getattr(view, "message", None)
    if message is not None:
        try:
            await message.edit(view=view)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass



def _coerce_mode(value) -> bool:
    """Parse stored booleans defensively; notably, bool("false") is True."""
    if isinstance(value, str):
        return value.strip().casefold() in {"1", "true", "yes", "on", "phone"}
    return bool(value)


def is_phone_mode(player: dict | None) -> bool:
    """Return the explicit saved Phone Mode preference; never infer a device."""
    return _coerce_mode(player.get("phone_mode")) if isinstance(player, dict) else False


def set_phone_mode(player: dict, enabled: bool) -> bool:
    """Persist an explicit layout choice in the canonical player record."""
    if not isinstance(player, dict):
        raise TypeError("player must be a dictionary")
    player["phone_mode"] = _coerce_mode(enabled)
    player["phone_mode_choice_v1"] = True
    return player["phone_mode"]


def get_saved_phone_mode(cog, user_id: int | str) -> bool:
    """Read the saved preference through the lightweight player snapshot API."""
    if cog is None:
        return False
    try:
        loader = getattr(cog, "_load_player_snapshot", None)
        if callable(loader):
            player = loader(str(user_id))
        else:
            data = cog._load_saves()
            player = cog._get_player(str(user_id), data)
        return is_phone_mode(player)
    except Exception as exc:
        print(
            f"[ASTRIX UI] Saved Phone Mode lookup failed for user={user_id}: "
            f"{type(exc).__name__}: {exc}",
            flush=True,
        )
        return False


class PhonePagerSearchModal(discord.ui.Modal):
    """Small search dialog for long phone lists."""

    def __init__(self, pager: "PhoneTextPager"):
        self.pager = pager
        locale = getattr(pager, "language", "en")
        super().__init__(title=ui_text(locale, "Search"), timeout=300)
        self.query = discord.ui.TextInput(
            placeholder=ui_text(locale, "Search"),
            default=pager.search_query or None,
            required=False,
            max_length=100,
        )
        self.add_item(discord.ui.Label(
            text=ui_text(locale, "Search"), component=self.query
        ))
        localize_modal(self, locale)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        self.pager.apply_search(str(self.query.value or "").strip())
        self.pager._sync_buttons()
        await defer_interaction(interaction)
        message = getattr(self.pager, "message", None)
        if message is not None:
            await message.edit(content=None, embed=self.pager.build_embed(), view=self.pager)
        else:
            await interaction.followup.send(embed=self.pager.build_embed(), ephemeral=True)


class PhoneTextPager(discord.ui.View):
    """Paginated phone cards with native Discord controls and a compact/full-detail switch."""

    def __init__(
        self, *, requester_id: int, title: str, description: str,
        entries: list[str], per_page: int = 5,
        empty_message: str = "No entries found.",
        language: str = "en",
    ):
        super().__init__(timeout=1800)
        self.requester_id = str(requester_id)
        self.language = normalize_language(language)
        self.title_text = title
        self.description_text = str(description or "")[:900]
        self.all_entries = [str(item) for item in entries]
        self.entries = list(self.all_entries)
        self.search_query = ""
        self.per_page = max(1, min(8, int(per_page)))
        self.empty_message = empty_message
        self.page = 0
        self.show_details = False
        self._sync_buttons()

    def apply_search(self, query: str) -> None:
        """Filter the full list without losing the original entries."""
        self.search_query = str(query or "").strip()
        if self.search_query:
            needle = self.search_query.casefold()
            self.entries = [
                entry for entry in self.all_entries
                if needle in entry.casefold()
            ]
        else:
            self.entries = list(self.all_entries)
        self.page = 0

    def _display_description(self) -> str:
        description = ui_text(getattr(self, "language", "en"), self.description_text)
        if not self.show_details and len(description) > 160:
            return description[:157].rstrip() + "..."
        return description

    def _display_entry(self, raw_line: str) -> str:
        line = ui_text(getattr(self, "language", "en"), str(raw_line))
        # Translate field labels and fixed status words while leaving names,
        # game codes, counts and player-generated values untouched.
        for label in (
            "Game:", "Section:", "Rarity:", "Status:", "Fragments:",
            "Quantity:", "Details:", "Category:", "Result:", "Reward:",
            "Armament:", "Character:",
        ):
            if label in line:
                line = line.replace(label, ui_text(getattr(self, "language", "en"), label))
        for status in ("Restored", "Locked", "In progress", "Ready to claim", "Claimed", "None equipped", "Empty"):
            if status in line:
                line = line.replace(status, ui_text(getattr(self, "language", "en"), status))
        if line.startswith("Slot "):
            line = ui_text(getattr(self, "language", "en"), "Slot") + line[4:]
        if not self.show_details:
            line = line.split(" — ", 1)[0]
        return line

    def _page_chunks(self) -> list[list[str]]:
        # Measure the actual localized header instead of guessing its size.
        # Keep generous digit allowance for page/entry counters so translated
        # text and long descriptions cannot push the final message over 2,000.
        locale = getattr(self, "language", "en")
        title = ui_text(locale, self.title_text)
        description = self._display_description()
        controls = ui_text(
            locale,
            "Controls: Previous page, Next page, Search, and Compact view or Show details.",
        )
        page_status = (
            ui_text(locale, "Page 999 of 999")
            + ". "
            + ui_text(locale, "Showing 9999-9999/9999")
            + "."
        )
        search_status = (
            f"{ui_text(locale, 'Showing results for')}: {self.search_query} (9999)"
            if self.search_query else ""
        )
        header = "\n\n".join(
            part for part in (title, description, search_status, page_status, controls) if part
        )
        # Reserve room for entry labels and separators as well.
        budget = max(80, 1950 - len(header) - 40)
        line_budget = max(24, budget - 24)

        chunks: list[list[str]] = []
        current: list[str] = []
        current_size = 0
        for raw_line in self.entries:
            line = self._display_entry(raw_line)
            # Split oversized records across pages instead of silently slicing
            # them at 1,500 characters. Mark continuation pieces explicitly.
            if len(line) > line_budget:
                localized_continuation = ui_text(locale, "Continued: ")
                pieces = textwrap.wrap(
                    line,
                    width=max(1, line_budget - len(localized_continuation)),
                    break_long_words=True,
                    break_on_hyphens=False,
                    replace_whitespace=False,
                    drop_whitespace=True,
                )
                line_parts = [
                    piece if index == 0 else localized_continuation + piece
                    for index, piece in enumerate(pieces)
                ]
            else:
                line_parts = [line]

            for part in line_parts:
                # Every wrapped part, including its continuation prefix, is
                # already within the measured per-line budget.
                extra = len(part) + (1 if current else 0)
                if current and (len(current) >= self.per_page or current_size + extra > budget):
                    chunks.append(current)
                    current = []
                    current_size = 0
                    extra = len(part)
                current.append(part)
                current_size += extra
        if current:
            chunks.append(current)
        return chunks or [[]]

    @property
    def total_pages(self) -> int:
        return len(self._page_chunks())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.requester_id:
            await interaction.response.send_message(
                ui_text(getattr(self, "language", "en"), "These pages belong to another curator. Run the command yourself."),
                ephemeral=True,
            )
            return False
        return True

    def _sync_buttons(self) -> None:
        self.page = max(0, min(self.page, self.total_pages - 1))
        self.previous_page.disabled = self.page <= 0
        self.next_page.disabled = self.page >= self.total_pages - 1
        self.toggle_details.label = "Compact view" if self.show_details else "Show details"
        localize_view(self, getattr(self, "language", "en"))

    def build_embed(self) -> discord.Embed:
        chunks = self._page_chunks()
        self.page = max(0, min(self.page, len(chunks) - 1))
        chunk = chunks[self.page]
        start = sum(len(group) for group in chunks[:self.page])
        locale = getattr(self, "language", "en")
        description = self._display_description()
        embed = discord.Embed(
            title=self.title_text,
            description=description,
            color=discord.Color.from_rgb(85, 200, 232),
        )
        if not chunk:
            embed.add_field(name="Results", value=ui_text(locale, self.empty_message), inline=False)
        else:
            for index, line in enumerate(chunk):
                clean_line = str(line).strip()
                if " — " in clean_line:
                    entry_title, entry_detail = clean_line.split(" — ", 1)
                elif "\n" in clean_line:
                    entry_title, entry_detail = clean_line.split("\n", 1)
                else:
                    entry_title, entry_detail = clean_line, ""
                field_name = f"✦ {ui_text(locale, f'Entry {start + index + 1}')}".strip()[:256]
                detail_text = entry_detail.strip() or ui_text(locale, "No additional details.")
                field_value = f"**{entry_title}**\n{detail_text}"
                if len(field_value) > 1024:
                    field_value = field_value[:1021].rstrip() + "..."
                embed.add_field(name=field_name, value=field_value, inline=False)

        shown_start = start + 1 if self.entries else 0
        shown_end = min(start + len(chunk), len(self.entries))
        embed.set_footer(
            text=(
                f"{ui_text(locale, f'Page {self.page + 1} of {self.total_pages}')} • "
                f"{ui_text(locale, f'Showing {shown_start}-{shown_end}/{len(self.entries)}')} • "
                f"{ui_text(locale, 'Previous')} / {ui_text(locale, 'Next')} • "
                f"{ui_text(locale, 'Compact view')} / {ui_text(locale, 'Show details')}"
            )
        )
        return localize_embed(embed, getattr(self, "language", "en"))

    def build_content(self) -> str:
        """Return a plain-message version that renders well on a phone."""
        chunks = self._page_chunks()
        self.page = max(0, min(self.page, len(chunks) - 1))
        chunk = chunks[self.page]
        shown_start = sum(len(part) for part in chunks[:self.page]) + 1 if self.entries else 0
        shown_end = shown_start + len(chunk) - 1 if self.entries else 0
        locale = getattr(self, "language", "en")
        parts = [ui_text(locale, self.title_text)]
        description = self._display_description()
        if description:
            parts.append(description)
        if self.search_query:
            parts.append(f"{ui_text(locale, 'Showing results for')}: {self.search_query} ({len(self.entries)})")
        page_label = ui_text(locale, f"Page {self.page + 1} of {self.total_pages}")
        range_label = ui_text(locale, f"Showing {shown_start}-{shown_end}/{len(self.entries)}")
        parts.append(f"{page_label}. {range_label}.")
        if chunk:
            parts.extend(
                f"{ui_text(locale, f'Entry {shown_start + index}')}: {line}"
                for index, line in enumerate(chunk)
            )
        else:
            parts.append(ui_text(locale, self.empty_message))
        parts.append(
            ui_text(locale, "Controls: Previous page, Next page, Search, and Compact view or Show details.")
        )
        content = "\n\n".join(parts)
        return content[:1997].rstrip() + "..." if len(content) > 2000 else content

    @discord.ui.button(label="◀", style=discord.ButtonStyle.secondary, row=0)
    @single_flight_view_callback
    async def previous_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page = max(0, self.page - 1)
        self._sync_buttons()
        await defer_interaction(interaction)
        await interaction.edit_original_response(content=None, embed=self.build_embed(), view=self)

    @discord.ui.button(label="▶", style=discord.ButtonStyle.secondary, row=0)
    @single_flight_view_callback
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page = min(self.total_pages - 1, self.page + 1)
        self._sync_buttons()
        await defer_interaction(interaction)
        await interaction.edit_original_response(content=None, embed=self.build_embed(), view=self)

    @discord.ui.button(label="Search", style=discord.ButtonStyle.secondary, row=1)
    async def search_entries(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(PhonePagerSearchModal(self))

    async def on_timeout(self) -> None:
        await _disable_phone_view_on_timeout(self)

    @discord.ui.button(label="Compact view", style=discord.ButtonStyle.primary, row=1)
    @single_flight_view_callback
    async def toggle_details(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.show_details = not self.show_details
        self._sync_buttons()
        await defer_interaction(interaction)
        await interaction.edit_original_response(content=None, embed=self.build_embed(), view=self)


def build_phone_overview_embed(
    *, display_name: str, player: dict, total_entries: int,
    shard_key: str = "astral_shards", shard_name: str = "Astral Shards",
    daily_quests: list[dict] | None = None, compact: bool = False,
) -> discord.Embed:
    completed = player.get("completed") if isinstance(player.get("completed"), list) else []
    fragments = player.get("fragments") if isinstance(player.get("fragments"), dict) else {}
    team = player.get("team") if isinstance(player.get("team"), list) else []
    stones = player.get("stones") if isinstance(player.get("stones"), dict) else {}
    quest_state = player.get("daily_quests") if isinstance(player.get("daily_quests"), dict) else {}
    progress = quest_state.get("progress") if isinstance(quest_state.get("progress"), dict) else {}
    claimed = set(quest_state.get("claimed") if isinstance(quest_state.get("claimed"), list) else [])

    locale = normalize_language(player.get("language", "en"))
    mode_label = ui_text(locale, "Enabled" if is_phone_mode(player) else "Disabled")
    phone_enabled = is_phone_mode(player)
    embed = discord.Embed(
        title=ui_text(locale, "ASTRIX — Phone Overview"),
        description=ui_text(
            locale,
            "Compact phone view for {display_name}. Phone Mode: {mode_label}. Rarity and completion are stated in text, not by color alone."
        ).format(display_name=display_name, mode_label=mode_label),
        color=discord.Color.from_rgb(85, 200, 232) if phone_enabled else discord.Color.from_rgb(155, 123, 255),
    )
    embed.add_field(
        name=ui_text(locale, "Display Profile"),
        value=(
            f"**{mode_label.upper()}**  ·  `a phone {'off' if phone_enabled else 'on'}`"
        ),
        inline=False,
    )
    embed.add_field(
        name=ui_text(locale, "Resources"),
        value=ui_text(
            locale,
            "Coins: {coins}\n{shard_name}: {shards}\nRough Geode Stones: {rough}\nAstral Geode Stones: {astral}\nPrimordial Relic Cores: {primordial}"
        ).format(
            coins=f"{int(player.get('coins', 0) or 0):,}",
            shard_name=ui_text(locale, shard_name),
            shards=f"{int(player.get(shard_key, 0) or 0):,}",
            rough=int(stones.get("rough", 0) or 0),
            astral=int(stones.get("astral", 0) or 0),
            primordial=int(stones.get("primordial", 0) or 0),
        ), inline=False,
    )
    pct = len(completed) / max(1, int(total_entries)) * 100
    embed.add_field(
        name=ui_text(locale, "Collection"),
        value=ui_text(
            locale,
            "Restored: {restored}/{total} ({percent}%)\nPartial fragment entries: {fragments}"
        ).format(
            restored=len(completed),
            total=max(0, int(total_entries)),
            percent=f"{pct:.1f}",
            fragments=len(fragments),
        ),
        inline=False,
    )
    if not compact:
        team_lines = [
            ui_text(locale, "Slot {slot}: {name}").format(slot=i, name=name)
            for i, name in enumerate(team[:4], 1) if name
        ]
        embed.add_field(
            name=ui_text(locale, "Active Team"),
            value="\n".join(team_lines) if team_lines else ui_text(locale, "No characters assigned."),
            inline=False,
        )
        embed.add_field(
            name=ui_text(locale, "Progression"),
            value=ui_text(
                locale,
                "Museum Level: {museum_level}\nExcavation Level: {excavation_level}\nDaily Streak: {streak} days\nEquipped Title: {title}"
            ).format(
                museum_level=int(player.get("museum_lv", 1) or 1),
                excavation_level=int(player.get("dig_lv", 1) or 1),
                streak=int(player.get("streak", player.get("daily_streak", 0)) or 0),
                title=ui_text(locale, str(player.get("equipped_title") or "None")),
            ), inline=False,
        )
        if daily_quests:
            quest_lines = []
            for quest in daily_quests:
                qid = str(quest.get("id", ""))
                target = max(1, int(quest.get("target", 1)))
                current = min(target, max(0, int(progress.get(qid, 0) or 0)))
                status = "Claimed" if qid in claimed else (
                    "Ready to claim" if current >= target else "In progress"
                )
                quest_lines.append(ui_text(
                    locale, "{name}: {current}/{target} — {status}"
                ).format(
                    name=ui_text(locale, str(quest.get("name", qid))),
                    current=current,
                    target=target,
                    status=ui_text(locale, status),
                ))
            embed.add_field(
                name=ui_text(locale, "Daily Quests"),
                value="\n".join(quest_lines) if quest_lines else ui_text(locale, "No daily quests configured."),
                inline=False,
            )
    embed.set_footer(text=ui_text(locale, "Use the controls below to switch layout or expand details.") + "  ·  a profile  ·  a index  ·  a unlock  ·  a inv")
    return embed


def build_phone_overview_content(
    *, display_name: str, player: dict, total_entries: int,
    shard_key: str = "astral_shards", shard_name: str = "Astral Shards",
    daily_quests: list[dict] | None = None, compact: bool = False,
    language: str | None = None,
) -> str:
    """Build a compact linear overview for narrow Discord screens."""
    locale = normalize_language(language or player.get("language", "en"))
    embed = build_phone_overview_embed(
        display_name=display_name, player=player, total_entries=total_entries,
        shard_key=shard_key, shard_name=shard_name,
        daily_quests=daily_quests, compact=compact,
    )
    embed = localize_embed(embed, locale)
    parts = [embed.title or "", embed.description or ""]
    for field in embed.fields:
        parts.append(f"{field.name}.\n{field.value}")
    if embed.footer and embed.footer.text:
        parts.append(embed.footer.text)
    content = "\n\n".join(part for part in parts if part)
    return content[:1997].rstrip() + "..." if len(content) > 2000 else content


class PhoneOverviewView(discord.ui.View):
    """Overview with in-place compact/detail and phone-friendly controls."""

    def __init__(self, cog, requester_id: int, display_name: str, player: dict, total_entries: int):
        super().__init__(timeout=1800)
        self.cog = cog
        self.requester_id = str(requester_id)
        self.display_name = display_name
        self.player = player
        self.total_entries = total_entries
        self.language = normalize_language(player.get("language", "en"))
        self.compact = True
        self._sync_buttons()

    def _sync_buttons(self):
        self.toggle_details.label = "Show details" if self.compact else "Hide details"
        self.toggle_mode.label = "Turn Phone Mode OFF" if is_phone_mode(self.player) else "Turn Phone Mode ON"
        self.open_visual_hub.disabled = False
        localize_view(self, self.language)

    def build_content(self):
        return build_phone_overview_content(
            display_name=self.display_name, player=self.player,
            total_entries=self.total_entries,
            shard_key=self.cog._shard_key(),
            shard_name=SHARD_CURRENCY.get("name", "Astral Shards"),
            daily_quests=DAILY_QUESTS, compact=self.compact,
            language=self.language,
        )

    def build_embed(self):
        embed = build_phone_overview_embed(
            display_name=self.display_name, player=self.player,
            total_entries=self.total_entries,
            shard_key=self.cog._shard_key(),
            shard_name=SHARD_CURRENCY.get("name", "Astral Shards"),
            daily_quests=DAILY_QUESTS, compact=self.compact,
        )
        return localize_embed(embed, self.language)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.requester_id:
            await interaction.response.send_message(ui_text(self.language, "Run the command yourself to control your Phone Mode."), ephemeral=True)
            return False
        return True

    async def on_timeout(self) -> None:
        await _disable_phone_view_on_timeout(self)

    @discord.ui.button(label="Show details", style=discord.ButtonStyle.secondary, row=0)
    async def toggle_details(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.compact = not self.compact
        self._sync_buttons()
        await defer_interaction(interaction)
        await interaction.edit_original_response(content=None, embed=self.build_embed(), view=self)

    @discord.ui.button(label="Open Visual Hub", style=discord.ButtonStyle.success, row=1)
    async def open_visual_hub(self, interaction: discord.Interaction, button: discord.ui.Button):
        await defer_interaction(interaction)
        from museum.views import MuseumHubView
        player = await asyncio.to_thread(
            self.cog._load_player_snapshot, self.requester_id
        )
        locale = normalize_language(player.get("language", "en"))
        hub = MuseumHubView(
            self.cog, self.requester_id, self.display_name, language=locale
        )
        localize_view(hub, locale)
        await interaction.edit_original_response(
            content=None,
            embed=localize_embed(hub.build_home_embed(player), locale),
            view=hub,
        )
        hub.message = interaction.message

    @discord.ui.button(label="Turn Phone Mode ON", style=discord.ButtonStyle.primary, row=0)
    async def toggle_mode(self, interaction: discord.Interaction, button: discord.ui.Button):
        await defer_interaction(interaction)
        async with self.cog._user_lock(int(self.requester_id)):
            data = await asyncio.to_thread(self.cog._load_saves)
            player = self.cog._get_player(self.requester_id, data)
            set_phone_mode(player, not is_phone_mode(player))
            await self.cog._save_data(data)
            self.player = player
            self.language = normalize_language(player.get("language", self.language))
        self._sync_buttons()
        if not is_phone_mode(self.player):
            # Turning Phone Mode off should immediately return the curator to
            # the full visual hub; do not leave the compact overview on screen.
            from museum.views import MuseumHubView
            hub = MuseumHubView(
                self.cog, int(self.requester_id), self.display_name,
                language=self.language,
            )
            localize_view(hub, self.language)
            await interaction.edit_original_response(
                content=None,
                embed=localize_embed(hub.build_home_embed(self.player), self.language),
                view=hub,
            )
            hub.message = getattr(interaction, "message", None)
            return
        await interaction.edit_original_response(content=None, embed=self.build_embed(), view=self)
