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
    """Find the per-character Build artwork stored in the game's root folder.

    The legacy game folders (./hsr, ./gi, ./wuwa, ./zzz, ./ae) are the
    Build-data image archive. Do not confuse them with ./images/<game>,
    which contains ordinary Index/character artwork.
    """
    raw_game = str((profile or {}).get("game") or "").strip()
    game_key = _norm_asset_name(raw_game)
    game = {
        "hsr": "hsr",
        "honkaistarrail": "hsr",
        "gi": "gi",
        "genshin": "gi",
        "genshinimpact": "gi",
        "wuwa": "wuwa",
        "wutheringwaves": "wuwa",
        "zzz": "zzz",
        "zenless": "zzz",
        "zenlesszonezero": "zzz",
        "ae": "ae",
        "endfield": "ae",
        "arknightsendfield": "ae",
    }.get(game_key, "")
    name = str((profile or {}).get("name") or "").strip()
    if not game or not name:
        return None
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    game_root = os.path.join(project_root, game)
    if not os.path.isdir(game_root):
        return None

    slug = str((profile or {}).get("slug") or "").strip()
    # Preserve the catalog's candidate order. Variant-specific filenames must
    # outrank their base character (e.g. robinsummer.png before robin.png).
    candidate_names = []
    for value in (name, slug):
        normalized = _norm_asset_name(value)
        if normalized and normalized not in candidate_names:
            candidate_names.append(normalized)
    try:
        from museum.catalog import _character_art_slug_candidates
        for value in (name, slug):
            if not value:
                continue
            for candidate_name in _character_art_slug_candidates(value):
                normalized = _norm_asset_name(candidate_name)
                if normalized and normalized not in candidate_names:
                    candidate_names.append(normalized)
    except Exception:
        pass
    candidate_priority = {value: index for index, value in enumerate(candidate_names)}
    candidate_count = max(1, len(candidate_names))

    extensions = {".png", ".jpg", ".jpeg", ".webp"}
    matches = []
    for filename in os.listdir(game_root):
        stem, ext = os.path.splitext(filename)
        if ext.lower() not in extensions or filename.startswith("."):
            continue
        normalized = _norm_asset_name(stem)
        candidate = re.sub(r"(?:build|guide)$", "", normalized)
        if normalized in candidate_priority:
            priority = candidate_priority[normalized]
        elif candidate in candidate_priority:
            priority = candidate_count + candidate_priority[candidate]
        else:
            continue
        path = os.path.join(game_root, filename)
        try:
            with Image.open(path) as image:
                image.verify()
        except Exception:
            continue
        matches.append((priority, filename.casefold(), path))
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
    """Resolve Build Data artwork stored only in the five game-root folders.

    The root-level hsr/, gi/, wuwa/, zzz/, and ae/ files are external per-game
    Build Data assets. The images/ tree belongs to the separate Build Archive
    and must never be used as a Build Data substitute.
    """
    record = profile if isinstance(profile, dict) else {}
    return _readable_artwork(_find_uploaded_build_art(record))


