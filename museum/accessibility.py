"""Accessible, text-first summaries for Discord clients and assistive technology.

This module deliberately uses native Discord embed text rather than rasterized
Stitch artwork. Labels always include words; color and emoji are never the sole
way to communicate status or rarity.
"""
from __future__ import annotations

import discord


def build_accessible_overview_embed(
    *,
    display_name: str,
    player: dict,
    total_entries: int,
    shard_key: str = "astral_shards",
    shard_name: str = "Astral Shards",
    daily_quests: list[dict] | None = None,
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

    if daily_quests:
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
