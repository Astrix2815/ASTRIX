"""ASTRIX Stitch Build Guide, rendered with Discord Components V2."""
from __future__ import annotations

import asyncio
import discord
from museum.interaction_ui import AstrixView, AstrixLayoutView, AstrixModal
import io
import os
import re
from PIL import Image

from museum.astral_resonance import CHARACTER_DIRECTORY
from museum.resonance import get_recommendations
from museum.i18n import normalize_language, ui_text, localize_modal, localize_view
from museum.build_i18n import build_text
from museum.phone_mode import is_phone_mode
from museum.ui_policy import disable_view, defer_interaction, single_flight_callback


async def _disable_build_view_on_timeout(view):
    disable_view(view)
    message = getattr(view, "message", None)
    if message is not None:
        try:
            await message.edit(view=view)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException, AttributeError):
            pass



def _norm_asset_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())


def _find_uploaded_build_art(profile: dict) -> str | None:
    """Find a dedicated per-character build image without reusing character art.

    Legacy game folders (for example ./zzz) may contain uploaded build cards.
    Only inspect files at that folder's root or in explicit build/guide folders;
    never select images from character-art directories.
    """
    game = str((profile or {}).get("game") or "").strip().lower()
    name = str((profile or {}).get("name") or "").strip()
    if not game or not name:
        return None
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    game_root = os.path.join(project_root, game)
    if not os.path.isdir(game_root):
        return None

    target_names = {_norm_asset_name(name)}
    # Build-card filenames often use the compact artwork slug (e.g.
    # robinsummer_build.png) while the canonical roster label is Robin
    # Summeretto. Reuse the catalog's explicit artwork aliases, never fuzzy
    # matching, so a variant cannot borrow another character's build card.
    try:
        from museum.catalog import _character_art_slug_candidates
        target_names.update(
            _norm_asset_name(candidate)
            for candidate in _character_art_slug_candidates(name)
            if candidate
        )
    except Exception:
        pass
    extensions = {".png", ".jpg", ".jpeg", ".webp"}
    matches = []
    for current, dirs, files in os.walk(game_root):
        rel_parts = os.path.relpath(current, game_root).replace(os.sep, "/").lower().split("/")
        rel_parts = [] if rel_parts == ["."] else rel_parts
        # Character artwork and Build artwork are separate asset classes.
        # Nested files must live in an explicit build/guide folder. At the game
        # root, accept only files explicitly suffixed with _build or _guide.
        explicit_build_folder = any(
            part in {"build", "builds", "guide", "guides"} for part in rel_parts
        )
        if rel_parts and not explicit_build_folder:
            dirs[:] = []
            continue
        dirs.sort(key=str.casefold)
        for filename in files:
            stem, ext = os.path.splitext(filename)
            if ext.lower() not in extensions or filename.startswith("."):
                continue
            normalized = _norm_asset_name(stem)
            has_build_suffix = normalized.endswith(("build", "guide"))
            if not rel_parts and not has_build_suffix:
                continue
            if not rel_parts:
                try:
                    with Image.open(os.path.join(current, filename)) as image:
                        if image.width / max(1, image.height) < 1.25:
                            continue
                except Exception:
                    continue
            candidate = re.sub(r"(?:build|guide)$", "", normalized)
            if normalized in target_names or candidate in target_names:
                priority = 0 if not rel_parts else 1
                matches.append((priority, filename.casefold(), os.path.join(current, filename)))
    if not matches:
        return None
    matches.sort()
    return matches[0][2]


def _readable_artwork(path: str | None) -> str | None:
    """Return an image path only when the file exists and Pillow can decode it."""
    if not path or not os.path.isfile(str(path)):
        return None
    try:
        if os.path.getsize(path) <= 0:
            return None
        with Image.open(path) as image:
            image.verify()
        return str(path)
    except Exception:
        return None


