"""ASTRIX Stitch Build Guide, rendered with Discord Components V2."""
from __future__ import annotations

import discord

from museum.astral_resonance import CHARACTER_DIRECTORY
from museum.resonance import get_recommendations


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


class BuildGuideView(discord.ui.LayoutView):
    """Discord-native translation of ASTRIX_STITCH_UI/build screens."""

    TABS = ("overview", "equipment", "synergy", "advanced")
    LABELS = ("A. Overview", "B. Equipment", "C. Synergy", "D. Advanced")
    GOLD = discord.Colour.from_rgb(230, 184, 92)
    CYAN = discord.Colour.from_rgb(92, 225, 230)

    def __init__(
        self, data: dict, owner_id: int, art_url: str | None = None,
        *, initial_tab: int = 0, archive_mode: str = "build",
    ):
        super().__init__(timeout=900)
        self.data = data or {}
        self.owner_id = str(owner_id)
        self.art_url = art_url
        self.archive_mode = "weapon" if archive_mode == "weapon" else "build"
        self.tab = max(0, min(3, int(initial_tab)))
        self.team_mode = "best"
        self._rebuild()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                "This Build Guide belongs to another curator. Run `a build` to open your own.",
                ephemeral=True,
            )
            return False
        return True

    def _text(self, content: str):
        return discord.ui.TextDisplay(content)

    def _base_parts(self):
        d = self.data
        game = _clean(d.get("game_name") or d.get("game"))
        role = _clean(d.get("role"), "Role pending")
        best = d.get("signature") or d.get("primary")
        score = _score_label(best)
        archive_title = "WEAPON ARCHIVE" if self.archive_mode == "weapon" else "BUILD ARCHIVE"
        title = f"# ✦ {_clean(d.get('name'), 'Character')} — {archive_title}"
        context = (
            f"`{game.upper()}`  ·  **{role}**  ·  **ASTRIX // CHARACTER PROFILE**\n"
            f"> {score} · Weapon-fit reference, not a full combat simulation"
        )
        return title, context, best

    def _header(self):
        title, context, _ = self._base_parts()
        archive_title = "WEAPON ARCHIVE" if self.archive_mode == "weapon" else "BUILD ARCHIVE"
        identity = f"**ASTRIX // {archive_title}**  ·  `PROFILE`\n{title}\n{context}"
        if self.art_url:
            return discord.ui.Section(
                self._text(identity),
                accessory=discord.ui.Thumbnail(url=self.art_url, description=f"{_clean(self.data.get('name'))} character artwork"),
            )
        return self._text(identity)

    def _overview(self):
        d = self.data
        _, _, best = self._base_parts()
        focus = d.get("focus") or d.get("stat_priority") or []
        focus_text = " · ".join(str(x).replace("_", " ").title() for x in focus[:4])
        if not focus_text:
            focus_text = _clean(d.get("weapon_class"), "Build research pending")
        score = _score_label(best)
        role = _clean(d.get("role"), "Role pending")
        game = _clean(d.get("game_name") or d.get("game"))
        build_name = _clean(
            d.get("build_name") or d.get("build_path") or d.get("weapon_class"),
            "Recommended build profile pending",
        )
        summary = _clean(
            d.get("build_summary") or d.get("description"),
            "ASTRIX is still collecting verified build data for this character.",
        )
        art = self._header()
        return discord.ui.Container(
            art,
            discord.ui.Separator(),
            self._text(
                "## ✦ RECOMMENDED BUILD\n"
                f"### {build_name}\n{summary}"
            ),
            self._text(
                "### QUICK EVALUATION\n"
                f"**{score}**\n"
                "_ASTRIX weapon-fit reference — not a full combat or DPS simulation._"
            ),
            discord.ui.Separator(),
            self._text(
                "### BUILD SNAPSHOT\n"
                f"**Formation Role**  ·  {role}\n"
                f"**Weapon Branch**  ·  {_clean(d.get('weapon_class'), 'Not verified')}\n"
                f"**Main Focus**  ·  {focus_text}\n"
                f"**Game**  ·  {game}"
            ),
            discord.ui.Separator(),
            self._text(
                "### EXPLORE THIS BUILD\n"
                "Use **B. Equipment** for weapons, sets and stats; "
                "**C. Synergy** for team pairings and Cross-Game Bonds; "
                "**D. Advanced** for rotation, skill priority and detailed fit calculations."
            ),
            accent_colour=self.GOLD,
        )
    def _equipment(self):
        d = self.data
        signature = d.get("signature")
        primary = d.get("primary")
        best = signature or primary
        best_title = "Best Weapon (Signature)" if signature else "Best ASTRIX Weapon Fit"
        if isinstance(best, dict):
            best_block = (
                f"**{_name(best)}**\n"
                f"{_clean(best.get('reason'), 'Primary compatible weapon in the ASTRIX index.')}\n"
                f"**P1 · {_score_label(best)}**"
            )
        else:
            best_block = "Weapon-family verification or compatible candidates are still pending."
        alternatives = d.get("alternatives") or []
        alt_lines = []
        for idx, item in enumerate(alternatives[:4], start=2):
            reason = item.get("reason") if isinstance(item, dict) else None
            alt_lines.append(
                f"**P{idx} · {_name(item)}**  ·  {_score_label(item)}\n"
                f"{_clean(reason, 'Compatible alternative; review its passive and conditions.')}"
            )
        alt_block = "\n\n".join(alt_lines) or "No verified alternative is indexed yet."
        set_name = d.get("best_set") or d.get("equipment_set")
        set_block = (
            f"**CORE · {set_name}**\n{_clean(d.get('set_reason'), 'Recommended equipment set.')}"
            if set_name else
            "**SET DATA PENDING**\nA verified best set has not been indexed. A set is not being guessed."
        )
        stats = d.get("main_stats") or d.get("main_stat_priority")
        if isinstance(stats, dict):
            stats_lines = [f"• **{slot}** · {value}" for slot, value in stats.items()]
        elif isinstance(stats, (list, tuple)):
            stats_lines = [f"• **{item}**" for item in stats[:8]]
        else:
            stats_lines = []
        stats_block = "\n".join(stats_lines) or "Slot-by-slot main stats are not verified yet."
        substats = d.get("substats") or d.get("stat_priority") or []
        if isinstance(substats, str):
            substats = [substats]
        sub_block = "\n".join(
            f"**{idx}.** {item}" for idx, item in enumerate(substats[:6], start=1)
        ) or "No verified substat priority yet."
        return discord.ui.Container(
            self._header(),
            discord.ui.Separator(),
            self._text(
                f"## ⚔️ {best_title}\n{best_block}"
            ),
            self._text(
                f"## ⇄ Alternative Weapon\n{alt_block}"
            ),
            discord.ui.Separator(),
            self._text(
                f"## 🛡️ Best Set\n{set_block}"
            ),
            self._text(
                f"## 🎚️ Main Stats · Priority\n{stats_block}"
            ),
            self._text(
                f"## ☷ Substats · Order\n{sub_block}"
            ),
            accent_colour=self.GOLD,
        )
    def _synergy(self):
        d = self.data
        children = [self._header(), discord.ui.Separator()]
        if self.team_mode == "best":
            team = d.get("best_team") or d.get("team") or []
            if isinstance(team, dict):
                team = team.get("members") or team.get("characters") or []
            if team:
                slots = []
                for idx, member in enumerate(team[:4], start=1):
                    if isinstance(member, dict):
                        name = _clean(member.get("name"))
                        role = _clean(member.get("role"), "FLEX")
                        reason = _clean(member.get("reason"), "Team role")
                    else:
                        name, role, reason = _clean(member), "TEAMMATE", "Recommended teammate"
                    slots.append(f"**SLOT {idx} · {role.upper()}**\n### {name}\n{reason}")
                team_text = "\n\n".join(slots)
            else:
                role = _clean(d.get("role"), "Flexible")
                team_text = (
                    f"**SLOT 1 · CARRY**\n### {_clean(d.get('name'))}\n{role}\n\n"
                    "**SLOT 2 · SETUP**\nApply the debuff, reaction, break or resource trigger this build needs.\n\n"
                    "**SLOT 3 · AMPLIFIER**\nExtend the damage window or improve uptime.\n\n"
                    "**SLOT 4 · SUSTAIN**\nKeep the formation stable."
                )
            reasons = d.get("team_synergy") or d.get("team_reason") or []
            if isinstance(reasons, str):
                reasons = [reasons]
            reason_text = "\n".join(f"• {line}" for line in reasons[:6]) or (
                "Character-specific team reasoning is not curated yet. "
                "The role slots above are guidance, not invented teammate names."
            )
            children.extend([
                self._text(
                    "## ★ Best Team — Role Blueprint\n"
                    "**PRIORITY #1 · TEAM SYNERGY**\n"
                    f"{_clean(d.get('team_name'), 'Recommended Formation')}"
                ),
                self._text(team_text),
                discord.ui.Separator(),
                self._text("### Why this formation works\n" + reason_text),
            ])
        else:
            bonds = [
                bond for bond in (d.get("bonds") or [])
                if isinstance(bond, dict)
                and bond.get("type") in {"cross_game_candidate", "cross_game_catalog"}
            ]
            bond_lines = []
            for bond in bonds[:6]:
                bond_lines.append(
                    f"**BOND · {_clean(bond.get('name'), 'Cross-Game Bond')}**\n"
                    f"### {_clean(bond.get('partner'), 'Partner pending')}\n"
                    f"{_clean(bond.get('theme'), 'Theme pending')}\n"
                    f"_{_clean(bond.get('effect'), 'Collection/lore link only')}_"
                )
            alt_teams = d.get("alternative_teams") or d.get("team_alternatives") or []
            alt_lines = []
            for team in alt_teams[:4] if isinstance(alt_teams, list) else []:
                if isinstance(team, dict):
                    alt_lines.append(
                        f"**{_clean(team.get('name'), 'Alternative Team')}**\n"
                        f"{_clean(team.get('reason'), 'Alternative formation')}"
                    )
                else:
                    alt_lines.append(f"**{_clean(team)}**")
            children.append(self._text(
                "## ◈ Alternative Team & Cross-Game Bond\n"
                "Alternative pairings are displayed only when character-specific data is curated. "
                "Cross-Game Bonds are separate from in-game team mechanics."
            ))
            if alt_lines:
                children.append(self._text("### Alternative Formations\n" + "\n\n".join(alt_lines)))
            children.append(self._text(
                "### ASTRIX Cross-Game Bonds\n"
                + ("\n\n".join(bond_lines) if bond_lines else "No Cross-Game Bond is recorded for this character yet.")
            ))
        children.extend([
            discord.ui.Separator(),
            self._text(
                "_Cross-Game Bonds are collection/lore links. They do not grant combat buffs "
                "or replace in-game team synergy._"
            ),
        ])
        return discord.ui.Container(*children, accent_colour=self.CYAN)
    def _advanced(self):
        d = self.data
        best = d.get("signature") or d.get("primary")
        components = (best or {}).get("components") if isinstance(best, dict) else {}
        labels = (
            ("stat_fit", "STATS"),
            ("passive_fit", "EFFECT"),
            ("condition_uptime", "UPTIME"),
            ("role_fit", "ROLE"),
            ("flexibility", "FLEX"),
        )
        score_text = (
            "\n".join(f"**{label}**  ·  {components.get(key, '—')}" for key, label in labels)
            if components else "No component score breakdown is available for this weapon yet."
        )
        rotation = d.get("combat_loop") or d.get("rotation")
        skills = d.get("skill_priority") or d.get("talent_priority")
        situational = d.get("situational_recommendations") or d.get("situational") or d.get("equipment_affinity")
        ranked = d.get("ranked_weapons") or []
        alternatives = d.get("alternatives") or []
        extra = [
            item for item in ranked
            if isinstance(item, dict) and item not in alternatives and item != best
        ]
        ranking = "\n".join(
            f"**#{idx + 3} {_name(item)}**  ·  {_score_label(item)}"
            for idx, item in enumerate(extra[:6])
        ) or "No additional verified weapon rankings are indexed."
        return discord.ui.Container(
            self._header(),
            discord.ui.Separator(),
            self._text(
                "## ⟳ Rotation (Combat Loop)\n"
                f"{_clean(rotation, 'Rotation research pending for this character.')}"
            ),
            self._text(
                "## ⬆ Skill Priority\n"
                f"{_clean(skills, 'Skill priority has not been verified yet.')}"
            ),
            discord.ui.Separator(),
            self._text(
                "## 💡 Situational Recommendations\n"
                f"{_clean(situational, 'No verified situational recommendations yet.')}"
            ),
            self._text(
                "## ⌘ Detailed Calculations · Weapon Fit\n"
                f"{score_text}\n\n"
                "_ASTRIX design score; not a source-game damage simulation._"
            ),
            self._text(
                f"## ◈ Build Alternatives · Extended Ranking\n{ranking}"
            ),
            accent_colour=self.GOLD,
        )
    def _build_container(self):
        return (
            self._overview(),
            self._equipment(),
            self._synergy(),
            self._advanced(),
        )[self.tab]

    def _rebuild(self):
        self.clear_items()
        self.add_item(self._build_container())

        tab_buttons = []
        for idx, label in enumerate(self.LABELS):
            button = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.primary if idx == self.tab else discord.ButtonStyle.secondary,
                custom_id=f"astrix_build_tab_{idx}",
            )

            async def select_tab(interaction: discord.Interaction, selected=idx):
                self.tab = selected
                self._rebuild()
                await interaction.response.edit_message(view=self)

            button.callback = select_tab
            tab_buttons.append(button)
        self.add_item(discord.ui.ActionRow(*tab_buttons))

        if self.tab == 2:
            modes = []
            for mode, label in (("best", "★ Best Team"), ("alt", "◈ Alternative & Bond")):
                button = discord.ui.Button(
                    label=label,
                    style=discord.ButtonStyle.primary if self.team_mode == mode else discord.ButtonStyle.secondary,
                    custom_id=f"astrix_build_team_{mode}",
                )

                async def select_mode(interaction: discord.Interaction, selected=mode):
                    self.team_mode = selected
                    self._rebuild()
                    await interaction.response.edit_message(view=self)

                button.callback = select_mode
                modes.append(button)
            self.add_item(discord.ui.ActionRow(*modes))

        back = discord.ui.Button(
            label="Back",
            emoji="◀",
            style=discord.ButtonStyle.secondary,
            disabled=self.tab == 0,
            custom_id="astrix_build_back",
        )
        next_button = discord.ui.Button(
            label="Next",
            emoji="▶",
            style=discord.ButtonStyle.primary,
            disabled=self.tab == 3,
            custom_id="astrix_build_next",
        )

        async def go_back(interaction: discord.Interaction):
            self.tab = max(0, self.tab - 1)
            self._rebuild()
            await interaction.response.edit_message(view=self)

        async def go_next(interaction: discord.Interaction):
            self.tab = min(3, self.tab + 1)
            self._rebuild()
            await interaction.response.edit_message(view=self)

        back.callback = go_back
        next_button.callback = go_next
        self.add_item(discord.ui.ActionRow(back, next_button))

    async def on_timeout(self):
        for item in self.walk_children():
            if isinstance(item, discord.ui.Button):
                item.disabled = True