def _find_archive_artwork(profile: dict) -> str | None:
    """Find Index/Archive artwork only; never borrow game-root Build Data files."""
    raw_game = str((profile or {}).get("game") or "").strip()
    game_key = _norm_asset_name(raw_game)
    game = {
        "hsr": "HSR", "honkaistarrail": "HSR",
        "gi": "GI", "genshin": "GI", "genshinimpact": "GI",
        "wuwa": "WUWA", "wutheringwaves": "WUWA",
        "zzz": "ZZZ", "zenless": "ZZZ", "zenlesszonezero": "ZZZ",
        "ae": "AE", "endfield": "AE", "arknightsendfield": "AE",
    }.get(game_key, "")
    name = str((profile or {}).get("name") or "").strip()
    if not game or not name:
        return None
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    images_root = os.path.join(project_root, "images")
    game_dir = next(
        (os.path.join(images_root, folder) for folder in os.listdir(images_root)
         if os.path.isdir(os.path.join(images_root, folder))
         and _norm_asset_name(folder) == _norm_asset_name(game)),
        None,
    ) if os.path.isdir(images_root) else None
    if not game_dir:
        return None
    character_dir = os.path.join(game_dir, "character")
    if not os.path.isdir(character_dir):
        return None

    target_names = {_norm_asset_name(name)}
    slug = str((profile or {}).get("slug") or "").strip()
    if slug:
        target_names.add(_norm_asset_name(slug))
    try:
        from museum.catalog import _character_art_slug_candidates
        target_names.update(
            _norm_asset_name(candidate)
            for candidate in _character_art_slug_candidates(name)
            if candidate
        )
        if slug:
            target_names.update(
                _norm_asset_name(candidate)
                for candidate in _character_art_slug_candidates(slug)
                if candidate
            )
    except Exception:
        pass

    extensions = {".png", ".jpg", ".jpeg", ".webp"}
    matches = []
    for filename in os.listdir(character_dir):
        stem, ext = os.path.splitext(filename)
        if ext.lower() not in extensions or filename.startswith("."):
            continue
        normalized = _norm_asset_name(stem)
        if normalized not in target_names:
            continue
        path = os.path.join(character_dir, filename)
        try:
            with Image.open(path) as image:
                image.verify()
        except Exception:
            continue
        matches.append((filename.casefold(), path))
    matches.sort()
    return matches[0][1] if matches else None