def _resolve_build_artwork(profile: dict) -> str | None:
    """Resolve Build art through the catalog and a verified on-disk portrait fallback.

    The Build view is a separate command surface from Index. Keep its dedicated
    landscape Build uploads first, then use the same character portrait shipped
    under images/<game>/character. The final direct lookup deliberately stays
    inside the selected game's character folder and validates the image bytes,
    so it cannot accidentally display a weapon or another game's duplicate.
    """
    record = profile if isinstance(profile, dict) else {}
    name = str(record.get("name") or "").strip()
    raw_game = str(record.get("game") or "").strip()
    game_key = _norm_asset_name(raw_game)
    game_aliases = {
        "hsr": "HSR", "honkaistarrail": "HSR",
        "gi": "GI", "genshin": "GI", "genshinimpact": "GI",
        "wuwa": "WUWA", "wutheringwaves": "WUWA",
        "zzz": "ZZZ", "zenless": "ZZZ", "zenlesszonezero": "ZZZ",
        "ae": "AE", "endfield": "AE", "arknightsendfield": "AE",
    }
    game = game_aliases.get(game_key, raw_game.upper())
    dedicated = _readable_artwork(_find_uploaded_build_art(record))
    if dedicated:
        return dedicated
    if not name:
        return None

    try:
        from museum.catalog import (
            find_local_artwork, find_local_character_art, infer_character_game,
        )
        if game not in {"HSR", "GI", "WUWA", "ZZZ", "AE"}:
            game = infer_character_game(name, record) or ""
        if game:
            lookup = {**record, "game": game, "section": "Characters"}
            for resolver in (find_local_character_art, find_local_artwork):
                try:
                    resolved = _readable_artwork(resolver(name, lookup))
                    if resolved:
                        return resolved
                except Exception:
                    continue
    except Exception:
        pass

    # Last-resort lookup for a packaged character portrait. This covers a
    # catalog-index miss without requiring a network request or GitHub cache.
    if game in {"HSR", "GI", "WUWA", "ZZZ", "AE"}:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        target_names = {_norm_asset_name(name)}
        slug = str(record.get("slug") or "").strip()
        if slug:
            target_names.add(_norm_asset_name(slug))
        for folder in (
            os.path.join(project_root, "images", game.lower(), "character"),
            os.path.join(project_root, game.lower(), "character"),
        ):
            if not os.path.isdir(folder):
                continue
            for filename in sorted(os.listdir(folder), key=str.casefold):
                stem, ext = os.path.splitext(filename)
                if ext.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                    continue
                if _norm_asset_name(stem) not in target_names:
                    continue
                resolved = _readable_artwork(os.path.join(folder, filename))
                if resolved:
                    return resolved
    return None


def _clean(value, fallback="Not indexed yet"):
    text = str(value or "").strip()
    return text if text else fallback


def _score_label(item):
    if not isinstance(item, dict):
        return "No verified score"
    score = item.get("score")
    tier = item.get("tier")
    if score is None:
        return _clean(tier, "Score pending")
    return f"{score}/100" + (f" • {tier}" if tier else "")


def _name(item):
    if isinstance(item, dict):
        return _clean(item.get("name"))
    return _clean(item)