class _BuildSearchModal(discord.ui.Modal, title="Search Characters"):
    query = discord.ui.TextInput(
        label="Character name",
        placeholder="Search by character name, alias, or game...",
        required=False,
        max_length=80,
    )

    def __init__(self, picker: "BuildCharacterPickerView"):
        super().__init__()
        self.picker = picker
        if picker.search_query:
            self.query.default = picker.search_query

    async def on_submit(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.picker.owner_id:
            return await interaction.response.send_message(
                "This character picker belongs to another curator.", ephemeral=True
            )
        self.picker.search_query = str(self.query.value or "").strip()
        self.picker.page = 0
        self.picker._rebuild()
        await interaction.response.defer()
        if self.picker.message:
            await self.picker.message.edit(view=self.picker)


class BuildCharacterPickerView(discord.ui.LayoutView):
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

    def __init__(self, cog, owner_id: int, initial_query: str = ""):
        super().__init__(timeout=900)
        self.cog = cog
        self.owner_id = str(owner_id)
        self.game_filter = "All"
        self.search_query = str(initial_query or "").strip()
        self.page = 0
        self.message = None
        self._rebuild()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                "This Build character picker belongs to another curator. Run `a build` to open your own.",
                ephemeral=True,
            )
            return False
        return True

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
            status = "CURATED" if profile.get("status") == "astrix_curated" else (
                "WEAPON VERIFIED" if profile.get("weapon_class") else "RESEARCH PENDING"
            )
            lines.append(f"`{index:03}`  **{profile.get('name')}**  ·  `{game}`  ·  {status}")
        if len(chunk) > 12:
            lines.append(f"*+ {len(chunk) - 12} more entries are available in the character selector.*")
        if not lines:
            lines = ["*No records match this search. Change the game filter or clear the query.*"]
        game_label = self.GAME_LABELS.get(self.game_filter, self.game_filter)
        query_line = f"  ·  **SEARCH:** `{self.search_query[:60]}`" if self.search_query else ""
        summary = (
            f"# ✦ ASTRIX // BUILD ARCHIVE\n"
            f"## Character Selection\n"
            f"`{game_label.upper()}`{query_line}\n"
            f"**{len(entries):,} CHARACTERS FOUND**  ·  PAGE **{self.page + 1}/{pages}**\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            + "\n".join(lines)
            + "\n\n*Select a character below to open its four-part Build dossier.*"
        )
        return discord.ui.Container(
            discord.ui.TextDisplay(summary),
            discord.ui.Separator(),
            discord.ui.TextDisplay(
                "**ARCHIVE CONTROLS**  ·  Filter by game, search by character name, "
                "then select an entry. Your filters stay active while paging."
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

        game_options = [
            discord.SelectOption(
                label=self.GAME_LABELS.get(code, code),
                value=code,
                default=self.game_filter == code,
            )
            for code in ("All", "HSR", "GI", "WUWA", "ZZZ", "AE")
        ]
        game_select = discord.ui.Select(
            placeholder="Filter characters by game...",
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

        game_select.callback = choose_game
        self.add_item(discord.ui.ActionRow(game_select))

        if chunk:
            character_options = []
            for key, profile in chunk:
                name = str(profile.get("name") or "Unknown")
                game = str(profile.get("game") or "—").upper()
                status = "Curated" if profile.get("status") == "astrix_curated" else (
                    "Weapon verified" if profile.get("weapon_class") else "Research pending"
                )
                character_options.append(
                    discord.SelectOption(
                        label=name[:100],
                        value=key[:100],
                        description=f"{game} · {status}"[:100],
                    )
                )
            character_select = discord.ui.Select(
                placeholder="Select a character to open its Build Guide...",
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
                        "That character entry is no longer available. Refresh `a build` and try again.",
                        ephemeral=True,
                    )
                query = f"{profile.get('game')} {profile.get('name')}"
                data = get_recommendations(query)
                if not data:
                    return await interaction.response.send_message(
                        "I couldn't load this character's Build profile. Please try again later.",
                        ephemeral=True,
                    )
                _, character_info = self.cog._find_pool_entry(
                    data.get("name", profile.get("name")),
                    allowed_sections={"characters"},
                )
                art_url = (
                    character_info.get("image_url")
                    or character_info.get("art_url")
                    or data.get("image_url")
                    or data.get("art_url")
                )
                if not isinstance(art_url, str) or not art_url.startswith(("https://", "http://")):
                    art_url = None
                guide = BuildGuideView(data, owner_id=interaction.user.id, art_url=art_url)
                await interaction.response.defer()
                await interaction.followup.send(view=guide)
                try:
                    await interaction.message.edit(
                        content=f"✦ Opened the Build Guide for **{profile.get('name')}**.",
                        view=None,
                    )
                except (discord.HTTPException, AttributeError):
                    pass

            character_select.callback = choose_character
            self.add_item(discord.ui.ActionRow(character_select))

        search_button = discord.ui.Button(
            label="Search", emoji="🔎", style=discord.ButtonStyle.primary
        )
        clear_button = discord.ui.Button(
            label="Clear Search", emoji="✖", style=discord.ButtonStyle.secondary,
            disabled=not self.search_query,
        )
        previous = discord.ui.Button(
            label="Prev", emoji="◀", style=discord.ButtonStyle.secondary,
 disabled=self.page <= 0,
        )
        next_button = discord.ui.Button(
            label="Next", emoji="▶", style=discord.ButtonStyle.secondary,
            row=2, disabled=self.page >= pages - 1,
        )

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

        search_button.callback = open_search
        clear_button.callback = clear_search
        previous.callback = lambda interaction: change_page(interaction, -1)
        next_button.callback = lambda interaction: change_page(interaction, 1)
        self.add_item(discord.ui.ActionRow(search_button, clear_button, previous, next_button))