def _resolve_archive_artwork(profile: dict) -> str | None:
    """Resolve Archive artwork exclusively from images/<game>/character."""
    return _readable_artwork(_find_archive_artwork(profile))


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
    """Per-game Build Data card or interactive Museum Build Archive view."""
    TABS = ("overview", "equipment", "synergy", "advanced")
    LABELS = ("Overview", "Equipment", "Synergy", "Advanced")

    def __init__(self, data: dict, owner_id: int, art_url: str | None = None,
                 *, art_path: str | None = None, initial_tab: int = 0,
                 archive_mode: str = "build", build_data_mode: bool = False,
                 language: str = "en", cog=None,
                 player_snapshot: dict | None = None):
        super().__init__(timeout=43200)
        self.data = data or {}
        self.owner_id = str(owner_id)
        self.art_url = art_url
        self.art_path = art_path
        self.archive_mode = "weapon" if archive_mode == "weapon" else "build"
        # Per-game commands share the Stitch renderer, but must keep a distinct
        # Build Data identity and use only the game-root artwork passed by bot.py.
        self.build_data_mode = bool(build_data_mode) and self.archive_mode != "weapon"
        self.language = normalize_language(language)
        self.cog = cog
        self.player_snapshot = (
            dict(player_snapshot) if isinstance(player_snapshot, dict) else {}
        )
        self._pending_player_snapshot = (
            dict(self.player_snapshot) if self.player_snapshot else None
        )
        self.phone_mode = is_phone_mode(self.player_snapshot)
        self.language = normalize_language(
            self.player_snapshot.get("language", self.language)
        )
        self.tab = max(0, min(3, int(initial_tab)))
        self.message = None
        self._rebuild()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                build_text(self.language, "This Build view belongs to another curator. Open your own with a build command."),
                ephemeral=True,
            )
            return False
        return True

    def build_payload(self):
        if self.cog is not None:
            try:
                if self._pending_player_snapshot is not None:
                    latest = self._pending_player_snapshot
                    self._pending_player_snapshot = None
                else:
                    latest = self.cog._load_player_snapshot(self.owner_id)
                if isinstance(latest, dict):
                    self.player_snapshot = dict(latest)
                    self.language = normalize_language(latest.get("language", self.language))
                    self.phone_mode = is_phone_mode(latest)
            except Exception as exc:
                print(f"[ASTRIX] Build banner locale refresh fallback: {type(exc).__name__}: {exc}")
        if self.build_data_mode:
            # Build Data assets are already complete source-game cards (portrait,
            # stats, equipment and build details). Attach the original file as-is:
            # never crop it into the Museum Build Archive's portrait/table layout.
            image_path = _readable_artwork(self.art_path)
            if not image_path:
                raise FileNotFoundError(
                    "No uploaded per-game Build Data card is available for this character."
                )
            extension = os.path.splitext(image_path)[1].lower()
            if extension not in {".png", ".jpg", ".jpeg", ".webp"}:
                extension = ".png"
            filename = f"astrix_game_build_data{extension}"
            file = discord.File(image_path, filename=filename)
            game_name = self.data.get("game_name") or self.data.get("game") or "Unknown game"
            role = self.data.get("role")
            description = str(game_name)
            if role and str(role).strip():
                description += f" · {build_text(self.language, role)}"
            embed = discord.Embed(
                title=f"ASTRIX {build_text(self.language, 'Build Data')} · {self.data.get('name', 'Character')}",
                description=description,
                color=discord.Colour.from_rgb(85, 200, 232),
            )
            embed.set_image(url=f"attachment://{filename}")
            embed.set_footer(
                text=build_text(
                    self.language,
                    "ASTRIX GAME BUILD DATA • Original uploaded build card",
                )
            )
            return embed, file

        from museum import stitch_renderers
        image = stitch_renderers.render_build_page(
            self.data, tab=self.tab, art_path=self.art_path,
            weapon_mode=(self.archive_mode == "weapon"),
            phone_mode=self.phone_mode,
            _locale=self.language,
        )
        payload = stitch_renderers.to_png_bytes(image)
        if self.archive_mode == "weapon":
            filename = "astrix_weapon_archive.png"
        else:
            filename = f"astrix_build_{self.TABS[self.tab]}.png"
        file = discord.File(io.BytesIO(payload), filename=filename)
        mode_title = "Weapon Archive" if self.archive_mode == "weapon" else "Build Archive"
        archive_title = build_text(self.language, mode_title)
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
        embed.set_footer(
            text=build_text(
                self.language,
                "ASTRIX MULTIVERSE MUSEUM  •  Stitch artwork + interactive Discord controls",
            )
        )
        return embed, file

    async def _refresh(self, interaction: discord.Interaction):
        # Acknowledge the component before rendering; image composition can
        # exceed Discord's 3-second initial interaction deadline.
        await defer_interaction(interaction)
        try:
            embed, file = await asyncio.to_thread(self.build_payload)
            # The player may have changed a_phone mode while this view was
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
        if self.build_data_mode:
            # A Build Data card is one complete uploaded image, not four Archive
            # tabs. Keep only the action that opens another game-specific card.
            search_character = discord.ui.Button(
                label="Search Character",
                emoji="🔎",
                style=discord.ButtonStyle.success,
                row=0,
                custom_id="astrix_build_data_search",
            )

            async def open_character_search(interaction: discord.Interaction):
                picker = BuildCharacterPickerView(
                    self.cog,
                    interaction.user.id,
                    locked_game=str(self.data.get("game") or "").upper(),
                    build_data_mode=True,
                    player_snapshot=self.player_snapshot,
                )
                await interaction.response.send_message(view=picker, ephemeral=True)
                try:
                    picker.message = await interaction.original_response()
                except (discord.HTTPException, AttributeError):
                    pass

            search_character.callback = single_flight_callback(self, open_character_search)
            self.add_item(search_character)
            localize_view(self, self.language)
            return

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
                picker = BuildCharacterPickerView(
                    self.cog, interaction.user.id,
                    locked_game=(str(self.data.get("game") or "").upper() if self.build_data_mode else None),
                    build_data_mode=self.build_data_mode,
                    player_snapshot=self.player_snapshot,
                )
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

    def __init__(
        self, cog, owner_id: int, initial_query: str = "",
        locked_game: str | None = None, player_snapshot: dict | None = None,
        build_data_mode: bool = False,
    ):
        super().__init__(timeout=43200)
        self.cog = cog
        self.owner_id = str(owner_id)
        self.build_data_mode = bool(build_data_mode)
        self.player_snapshot = (
            dict(player_snapshot) if isinstance(player_snapshot, dict) else {}
        )
        self.language = normalize_language(self.player_snapshot.get("language", "en"))
        self.phone_mode = is_phone_mode(self.player_snapshot)
        self.PER_PAGE = 5 if self.phone_mode else type(self).PER_PAGE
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
        directory_title = "GAME BUILD DATA" if self.build_data_mode else "BUILD ARCHIVE"
        open_hint = (
            "Select a character below to open its original Build Data card."
            if self.build_data_mode else
            "Select a character below to open its four-part Build dossier."
        )
        summary = (
            f"# ✦ ASTRIX // {build_text(self.language, directory_title)}\n"
            f"## {build_text(self.language, 'Character Selection')}\n"
            f"`{game_label.upper()}`{query_line}\n"
            f"**{len(entries):,} {build_text(self.language, 'CHARACTERS FOUND')}**  ·  {build_text(self.language, 'PAGE')} **{self.page + 1}/{pages}**\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            + "\n".join(lines)
            + f"\n\n*{build_text(self.language, open_hint)}*"
        )
        return discord.ui.Container(
            discord.ui.TextDisplay(summary),
            discord.ui.Separator(),
            discord.ui.TextDisplay(
                f"**{build_text(self.language, 'BUILD DATA CONTROLS' if self.build_data_mode else 'ARCHIVE CONTROLS')}**  ·  {build_text(self.language, 'Filter by game, search by character name, then select an entry. Your filters stay active while paging.')}"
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
                placeholder=build_text(
                    self.language,
                    "Select a character to open its original Build Data card..."
                    if self.build_data_mode else
                    "Select a character to open its Build Guide..."
                ),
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
                    if not self.build_data_mode:
                        return await interaction.followup.send(
                            build_text(
                                self.language,
                                "I couldn't load this character's Build profile. Please try again later.",
                            ),
                            ephemeral=True,
                        )
                    data = None
                if not data and not self.build_data_mode:
                    return await interaction.followup.send(
                        build_text(self.language, "I couldn't load this character's Build profile. Please try again later."),
                        ephemeral=True,
                    )
                data = dict(data or {})
                data.setdefault("name", profile.get("name", "Character"))
                data.setdefault("game", profile.get("game", ""))
                # The selected game's Build Archive uses its Index artwork.
                # Uploaded game-root build cards belong only to per-game Build Data.
                art_resolver = (
                    _resolve_build_artwork if self.build_data_mode
                    else _resolve_archive_artwork
                )
                art_path = await asyncio.to_thread(
                    art_resolver,
                    {
                        "name": profile.get("name", data.get("name", "")),
                        "game": profile.get("game", data.get("game")),
                    },
                )
                if self.build_data_mode and not art_path:
                    return await interaction.followup.send(
                        build_text(
                            self.language,
                            "No uploaded Build Data card is available for this character yet. Please choose another character with a Build Data image.",
                        ),
                        ephemeral=True,
                    )
                if self.build_data_mode:
                    data.setdefault("role", "Build Data")
                player_snapshot = await asyncio.to_thread(
                    self.cog._load_player_snapshot, str(interaction.user.id)
                )
                player_locale = normalize_language(
                    player_snapshot.get("language", "en")
                )
                guide = BuildGuideView(
                    data, owner_id=interaction.user.id,
                    art_path=art_path, language=player_locale, cog=self.cog,
                    build_data_mode=self.build_data_mode,
                    player_snapshot=player_snapshot,
                )
                embed, file = await asyncio.to_thread(guide.build_payload)
                await interaction.followup.send(embed=embed, file=file, view=guide)
                try:
                    await interaction.message.edit(
                        content=build_text(
                            self.language,
                            f"✦ Opened the {'Build Data card' if self.build_data_mode else 'Build Guide'} for **{profile.get('name')}**.",
                        ),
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