class BuildGuideView(AstrixView):
    """Image-first Stitch archive with native Discord navigation controls."""
    TABS = ("overview", "equipment", "synergy", "advanced")
    LABELS = ("Overview", "Equipment", "Synergy", "Advanced")

    def __init__(self, data: dict, owner_id: int, art_url: str | None = None,
                 *, art_path: str | None = None, initial_tab: int = 0,
                 archive_mode: str = "build", language: str = "en", cog=None):
        super().__init__(timeout=43200)
        self.data = data or {}
        self.owner_id = str(owner_id)
        self.art_url = art_url
        self.art_path = art_path
        self.archive_mode = "weapon" if archive_mode == "weapon" else "build"
        self.language = normalize_language(language)
        self.cog = cog
        try:
            saved_player = cog._get_player(self.owner_id, cog._load_saves()) if cog is not None else {}
            self.phone_mode = is_phone_mode(saved_player)
            self.language = normalize_language(saved_player.get("language", self.language))
        except Exception:
            self.phone_mode = False
        self.tab = max(0, min(3, int(initial_tab)))
        self.message = None
        self._rebuild()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                build_text(self.language, "This archive belongs to another curator. Open your own with a build command."),
                ephemeral=True,
            )
            return False
        return True

    def build_payload(self):
        from museum import stitch_renderers
        if self.cog is not None:
            try:
                latest = self.cog._get_player(self.owner_id, self.cog._load_saves())
                self.language = normalize_language(latest.get("language", self.language))
                self.phone_mode = is_phone_mode(latest)
            except Exception as exc:
                print(f"[ASTRIX] Build banner locale refresh fallback: {type(exc).__name__}: {exc}")
        image = stitch_renderers.render_build_page(
            self.data, tab=self.tab, art_path=self.art_path,
            weapon_mode=(self.archive_mode == "weapon"),
            phone_mode=self.phone_mode,
            _locale=self.language,
        )
        payload = stitch_renderers.to_png_bytes(image)
        filename = "astrix_weapon_archive.png" if self.archive_mode == "weapon" else f"astrix_build_{self.TABS[self.tab]}.png"
        file = discord.File(io.BytesIO(payload), filename=filename)
        archive_title = build_text(self.language, 'Weapon Archive' if self.archive_mode == 'weapon' else 'Build Archive')
        title = f"ASTRIX {archive_title} · {self.data.get('name','Character')}"
        embed = discord.Embed(
            title=title,
            description=(
                build_text(self.language, "ASTRIX-native compatibility and design research. Scores are not source-game DPS simulations.")
                if self.archive_mode == "weapon" else
                f"{self.data.get('game_name') or self.data.get('game') or 'Unknown game'} · {build_text(self.language, self.data.get('role') or 'Role pending')} · {build_text(self.language, 'Page')} {self.tab+1}/4"
            ),
            color=discord.Colour.from_rgb(155, 123, 255),
        )
        embed.set_image(url=f"attachment://{filename}")
        embed.set_footer(text=build_text(self.language, "ASTRIX MULTIVERSE MUSEUM  •  Stitch artwork + interactive Discord controls"))
        return embed, file

    async def _refresh(self, interaction: discord.Interaction):
        # Acknowledge the component before rendering; image composition can
        # exceed Discord's 3-second initial interaction deadline.
        await defer_interaction(interaction)
        try:
            embed, file = await asyncio.to_thread(self.build_payload)
            # The player may have changed a_phone mode while this archive was
            # open. Rebuild controls and artwork together so they cannot drift.
            self._rebuild()
            await interaction.message.edit(embed=embed, attachments=[file], view=self)
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception(
                "Build guide refresh failed for user %s", self.owner_id
            )
            try:
                await interaction.followup.send(
                    build_text(
                        self.language,
                        "The Build page could not be refreshed. Please try again.",
                    ),
                    ephemeral=True,
                )
            except discord.HTTPException:
                logging.getLogger(__name__).warning(
                    "Could not deliver Build refresh error to user %s: %s",
                    self.owner_id, type(exc).__name__,
                )

    def _rebuild(self):
        self.clear_items()
        labels = ("Weapon Ranking",) if self.archive_mode == "weapon" else self.LABELS
        if self.phone_mode and self.archive_mode == "build":
            options = [
                discord.SelectOption(label=label, value=str(idx), default=idx == self.tab)
                for idx, label in enumerate(labels)
            ]
            tab_select = discord.ui.Select(
                placeholder=build_text(self.language, "Choose Build section..."),
                min_values=1,
                max_values=1,
                options=options,
                row=0,
            )
            async def select_phone_tab(interaction: discord.Interaction):
                self.tab = max(0, min(3, int(interaction.data.get("values", ["0"])[0])))
                self._rebuild()
                await self._refresh(interaction)
            tab_select.callback = single_flight_callback(self, select_phone_tab)
            self.add_item(tab_select)
        else:
            for idx, label in enumerate(labels):
                selected_tab = 1 if self.archive_mode == "weapon" else idx
                button = discord.ui.Button(
                    label=label,
                    style=discord.ButtonStyle.primary if selected_tab == self.tab else discord.ButtonStyle.secondary,
                    row=0,
                    custom_id=f"astrix_{self.archive_mode}_tab_{selected_tab}",
                )
                async def select_tab(interaction: discord.Interaction, selected=selected_tab):
                    self.tab = selected
                    self._rebuild()
                    await self._refresh(interaction)
                button.callback = single_flight_callback(self, select_tab)
                self.add_item(button)
        if self.archive_mode == "build":
            # Page arrows are self-explanatory; keep the visible controls compact.
            back = discord.ui.Button(label=None, emoji="◀", style=discord.ButtonStyle.secondary, row=1, disabled=self.tab == 0)
            nxt = discord.ui.Button(label=None, emoji="▶", style=discord.ButtonStyle.primary, row=1, disabled=self.tab == 3)
            back._astrix_icon_only = True
            nxt._astrix_icon_only = True
            search_character = discord.ui.Button(
                label="Search Character", emoji="🔎",
                style=discord.ButtonStyle.success, row=2,
            )
            async def go_back(interaction: discord.Interaction):
                self.tab = max(0, self.tab-1)
                self._rebuild()
                await self._refresh(interaction)
            async def go_next(interaction: discord.Interaction):
                self.tab = min(3, self.tab+1)
                self._rebuild()
                await self._refresh(interaction)
            async def open_character_search(interaction: discord.Interaction):
                picker = BuildCharacterPickerView(self.cog, interaction.user.id)
                await interaction.response.send_message(
                    view=picker, ephemeral=True,
                )
                try:
                    picker.message = await interaction.original_response()
                except (discord.HTTPException, AttributeError):
                    pass
            back.callback = single_flight_callback(self, go_back)
            nxt.callback = single_flight_callback(self, go_next)
            search_character.callback = single_flight_callback(self, open_character_search)
            self.add_item(back)
            self.add_item(nxt)
            self.add_item(search_character)
        localize_view(self, self.language)

    async def on_timeout(self):
        await _disable_build_view_on_timeout(self)

