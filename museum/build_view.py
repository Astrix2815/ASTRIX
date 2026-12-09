"""ASTRIX Stitch Build Guide, rendered with Discord Components V2."""
from __future__ import annotations

import discord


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

    def __init__(self, data: dict, owner_id: int, art_url: str | None = None):
        super().__init__(timeout=900)
        self.data = data or {}
        self.owner_id = str(owner_id)
        self.art_url = art_url
        self.tab = 0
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
        title = f"# ✦ {_clean(d.get('name'), 'Character')} — Build Guide"
        context = (
            f"`{game.upper()}`  ·  **{role}**  ·  "
            f"**ASTRIX BUILD SYSTEM**\n"
            f"> {score} · Weapon-fit reference, not a full combat simulation"
        )
        return title, context, best

    def _overview(self):
        d = self.data
        title, context, best = self._base_parts()
        focus = d.get("focus") or []
        focus_text = " · ".join(str(x).replace("_", " ").title() for x in focus[:4])
        if not focus_text:
            focus_text = _clean(" / ".join(d.get("stat_priority") or []), "Research profile pending")
        children = [
            self._text(title + "\n" + context),
            discord.ui.Separator(),
        ]
        if self.art_url:
            children.append(
                discord.ui.Section(
                    self._text(
                        f"## CHARACTER ARTWORK\n"
                        f"**{_clean(d.get('name'), 'Character')}** · {_clean(d.get('game'))}\n"
                        f"{_clean(d.get('role'), 'Role pending')}"
                    ),
                    accessory=discord.ui.Thumbnail(url=self.art_url, description=f"{_clean(d.get('name'))} artwork"),
                )
            )
        children.extend([
            discord.ui.Separator(),
            self._text(
                "## Recommended Build\n"
                f"### {_clean(d.get('build_name') or d.get('build_path') or d.get('weapon_class'), 'Build profile pending')}\n"
                f"{_clean(d.get('build_summary') or d.get('description'), 'ASTRIX build profile for this character.')}"
            ),
            self._text(
                "### Quick Evaluation\n"
                f"**{_score_label(best)}**\n"
                "Weapon-fit reference score · not a character DPS simulation."
            ),
            self._text(
                "### Build Snapshot\n"
                f"**Formation role:** {_clean(d.get('role'), 'Pending')}\n"
                f"**Weapon branch:** {_clean(d.get('weapon_class'), 'Not verified')}\n"
                f"**Main focus:** {focus_text}"
            ),
            discord.ui.Separator(),
            self._text(
                "### Explore this build\n"
                "Use the tabs above or **Next** below to open Equipment, Team Synergy and Advanced details."
            ),
        ])
        return discord.ui.Container(*children, accent_colour=self.GOLD)

    def _equipment(self):
        d = self.data
        title, context, _ = self._base_parts()
        signature = d.get("signature")
        primary = d.get("primary")
        best = signature or primary
        best_title = "Best Weapon" if signature else "Best ASTRIX Weapon Fit"
        best_text = (
            f"**{_name(best)}**\n{_clean(best.get('reason'))}\n"
            f"`P1` · **{_score_label(best)}**"
            if isinstance(best, dict) else
            "Weapon-family verification or compatible candidates are still pending."
        )
        alternatives = d.get("alternatives") or []
        alt_text = "\n\n".join(
            f"**P{idx + 2} · {_name(item)}** · {_score_label(item)}\n{_clean(item.get('reason') if isinstance(item, dict) else '')}"
            for idx, item in enumerate(alternatives[:4])
        ) or "No verified alternative is indexed yet."
        set_name = d.get("best_set") or d.get("equipment_set")
        set_text = (
            f"**CORE · {set_name}**\n{_clean(d.get('set_reason'))}"
            if set_name else
            "**SET DATA PENDING**\nA verified best set has not been indexed for this character. No set is being guessed."
        )
        stats = d.get("main_stats") or d.get("main_stat_priority")
        stats_text = (
            "\n".join(f"• **P{idx + 1}** · {item}" for idx, item in enumerate(stats[:6]))
            if isinstance(stats, (list, tuple)) and stats else
            "Slot-by-slot main stats are not verified yet. See Stat Focus below."
        )
        substats = d.get("substats") or d.get("stat_priority") or []
        sub_text = " → ".join(str(x) for x in substats) if substats else "No verified substat priority yet."
        children = [
            self._text(title + "\n" + context),
            discord.ui.Separator(),
            self._text(
                f"## ⚔️ {best_title}\n{best_text}\n\n"
                f"## ⇄ Alternative Weapon\n{alt_text}"
            ),
            discord.ui.Separator(),
            self._text(
                f"## 🛡️ Best Set\n{set_text}\n\n"
                f"## 🎚️ Main Stats · Priority\n{stats_text}"
            ),
            self._text(
                f"## ☷ Substats · Order\n{sub_text}\n\n"
                f"**Weapon family:** {_clean(d.get('weapon_class'), 'Not verified')}"
            ),
        ]
        return discord.ui.Container(*children, accent_colour=self.GOLD)

    def _synergy(self):
        d = self.data
        title, context, _ = self._base_parts()
        children = [
            self._text(title + "\n" + context),
            discord.ui.Separator(),
        ]
        if self.team_mode == "best":
            role = _clean(d.get("role"), "Flexible")
            reasons = d.get("team_synergy") or []
            reason_text = "\n".join(f"• {line}" for line in reasons[:5]) or (
                "A character-specific team has not yet been curated. "
                "The slots below are role guidance, not named teammates."
            )
            children.extend([
                self._text(
                    "## ★ Best Team · Role Blueprint\n"
                    "**SLOT 1 · CARRY**\n"
                    f"{_clean(d.get('name'))} — {role}\n\n"
                    "**SLOT 2 · SETUP**\nApply the debuff, reaction, break or resource trigger this build needs.\n\n"
                    "**SLOT 3 · AMPLIFIER**\nExtend the damage window or improve uptime.\n\n"
                    "**SLOT 4 · SUSTAIN**\nKeep the formation stable."
                ),
                discord.ui.Separator(),
                self._text("### Why this formation works\n" + reason_text),
            ])
        else:
            bonds = [
                bond for bond in (d.get("bonds") or [])
                if isinstance(bond, dict) and bond.get("type") in {"cross_game_candidate", "cross_game_catalog"}
            ]
            if bonds:
                bond_lines = []
                for bond in bonds[:6]:
                    bond_lines.append(
                        f"**BOND · {_clean(bond.get('name'), 'Cross-Game Bond')}**\n"
                        f"{_clean(bond.get('partner'), 'Partner')} — {_clean(bond.get('theme'), 'Theme pending')}\n"
                        f"_{_clean(bond.get('effect'), 'Collection Bond only')}_"
                    )
                alt_text = "\n\n".join(bond_lines)
            else:
                alt_text = "No Cross-Game Bond is recorded for this character yet."
            children.append(
                self._text(
                    "## ◈ Alternative Team & Cross-Game Bond\n"
                    "Alternative team recommendations are shown only when character-specific pairing data is curated.\n\n"
                    + alt_text
                )
            )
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
        title, context, best = self._base_parts()
        components = (best or {}).get("components") if isinstance(best, dict) else {}
        labels = (
            ("stat_fit", "STATS"),
            ("passive_fit", "EFFECT"),
            ("condition_uptime", "UPTIME"),
            ("role_fit", "ROLE"),
            ("flexibility", "FLEX"),
        )
        score_text = (
            "\n".join(f"**{label}** · {components.get(key, '—')}" for key, label in labels)
            if components else "No component score breakdown is available for this weapon yet."
        )
        situational = d.get("situational_recommendations") or d.get("situational") or d.get("equipment_affinity")
        ranked = d.get("ranked_weapons") or []
        alternatives = d.get("alternatives") or []
        extra = [
            item for item in ranked
            if isinstance(item, dict) and item not in alternatives and item != best
        ]
        ranking_text = "\n".join(
            f"**#{idx + 2} {_name(item)}** · {_score_label(item)}"
            for idx, item in enumerate(extra[:5])
        ) or "No additional verified weapon rankings are indexed."
        children = [
            self._text(title + "\n" + context),
            discord.ui.Separator(),
            self._text(
                "## ⟳ Rotation · Combat Loop\n"
                f"{_clean(d.get('combat_loop'), 'Rotation research pending for this character.')}"
            ),
            self._text(
                "## ⬆ Skill Priority\n"
                f"{_clean(d.get('skill_priority'), 'Skill priority has not been verified yet.')}"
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
            self._text("## ◈ Build Alternatives · Extended Ranking\n" + ranking_text),
        ]
        return discord.ui.Container(*children, accent_colour=self.GOLD)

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
