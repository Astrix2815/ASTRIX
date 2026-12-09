"""Interactive four-tab Build Guide UI for ASTRIX Discord."""
from __future__ import annotations

import discord


def _clean(value, fallback="Not indexed yet"):
    text = str(value or "").strip()
    return text if text else fallback


def _score_label(item):
    if not item:
        return "No verified score"
    score = item.get("score")
    tier = item.get("tier")
    if score is None:
        return _clean(tier, "Score pending")
    return f"{score}/100" + (f" • {tier}" if tier else "")


class BuildGuideView(discord.ui.View):
    """A. Overview / B. Equipment / C. Synergy / D. Advanced."""

    TABS = ("overview", "equipment", "synergy", "advanced")
    LABELS = {
        "overview": "A. Overview",
        "equipment": "B. Equipment",
        "synergy": "C. Synergy",
        "advanced": "D. Advanced",
    }

    def __init__(self, data: dict, owner_id: int, art_url: str | None = None):
        super().__init__(timeout=900)
        self.data = data or {}
        self.owner_id = str(owner_id)
        self.art_url = art_url
        self.tab = "overview"
        self._rebuild()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                "This Build Guide belongs to another curator. Run `a build` to open your own.",
                ephemeral=True,
            )
            return False
        return True

    def _base_embed(self):
        d = self.data
        game = _clean(d.get("game"))
        game_name = _clean(d.get("game_name"), game)
        role = _clean(d.get("role"), "Role pending")
        best = d.get("signature") or d.get("primary")
        score_text = _score_label(best)
        embed = discord.Embed(
            title=f"✦ {d.get('name', 'Character')} — Build Guide",
            description=(
                f"**{game_name}** • `{game}`  |  **{role}**\n"
                f"ASTRIX Build System · ASTRIX-native recommendations"
            ),
            color=discord.Color.from_rgb(230, 184, 92),
        )
        if self.art_url:
            embed.set_thumbnail(url=self.art_url)
        embed.set_footer(
            text="ASTRIX • Scores and effects are ASTRIX design values; game sources are references only."
        )
        return embed, best, score_text

    def build_embed(self):
        d = self.data
        embed, best, score_text = self._base_embed()
        if self.tab == "overview":
            role = _clean(d.get("role"), "Role pending")
            focus = d.get("focus") or ()
            strengths = " • ".join(str(x).replace("_", " ").title() for x in focus[:4]) or "Research profile pending"
            embed.add_field(name="✦ Quick Evaluation", value=f"**{score_text}**\nWeapon-fit reference; not a full combat simulation.", inline=True)
            embed.add_field(name="◈ Formation Role", value=f"**{role}**\n{_clean(d.get('weapon_class'), 'Weapon family unverified')}", inline=True)
            embed.add_field(name="◎ Build Path", value=f"**{_clean(d.get('weapon_class'), 'Pending')}**\n{strengths}", inline=False)
            embed.add_field(name="Build Snapshot", value=(
                f"**Best Weapon:** {_clean((best or {}).get('name'))}\n"
                f"**Main Focus:** {_clean(' / '.join(d.get('stat_priority') or []))}\n"
                f"**Research:** {'ASTRIX curated' if d.get('curated') else 'Indexed profile'}"
            ), inline=False)
            embed.add_field(name="Next Sections", value=(
                "⚔️ **Equipment** — weapon ranking and stat priorities\n"
                "✧ **Synergy** — team role logic and Cross-Game Bonds\n"
                "⌘ **Advanced** — rotation, skill order and score breakdown"
            ), inline=False)

        elif self.tab == "equipment":
            signature = d.get("signature")
            primary = d.get("primary")
            best_weapon = signature or primary
            if best_weapon:
                title = "Best Weapon" if signature else "Best ASTRIX Weapon Fit"
                embed.add_field(
                    name=f"⚔️ {title}",
                    value=(
                        f"**{best_weapon.get('name', 'Unknown')}**\n"
                        f"{_clean(best_weapon.get('reason'))}\n"
                        f"**P1** • {_score_label(best_weapon)}"
                    ),
                    inline=False,
                )
            else:
                embed.add_field(name="⚔️ Best Weapon", value="Weapon-family verification or compatible candidates are still pending.", inline=False)
            alternatives = d.get("alternatives") or []
            if alternatives:
                alt_lines = [
                    f"**P{index + 1} · {item.get('name', 'Unknown')}** — {_score_label(item)}\n{_clean(item.get('reason'))}"
                    for index, item in enumerate(alternatives[:5])
                ]
                embed.add_field(name="⇄ Alternative Weapons", value="\n\n".join(alt_lines), inline=False)
            else:
                embed.add_field(name="⇄ Alternative", value="No verified alternative is indexed yet.", inline=False)
            embed.add_field(
                name="🛡️ Best Set",
                value=f"**CORE** • {_clean(d.get('best_set') or d.get('equipment_set'))}\n"
                      f"{_clean(d.get('set_reason'), 'Set-level recommendations are not yet verified for this profile.')}",
                inline=False,
            )
            stats = d.get("main_stats") or d.get("main_stat_priority")
            embed.add_field(
                name="🎚️ Main Stats",
                value="\n".join(f"**P{idx + 1}** • {item}" for idx, item in enumerate(stats[:6]))
                if isinstance(stats, (list, tuple)) and stats else
                "Slot-by-slot main stats are not yet verified for this character. See ASTRIX Stat Focus below.",
                inline=False,
            )
            substats = d.get("substats") or d.get("stat_priority") or ()
            embed.add_field(
                name="☷ Substats / Stat Focus",
                value=" → ".join(str(x) for x in substats) if substats else "No verified substat priority yet.",
                inline=False,
            )
            if not d.get("main_stats") and not d.get("main_stat_priority"):
                embed.add_field(
                    name="ASTRIX Stat Focus",
                    value=" → ".join(d.get("stat_priority") or []) or "Pending",
                    inline=False,
                )

        elif self.tab == "synergy":
            role = _clean(d.get("role"), "Flexible")
            embed.add_field(
                name="★ Best Team — Role Blueprint",
                value=(
                    f"**Slot 1 · {role.upper()}** — {d.get('name', 'Character')}\n"
                    "**Slot 2 · SETUP** — apply the debuff, reaction, break or resource trigger this build needs\n"
                    "**Slot 3 · AMPLIFIER** — extend the main damage window or improve uptime\n"
                    "**Slot 4 · SUSTAIN** — keep the formation stable"
                ),
                inline=False,
            )
            reasons = d.get("team_synergy") or []
            if reasons:
                embed.add_field(name="Why This Formation Works", value="\n".join(f"• {line}" for line in reasons[:4]), inline=False)
            else:
                embed.add_field(name="Why This Formation Works", value="A character-specific pairing has not yet been curated; use the role blueprint as a starting structure.", inline=False)
            bonds = [
                bond for bond in (d.get("bonds") or [])
                if bond.get("type") in {"cross_game_candidate", "cross_game_catalog"}
            ]
            if bonds:
                lines = []
                for bond in bonds[:6]:
                    style = " • Playful" if bond.get("bond_style") == "playful" else ""
                    lines.append(
                        f"**BOND · {bond.get('name', 'Cross-Game Bond')}**{style}\n"
                        f"{bond.get('partner', 'Partner')} — {bond.get('theme', '')}\n"
                        f"_{bond.get('effect', 'Collection Bond only')}_"
                    )
                embed.add_field(name="◇ Alternative / Cross-Game Bond", value="\n\n".join(lines), inline=False)
            else:
                embed.add_field(name="◇ Alternative / Cross-Game Bond", value="No active Cross-Game Bond is recorded for this character.", inline=False)
            embed.add_field(name="Pairing Note", value="Cross-Game Bonds are collection/lore links; they are not combat buffs. ASTRIX team synergy remains a separate recommendation.", inline=False)

        else:
            embed.add_field(name="⟳ Rotation", value=_clean(d.get("combat_loop")), inline=False)
            embed.add_field(name="⬆ Skill Priority", value=_clean(d.get("skill_priority")), inline=False)
            components = (best or {}).get("components") or {}
            if components:
                labels = (("stat_fit", "STATS"), ("passive_fit", "EFFECT"), ("condition_uptime", "UPTIME"), ("role_fit", "ROLE"), ("flexibility", "FLEX"))
                embed.add_field(
                    name="⌘ Detailed Score Breakdown",
                    value="\n".join(f"**{label}** · {components.get(key, 0)}" for key, label in labels),
                    inline=True,
                )
            else:
                embed.add_field(name="⌘ Detailed Score Breakdown", value="No weapon component score is available yet.", inline=True)
            situational = d.get("situational_recommendations") or d.get("situational")
            embed.add_field(name="💡 Situational Recommendations", value=_clean(situational, _clean(d.get("equipment_affinity"))), inline=False)
            ranked = d.get("ranked_weapons") or []
            extra = [item for item in ranked if item is not best and item not in (d.get("alternatives") or [])]
            if extra:
                embed.add_field(
                    name="Extended Weapon Ranking",
                    value="\n".join(f"**#{idx + 1} {item.get('name', 'Unknown')}** · {_score_label(item)}" for idx, item in enumerate(extra[:5], start=2)),
                    inline=False,
                )
        return embed

    def _rebuild(self):
        self.clear_items()
        for idx, tab in enumerate(self.TABS):
            button = discord.ui.Button(
                label=self.LABELS[tab],
                style=discord.ButtonStyle.primary if tab == self.tab else discord.ButtonStyle.secondary,
                row=0,
            )

            async def _callback(interaction: discord.Interaction, selected=tab):
                self.tab = selected
                self._rebuild()
                await interaction.response.edit_message(embed=self.build_embed(), view=self)

            button.callback = _callback
            self.add_item(button)

    async def on_timeout(self):
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.disabled = True