class _BuildSearchModal(AstrixModal, title="Search Characters"):
    query = discord.ui.Label(
        text="Character name",
        component=discord.ui.TextInput(
            placeholder="Search by character name, alias, or game...",
            required=False,
            max_length=80,
        ),
    )

    def __init__(self, picker: "BuildCharacterPickerView"):
        super().__init__(title=ui_text(picker.language, "Search Characters"))
        localize_modal(self, picker.language)
        self.picker = picker
        if picker.search_query:
            self.query.component.default = picker.search_query

    async def on_submit(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.picker.owner_id:
            return await interaction.response.send_message(
                build_text(self.picker.language, "This character picker belongs to another curator."), ephemeral=True
            )
        await defer_interaction(interaction)
        self.picker.search_query = str(self.query.component.value or "").strip()
        self.picker.page = 0
        self.picker._rebuild()
        message = getattr(self.picker, "message", None)
        if message is None:
            return await interaction.followup.send(
                build_text(
                    self.picker.language,
                    "The character picker is no longer available. Run `a build` again.",
                ),
                ephemeral=True,
            )
        try:
            await message.edit(view=self.picker)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            return await interaction.followup.send(
                build_text(
                    self.picker.language,
                    "The character picker could not be refreshed. Run `a build` again.",
                ),
                ephemeral=True,
            )


class BuildCharacterPickerView(AstrixLayoutView):
    """Searchable, paginated character directory that opens the Stitch Build Guide."""

    PER_PAGE = 25
    GAME_LABELS = {
        "All": "All Games",
        "HSR": "Honkai: Star Rail",
        "GI": "Genshin Impact",
        "WUWA": "Wuthering Waves",
        "ZZZ": "Zenless Zone Zero",
        "AE": "Arknights: Endfield",
    }

    def __init__(self, cog, owner_id: int, initial_query: str = "", locked_game: str | None = None):
        super().__init__(timeout=43200)
        self.cog = cog
        self.owner_id = str(owner_id)
        try:
            player = cog._get_player(self.owner_id, cog._load_saves())
            self.language = normalize_language(player.get("language"))
            self.phone_mode = is_phone_mode(player)
            self.PER_PAGE = 5 if self.phone_mode else type(self).PER_PAGE
        except Exception:
            self.language = "en"
            self.phone_mode = False
            self.PER_PAGE = type(self).PER_PAGE
        requested_game = str(locked_game or "").strip().upper()
        self.locked_game = requested_game if requested_game in self.GAME_LABELS and requested_game != "All" else None
        self.game_filter = self.locked_game or "All"
        self.search_query = str(initial_query or "").strip()
        self.page = 0
        self.message = None
        self._rebuild()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                build_text(self.language, "This Build character picker belongs to another curator. Run `a build` to open your own."),
                ephemeral=True,
            )
            return False
        return True

    async def on_timeout(self):
        await _disable_build_view_on_timeout(self)

    def _entries(self):
        query = self.search_query.casefold().strip()
        entries = []
        seen = set()
        for key, profile in CHARACTER_DIRECTORY.items():
            name = str(profile.get("name") or "").strip()
            game = str(profile.get("game") or "").upper()
            if not name or not game:
                continue
            identity = (game, name.casefold())
            if identity in seen:
                continue
            seen.add(identity)
            if self.game_filter != "All" and game != self.game_filter:
                continue
            if query and query not in name.casefold() and query not in game.casefold():
                continue
            entries.append((key, profile))
        entries.sort(key=lambda item: (item[1].get("name", "").casefold(), item[1].get("game", "")))
        return entries

    def _build_container(self):
        entries = self._entries()
        pages = max(1, (len(entries) + self.PER_PAGE - 1) // self.PER_PAGE)
        self.page = max(0, min(self.page, pages - 1))
        start = self.page * self.PER_PAGE
        chunk = entries[start:start + self.PER_PAGE]
        lines = []
        for index, (_, profile) in enumerate(chunk[:12], start=start + 1):
            game = str(profile.get("game") or "").upper()
            status = build_text(self.language, "Curated" if profile.get("status") == "astrix_curated" else (
                "Weapon verified" if profile.get("weapon_class") else "Research pending"
            ))
            lines.append(f"`{index:03}`  **{profile.get('name')}**  ·  `{game}`  ·  {status}")
        if len(chunk) > 12:
            lines.append(f"*+ {len(chunk) - 12} {build_text(self.language, 'more entries are available in the character selector.')}*")
        if not lines:
            lines = [f"*{build_text(self.language, 'No records match this search. Change the game filter or clear the query.')}*"]
        game_label = build_text(self.language, self.GAME_LABELS.get(self.game_filter, self.game_filter))
        query_line = f"  ·  **{build_text(self.language, 'SEARCH')}:** `{self.search_query[:60]}`" if self.search_query else ""
        summary = (
            f"# ✦ ASTRIX // BUILD ARCHIVE\n"
            f"## {build_text(self.language, 'Character Selection')}\n"
            f"`{game_label.upper()}`{query_line}\n"
            f"**{len(entries):,} {build_text(self.language, 'CHARACTERS FOUND')}**  ·  {build_text(self.language, 'PAGE')} **{self.page + 1}/{pages}**\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            + "\n".join(lines)
            + f"\n\n*{build_text(self.language, 'Select a character below to open its four-part Build dossier.')}*"
        )
        return discord.ui.Container(
            discord.ui.TextDisplay(summary),
            discord.ui.Separator(),
            discord.ui.TextDisplay(
                f"**{build_text(self.language, 'ARCHIVE CONTROLS')}**  ·  {build_text(self.language, 'Filter by game, search by character name, then select an entry. Your filters stay active while paging.')}"
            ),
            accent_colour=discord.Colour.from_rgb(230, 184, 92),
        )
    def _rebuild(self):
        self.clear_items()
        self.add_item(self._build_container())
        entries = self._entries()
        pages = max(1, (len(entries) + self.PER_PAGE - 1) // self.PER_PAGE)
        self.page = max(0, min(self.page, pages - 1))
        start = self.page * self.PER_PAGE
        chunk = entries[start:start + self.PER_PAGE]

        if not self.locked_game:
            game_options = [
                discord.SelectOption(
                    label=self.GAME_LABELS.get(code, code),
                    value=code,
                    default=self.game_filter == code,
                )
                for code in ("All", "HSR", "GI", "WUWA", "ZZZ", "AE")
            ]
            game_select = discord.ui.Select(
                placeholder=build_text(self.language, "Filter characters by game..."),
                min_values=1,
                max_values=1,
                options=game_options
            )

            async def choose_game(interaction: discord.Interaction):
                if not await self.interaction_check(interaction):
                    return
                selected = interaction.data.get("values", ["All"])[0]
                self.game_filter = selected if selected in self.GAME_LABELS else "All"
                self.page = 0
                self._rebuild()
                await interaction.response.edit_message(view=self)

            game_select.callback = single_flight_callback(self, choose_game)
            self.add_item(discord.ui.ActionRow(game_select))

        if chunk:
            character_options = []
            for key, profile in chunk:
                name = str(profile.get("name") or "Unknown")
                game = str(profile.get("game") or "—").upper()
                status = build_text(
                    self.language,
                    "Curated" if profile.get("status") == "astrix_curated" else (
                        "Weapon verified" if profile.get("weapon_class") else "Research pending"
                    ),
                )
                character_options.append(
                    discord.SelectOption(
                        label=name[:100],
                        value=key[:100],
                        description=f"{game} · {status}"[:100],
                    )
                )
            character_select = discord.ui.Select(
                placeholder=build_text(self.language, "Select a character to open its Build Guide..."),
                min_values=1,
                max_values=1,
                options=character_options
            )

            async def choose_character(interaction: discord.Interaction):
                if not await self.interaction_check(interaction):
                    return
                selected_key = interaction.data.get("values", [""])[0]
                profile = CHARACTER_DIRECTORY.get(selected_key)
                if not profile:
                    return await interaction.response.send_message(
                        build_text(self.language, "That character entry is no longer available. Refresh `a build` and try again."),
                        ephemeral=True,
                    )
                # Acknowledge before profile lookup and Stitch image rendering.
                await defer_interaction(interaction, thinking=True)
                query = f"{profile.get('game')} {profile.get('name')}"
                try:
                    data = await asyncio.to_thread(get_recommendations, query)
                except Exception:
                    import logging
                    logging.getLogger(__name__).exception(
                        "Build profile lookup failed for %s", query
                    )
                    return await interaction.followup.send(
                        build_text(
                            self.language,
                            "I couldn't load this character's Build profile. Please try again later.",
                        ),
                        ephemeral=True,
                    )
                if not data:
                    return await interaction.followup.send(
                        build_text(self.language, "I couldn't load this character's Build profile. Please try again later."),
                        ephemeral=True,
                    )
                # Build dossier artwork is a separate asset class. Never borrow
                # character portraits or image-archive URLs for this research page.
                art_path = _resolve_build_artwork({
                    "name": profile.get("name", data.get("name", "")),
                    "game": profile.get("game", data.get("game")),
                })
                player_locale = self.cog._get_player(
                    str(interaction.user.id), self.cog._load_saves()
                ).get("language", "en")
                guide = BuildGuideView(
                    data, owner_id=interaction.user.id,
                    art_path=art_path, language=player_locale, cog=self.cog,
                )
                embed, file = await asyncio.to_thread(guide.build_payload)
                await interaction.followup.send(embed=embed, file=file, view=guide)
                try:
                    await interaction.message.edit(
                        content=build_text(self.language, f"✦ Opened the Build Guide for **{profile.get('name')}**."),
                        view=None,
                    )
                except (discord.HTTPException, AttributeError):
                    pass

            character_select.callback = single_flight_callback(self, choose_character)
            self.add_item(discord.ui.ActionRow(character_select))

        search_button = discord.ui.Button(
            label=build_text(self.language, "Search"), emoji="🔎", style=discord.ButtonStyle.primary
        )
        clear_button = discord.ui.Button(
            label=build_text(self.language, "Clear Search"), emoji="✖", style=discord.ButtonStyle.secondary,
            disabled=not self.search_query,
        )
        previous = discord.ui.Button(
            label=None, emoji="◀", style=discord.ButtonStyle.secondary,
 disabled=self.page <= 0,
        )
        previous._astrix_icon_only = True
        next_button = discord.ui.Button(
            label=None, emoji="▶", style=discord.ButtonStyle.secondary,
            row=2, disabled=self.page >= pages - 1,
        )
        next_button._astrix_icon_only = True

        async def open_search(interaction: discord.Interaction):
            if await self.interaction_check(interaction):
                await interaction.response.send_modal(_BuildSearchModal(self))

        async def clear_search(interaction: discord.Interaction):
            if not await self.interaction_check(interaction):
                return
            self.search_query = ""
            self.page = 0
            self._rebuild()
            await interaction.response.edit_message(view=self)

        async def change_page(interaction: discord.Interaction, delta: int):
            if not await self.interaction_check(interaction):
                return
            self.page = max(0, min(pages - 1, self.page + delta))
            self._rebuild()
            await interaction.response.edit_message(view=self)

        search_button.callback = single_flight_callback(self, open_search)
        clear_button.callback = single_flight_callback(self, clear_search)
        previous.callback = single_flight_callback(self, lambda interaction: change_page(interaction, -1))
        next_button.callback = single_flight_callback(self, lambda interaction: change_page(interaction, 1))
        if self.phone_mode:
            # Keep touch actions comfortably separated on narrow Discord clients.
            self.add_item(discord.ui.ActionRow(search_button, clear_button))
            self.add_item(discord.ui.ActionRow(previous, next_button))
        else:
            self.add_item(discord.ui.ActionRow(search_button, clear_button, previous, next_button))
        localize_view(self, self.language)
