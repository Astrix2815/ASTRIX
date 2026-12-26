"""Astral Arcade progression, capped resource exchange and seasonal cosmetics.

Lifetime AP is a permanent leaderboard statistic. Spendable AP is a separate
wallet. Resource exchange has one shared weekly AP budget so Dig remains the
primary source of farmable resources.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

ARCADE_GAMES = ("memory", "cipher", "expedition", "raid")
WEEKLY_RESOURCE_AP_CAP = 800

# Dig baseline at Lv.1 over 24h: ~1,078 Coins, ~0.21 expected Shards,
# ~0.30 Rough, ~0.088 Astral and ~0.012 Primordial Geodes before bonuses.
# Direct Geode exchange is priced at its existing Coin-shop equivalent; rarer
# Shards and targeted Fragments carry a premium for bypassing random Dig drops.
EXCHANGE_RATES = {
    "coins": {"ap": 10, "reward": 100, "weekly_cap": 10000},
    "fragments": {"ap": 60, "reward": 1, "weekly_cap": 6},
    "shards": {"ap": 80, "reward": 1, "weekly_cap": 3},
    "rough": {"ap": 70, "reward": 1, "weekly_cap": 6},
    "astral": {"ap": 180, "reward": 1, "weekly_cap": 3},
    "mythic_fragments": {"ap": 250, "reward": 1, "weekly_cap": 1},
}

COSMETIC_CATALOG = {
    # Profile frames — permanent visual rewards; no gameplay effects.
    "celestial_frame": {"name": "Celestial Display Frame", "kind": "frame", "value": "Celestial Display Frame", "cost": 120, "rarity": "Rare", "icon": "🖼️", "category": "Profile Frames", "description": "A refined celestial border that gives your profile a calm, gallery-like presentation.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425.png"},
    "eclipse_profile_frame": {"name": "Eclipse Profile Frame", "kind": "frame", "value": "Eclipse Profile Frame", "cost": 160, "rarity": "Epic", "icon": "🌘", "category": "Profile Frames", "description": "A shadowed eclipse frame with a dramatic, high-contrast profile identity.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (1).png"},
    "nebula_frame": {"name": "Nebula Halo Frame", "kind": "frame", "value": "Nebula Halo Frame", "cost": 220, "rarity": "Legendary", "icon": "🌌", "category": "Profile Frames", "description": "A luminous nebula halo that makes your profile stand out with a cosmic glow.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (2).png"},
    "starseer_frame": {"name": "Starseer Observatory Frame", "kind": "frame", "value": "Starseer Observatory Frame", "cost": 260, "rarity": "Legendary", "icon": "🔭", "category": "Profile Frames", "description": "An observatory-inspired frame for players who chart the farthest reaches of the Arcade.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (3).png"},
    # Badges — displayed as collection achievements, not combat bonuses.
    "astral_badge": {"name": "Astral Arcade Laureate", "kind": "badge", "value": "Astral Arcade Laureate", "cost": 90, "rarity": "Rare", "icon": "🏅", "category": "Badges", "description": "A commemorative badge recognizing your place in the Astral Arcade.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (4).png"},
    "cipher_badge": {"name": "Cipher Virtuoso", "kind": "badge", "value": "Cipher Virtuoso", "cost": 140, "rarity": "Epic", "icon": "🔐", "category": "Badges", "description": "A mark of mastery for players who excel at decoding the Arcade's hidden patterns.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (5).png"},
    "memory_badge": {"name": "Memory Constellator", "kind": "badge", "value": "Memory Constellator", "cost": 140, "rarity": "Epic", "icon": "✨", "category": "Badges", "description": "A badge for careful observers who connect clues and preserve every discovery.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (6).png"},
    "arcade_champion_badge": {"name": "Arcade Grand Champion", "kind": "badge", "value": "Arcade Grand Champion", "cost": 240, "rarity": "Legendary", "icon": "🏆", "category": "Badges", "description": "A prestigious emblem celebrating outstanding Arcade achievement.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (7).png"},
    # Player titles — cosmetic identity only.
    "starlit_title": {"name": "Astral Wayfarer", "kind": "title", "value": "Astral Wayfarer", "cost": 150, "rarity": "Epic", "icon": "✨", "category": "Player Titles", "description": "A graceful title for travelers who follow the light between distant stars.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (8).png"},
    "nebula_title": {"name": "Wanderer of the Nebula", "kind": "title", "value": "Wanderer of the Nebula", "cost": 180, "rarity": "Epic", "icon": "☄️", "category": "Player Titles", "description": "A wandering title inspired by journeys through the nebulae.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (9).png"},
    "archive_title": {"name": "Keeper of the Astral Archive", "kind": "title", "value": "Keeper of the Astral Archive", "cost": 280, "rarity": "Legendary", "icon": "📚", "category": "Player Titles", "description": "A distinguished title for keepers of knowledge across the Astral Archive.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (10).png"},
    # Seasonal cosmetics are loaned for the active four-week season only.
    "seasonal_nebula_frame": {"name": "Seasonal Nebula Frame", "kind": "frame", "value": "Seasonal Nebula Frame", "cost": 180, "rarity": "Epic", "icon": "🌌", "category": "Seasonal Cosmetics", "seasonal": True, "season_score_required": 40000, "description": "A season-limited nebula frame. It remains available only during the active season.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (2).png"},
    "seasonal_champion_badge": {"name": "Seasonal Champion Insignia", "kind": "badge", "value": "Seasonal Champion Insignia", "cost": 240, "rarity": "Legendary", "icon": "🏆", "category": "Seasonal Cosmetics", "seasonal": True, "season_score_required": 120000, "description": "A season-limited champion insignia awarded to players who reach the required season score.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (7).png"},
    "seasonal_vanguard_title": {"name": "Seasonal Vanguard", "kind": "title", "value": "Seasonal Vanguard", "cost": 300, "rarity": "Mythic", "icon": "✨", "category": "Seasonal Cosmetics", "seasonal": True, "season_score_required": 300000, "description": "A season-limited title reserved for players who reach the highest seasonal threshold.", "image": "images/AP/Gemini_Generated_Image_e643bd78fbf08425 (10).png"},
}

SEASON_MILESTONES = (
    {"id": "season_40000", "points": 40000, "kind": "title", "value": "Nebula Scout"},
    {"id": "season_120000", "points": 120000, "kind": "badge", "value": "Season Pathfinder"},
    {"id": "season_300000", "points": 300000, "kind": "title", "value": "Astral Vanguard"},
    {"id": "season_600000", "points": 600000, "kind": "badge", "value": "Season Luminary"},
)


def _safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


# Four-week seasons follow one continuous UTC calendar. Anchoring the cycle
# across ISO-year boundaries avoids a one-week "season" in 53-week ISO years.
_SEASON_EPOCH = date.fromisocalendar(2026, 1, 1)


def season_for_week(week: str) -> str:
    """Return a stable four-week season ID, including 52/53-week year boundaries."""
    try:
        year, week_number = str(week).split("-W", 1)
        week_start = date.fromisocalendar(int(year), int(week_number), 1)
    except (TypeError, ValueError):
        current = datetime.now(timezone.utc).isocalendar()
        week_start = date.fromisocalendar(current.year, current.week, 1)

    elapsed_weeks = (week_start - _SEASON_EPOCH).days // 7
    season_start = _SEASON_EPOCH + timedelta(weeks=(elapsed_weeks // 4) * 4)
    season_iso = season_start.isocalendar()
    iso_year_start = date.fromisocalendar(season_iso.year, 1, 1)
    season_number = ((season_start - iso_year_start).days // 28) + 1
    return f"{season_iso.year}-S{season_number:02d}"


def _weekly_ledger(player: dict, week: str) -> dict:
    ledger = player.get("astral_activity_exchange_week")
    if not isinstance(ledger, dict) or ledger.get("week") != str(week):
        ledger = {
            "week": str(week), "ap_spent": 0,
            "coins": 0, "fragments": 0, "shards": 0, "rough": 0, "astral": 0,
            "mythic_fragments": 0,
        }
        player["astral_activity_exchange_week"] = ledger
    ledger["ap_spent"] = min(
        WEEKLY_RESOURCE_AP_CAP,
        max(0, _safe_int(ledger.get("ap_spent", 0))),
    )
    for resource, config in EXCHANGE_RATES.items():
        ledger[resource] = min(
            int(config["weekly_cap"]),
            max(0, _safe_int(ledger.get(resource, 0))),
        )
    return ledger


def weekly_ap_remaining(player: dict, week: str) -> int:
    if not isinstance(player, dict):
        return WEEKLY_RESOURCE_AP_CAP
    ledger = _weekly_ledger(player, week)
    return max(0, WEEKLY_RESOURCE_AP_CAP - _safe_int(ledger.get("ap_spent", 0)))


def _record_transaction(player: dict, *, kind: str, item: str, amount: int,
                        ap_spent: int, week: str):
    history = player.get("astral_activity_transactions")
    if not isinstance(history, list):
        history = player["astral_activity_transactions"] = []
    history.append({
        "at": datetime.now(timezone.utc).isoformat(),
        "week": str(week),
        "kind": kind,
        "item": str(item),
        "amount": int(amount),
        "ap_spent": int(ap_spent),
    })
    del history[:-25]


def _expire_seasonal_equipment(player: dict, active_season: str) -> None:
    """Restore a player's previous permanent cosmetic when a season expires."""
    fields = {
        "frame": "astral_arcade_equipped_frame",
        "badge": "astral_arcade_primary_badge",
        "title": "equipped_title",
    }
    for kind, field in fields.items():
        season_field = f"astral_arcade_seasonal_equipped_season_{kind}"
        if player.get(season_field) == active_season:
            continue
        item_id = player.pop(f"astral_arcade_seasonal_equipped_{kind}", None)
        if not item_id:
            player.pop(season_field, None)
            continue
        item = COSMETIC_CATALOG.get(item_id, {})
        seasonal_value = item.get("value") if kind == "title" else item_id
        if player.get(field) == seasonal_value:
            previous = player.pop(f"astral_arcade_seasonal_previous_{kind}", None)
            if previous is None:
                player.pop(field, None)
            else:
                player[field] = previous
        else:
            player.pop(f"astral_arcade_seasonal_previous_{kind}", None)
        player.pop(season_field, None)


def record_arcade_result(player: dict, game: str, points: int, won: bool, season_points: int | None = None) -> list[str]:
    """Record a score, update both AP wallets, stats, achievements and season progress."""
    if not isinstance(player, dict) or game not in ARCADE_GAMES:
        return []
    points = max(0, _safe_int(points))
    player["astral_activity_points"] = max(0, _safe_int(player.get("astral_activity_points", 0))) + points
    player["astral_activity_spendable_ap"] = max(
        0, _safe_int(player.get("astral_activity_spendable_ap", 0))
    ) + points

    stats_by_game = player.setdefault("arcade_game_stats", {})
    if not isinstance(stats_by_game, dict):
        stats_by_game = player["arcade_game_stats"] = {}
    stats = stats_by_game.get(game)
    if not isinstance(stats, dict):
        stats = stats_by_game[game] = {"plays": 0, "wins": 0, "points": 0}
    stats["plays"] = max(0, _safe_int(stats.get("plays", 0))) + 1
    stats["wins"] = max(0, _safe_int(stats.get("wins", 0))) + int(bool(won))
    stats["points"] = max(0, _safe_int(stats.get("points", 0))) + points

    season_id = season_for_week(datetime.now(timezone.utc).strftime("%G-W%V"))
    _expire_seasonal_equipment(player, season_id)
    season = player.get("astral_activity_season")
    # Migrate a previously earned seasonal honor to its permanent flag before
    # any old season record can be archived and eventually pruned.
    if isinstance(season, dict) and _safe_int(season.get("points", 0)) >= 600000:
        player["astral_activity_season_champion"] = True
    if not isinstance(season, dict) or season.get("season") != season_id:
        if isinstance(season, dict) and season.get("season"):
            archive = player.get("astral_activity_seasons")
            if not isinstance(archive, dict):
                archive = player["astral_activity_seasons"] = {}
            archive[str(season["season"])] = season
            # Keep a small claim window so unclaimed rewards survive a season rollover.
            for old_id in sorted(archive)[:-4]:
                archive.pop(old_id, None)
        season = {"season": season_id, "points": 0, "claimed": []}
        player["astral_activity_season"] = season
    season["points"] = max(0, _safe_int(season.get("points", 0))) + max(0, _safe_int(points if season_points is None else season_points))
    season["ap_earned"] = max(0, _safe_int(season.get("ap_earned", 0))) + points
    if season["points"] >= 600000:
        # Store the honor separately from the short-lived season archive so it
        # survives future season rollovers and archive pruning.
        player["astral_activity_season_champion"] = True

    unlocked = player.setdefault("achievements", [])
    if not isinstance(unlocked, list):
        unlocked = player["achievements"] = []
    unlocked[:] = [item for item in unlocked if isinstance(item, str)]
    existing = set(unlocked)
    earned = set()
    for game_key in ARCADE_GAMES:
        game_stats = stats_by_game.get(game_key)
        wins = max(0, _safe_int(game_stats.get("wins", 0))) if isinstance(game_stats, dict) else 0
        if wins >= 1:
            earned.add(f"arcade_{game_key}_first")
        if wins >= 10:
            earned.add(f"arcade_{game_key}_veteran")
        if wins >= 25:
            earned.add(f"arcade_{game_key}_master")
        if wins >= 100:
            earned.add(f"arcade_{game_key}_legend")
    total_wins = sum(
        max(0, _safe_int(value.get("wins", 0)))
        for value in stats_by_game.values() if isinstance(value, dict)
    )
    if all(
        isinstance(stats_by_game.get(key), dict)
        and max(0, _safe_int(stats_by_game[key].get("wins", 0))) >= 1
        for key in ARCADE_GAMES
    ):
        earned.add("arcade_all_four")
    if total_wins >= 50:
        earned.add("arcade_50_wins")
    if total_wins >= 100:
        earned.add("arcade_100_wins")
    if total_wins >= 250:
        earned.add("arcade_250_wins")
    lifetime_ap = _safe_int(player["astral_activity_points"])
    if lifetime_ap >= 1000:
        earned.add("arcade_1000_ap")
    if lifetime_ap >= 10000:
        earned.add("arcade_10000_ap")
    if lifetime_ap >= 25000:
        earned.add("arcade_25000_ap")
    newly = sorted(earned - existing)
    player["achievements"] = list(dict.fromkeys([*unlocked, *newly]))
    return newly


def exchange_ap(player: dict, resource: str, amount: int, week: str,
                shard_key: str = "astral_shards", target: str | None = None,
                fragment_required: int = 9999) -> dict:
    """Exchange spendable AP under both per-resource and shared weekly limits."""
    if not isinstance(player, dict) or resource not in EXCHANGE_RATES:
        return {"ok": False, "reason": "invalid_resource"}
    if resource == "fragments" and not str(target or "").strip():
        return {"ok": False, "reason": "target_required"}
    amount = max(1, min(100, _safe_int(amount, 1)))
    config = EXCHANGE_RATES[resource]
    ledger = _weekly_ledger(player, week)
    used = max(0, _safe_int(ledger.get(resource, 0)))
    balance = max(0, _safe_int(player.get("astral_activity_spendable_ap", 0)))
    ap_remaining = max(0, WEEKLY_RESOURCE_AP_CAP - _safe_int(ledger.get("ap_spent", 0)))
    completed_items = player.get("completed")
    if not isinstance(completed_items, list):
        completed_items = player["completed"] = []
    current_fragments = 0
    fragments_store = player.get("fragments")
    if resource == "fragments":
        if target in completed_items:
            return {"ok": False, "reason": "already_owned"}
        current_fragments = max(
            0, _safe_int(fragments_store.get(target, 0))
        ) if isinstance(fragments_store, dict) else 0
        fragment_required = max(1, _safe_int(fragment_required, 9999))
        if current_fragments >= fragment_required:
            return {"ok": False, "reason": "fragment_complete"}
    resource_remaining = max(
        0, int(config["weekly_cap"]) - used
    ) // int(config["reward"])
    fragment_remaining = (
        max(0, fragment_required - current_fragments) // int(config["reward"])
        if resource == "fragments" else amount
    )
    allowed = min(
        amount,
        resource_remaining,
        ap_remaining // int(config["ap"]),
        balance // int(config["ap"]),
        fragment_remaining,
    )
    if allowed <= 0:
        if balance < int(config["ap"]):
            return {"ok": False, "reason": "insufficient_ap", "balance": balance,
                    "cost": int(config["ap"]), "used": used, "cap": int(config["weekly_cap"])}
        if ap_remaining < int(config["ap"]):
            return {"ok": False, "reason": "weekly_ap_cap",
                    "used_ap": _safe_int(ledger.get("ap_spent", 0)),
                    "cap_ap": WEEKLY_RESOURCE_AP_CAP}
        return {"ok": False, "reason": "weekly_cap", "used": used,
                "cap": int(config["weekly_cap"])}

    cost = allowed * int(config["ap"])
    reward = allowed * int(config["reward"])
    player["astral_activity_spendable_ap"] = balance - cost
    ledger["ap_spent"] = _safe_int(ledger.get("ap_spent", 0)) + cost
    ledger[resource] = used + reward
    completed = False
    if resource == "coins":
        player["coins"] = max(0, _safe_int(player.get("coins", 0))) + reward
    elif resource == "shards":
        player[shard_key] = max(0, _safe_int(player.get(shard_key, 0))) + reward
    elif resource in {"rough", "astral"}:
        stones = player.setdefault("stones", {})
        if not isinstance(stones, dict):
            stones = player["stones"] = {}
        stones[resource] = max(0, _safe_int(stones.get(resource, 0))) + reward
    elif resource == "mythic_fragments":
        player["mythic_fragments"] = max(0, _safe_int(player.get("mythic_fragments", 0))) + reward
    else:
        fragments = player.setdefault("fragments", {})
        if not isinstance(fragments, dict):
            fragments = player["fragments"] = {}
        current = current_fragments + reward
        required = fragment_required
        if current >= required:
            fragments.pop(target, None)
            if target not in completed_items:
                completed_items.append(target)
            completed = True
        else:
            fragments[target] = current
    _record_transaction(
        player, kind="resource", item=(f"{target} fragment" if resource == "fragments" else resource),
        amount=reward, ap_spent=cost, week=week,
    )
    return {
        "ok": True, "resource": resource, "amount": allowed, "cost": cost,
        "reward": reward, "balance": balance - cost, "used": used + reward,
        "cap": int(config["weekly_cap"]), "weekly_ap_spent": ledger["ap_spent"],
        "weekly_ap_remaining": max(0, WEEKLY_RESOURCE_AP_CAP - ledger["ap_spent"]),
        "target": target, "completed": completed,
    }


def purchase_cosmetic(player: dict, item_id: str, week: str) -> dict:
    """Purchase a permanent cosmetic with spendable AP; resource cap is separate."""
    if not isinstance(player, dict) or item_id not in COSMETIC_CATALOG:
        return {"ok": False, "reason": "invalid_cosmetic"}
    item = COSMETIC_CATALOG[item_id]
    cost = int(item["cost"])
    if item.get("seasonal"):
        season_id = season_for_week(str(week))
        _expire_seasonal_equipment(player, season_id)
        season_record = player.get("astral_activity_season")
        score = (
            max(0, _safe_int(season_record.get("points", 0)))
            if isinstance(season_record, dict) and season_record.get("season") == season_id
            else 0
        )
        required_score = max(0, _safe_int(item.get("season_score_required", 0)))
        if score < required_score:
            return {"ok": False, "reason": "season_rank_required",
                    "score": score, "required": required_score}
    balance = max(0, _safe_int(player.get("astral_activity_spendable_ap", 0)))
    if balance < cost:
        return {"ok": False, "reason": "insufficient_ap", "balance": balance, "cost": cost}
    if item.get("seasonal"):
        season_id = season_for_week(str(week))
        seasonal = player.get("astral_arcade_seasonal_cosmetics")
        if not isinstance(seasonal, dict):
            seasonal = player["astral_arcade_seasonal_cosmetics"] = {}
        owned_this_season = seasonal.setdefault(season_id, [])
        if item_id in owned_this_season:
            return {"ok": False, "reason": "already_owned"}
        owned_this_season.append(item_id)
        player.pop(f"astral_arcade_seasonal_equipped_{item['kind']}", None)
    elif item["kind"] == "item":
        owned = player.get("owned_items")
        if not isinstance(owned, list):
            owned = player["owned_items"] = []
        if item_id in owned:
            return {"ok": False, "reason": "already_owned"}
        owned.append(item_id)
        toggles = player.get("item_toggles")
        if not isinstance(toggles, dict):
            toggles = player["item_toggles"] = {}
        toggles[item_id] = True
    elif item["kind"] == "frame":
        frames = player.get("astral_arcade_frames")
        if not isinstance(frames, list):
            frames = player["astral_arcade_frames"] = []
        legacy_items = player.get("owned_items") if isinstance(player.get("owned_items"), list) else []
        if item["value"] in frames or item_id in legacy_items:
            if item["value"] not in frames:
                frames.append(item["value"])
            return {"ok": False, "reason": "already_owned"}
        frames.append(item["value"])
    elif item["kind"] == "badge":
        badges = player.get("astral_arcade_badges")
        if not isinstance(badges, list):
            badges = player["astral_arcade_badges"] = []
        if item["value"] in badges:
            return {"ok": False, "reason": "already_owned"}
        badges.append(item["value"])
    elif item["kind"] == "title":
        titles = player.get("astral_arcade_titles")
        if not isinstance(titles, list):
            titles = player["astral_arcade_titles"] = []
        if item["value"] in titles:
            return {"ok": False, "reason": "already_owned"}
        titles.append(item["value"])
    player["astral_activity_spendable_ap"] = balance - cost
    _record_transaction(player, kind="cosmetic", item=item_id, amount=1, ap_spent=cost, week=week)
    return {"ok": True, "item": item_id, "name": item["name"], "cost": cost,
            "balance": balance - cost}


def equip_cosmetic(player: dict, item_id: str) -> dict:
    """Equip an owned frame, primary badge or cosmetic title."""
    if not isinstance(player, dict) or item_id not in COSMETIC_CATALOG:
        return {"ok": False, "reason": "invalid_cosmetic"}
    item = COSMETIC_CATALOG[item_id]
    kind = item["kind"]
    if item.get("seasonal"):
        current_season = season_for_week(datetime.now(timezone.utc).strftime("%G-W%V"))
        _expire_seasonal_equipment(player, current_season)
        seasonal = player.get("astral_arcade_seasonal_cosmetics")
        owned = isinstance(seasonal, dict) and item_id in (seasonal.get(current_season) or [])
        if not owned:
            return {"ok": False, "reason": "not_owned"}
        fields = {
            "frame": "astral_arcade_equipped_frame",
            "badge": "astral_arcade_primary_badge",
            "title": "equipped_title",
        }
        standard_field = fields[kind]
        season_field = f"astral_arcade_seasonal_equipped_season_{kind}"
        if player.get(season_field) != current_season:
            player[f"astral_arcade_seasonal_previous_{kind}"] = player.get(standard_field)
            player[season_field] = current_season
        player[f"astral_arcade_seasonal_equipped_{kind}"] = item_id
        player[standard_field] = item["value"] if kind == "title" else item_id
        return {"ok": True, "kind": kind, "item": item_id, "name": item["name"]}
    player.pop(f"astral_arcade_seasonal_equipped_{kind}", None)
    player.pop(f"astral_arcade_seasonal_equipped_season_{kind}", None)
    player.pop(f"astral_arcade_seasonal_previous_{kind}", None)
    if kind == "frame":
        owned = item["value"] in (player.get("astral_arcade_frames") or []) or item_id in (player.get("owned_items") or [])
        if not owned:
            return {"ok": False, "reason": "not_owned"}
        player["astral_arcade_equipped_frame"] = item_id
        return {"ok": True, "kind": kind, "item": item_id, "name": item["name"]}
    if kind == "badge":
        if item["value"] not in (player.get("astral_arcade_badges") or []):
            return {"ok": False, "reason": "not_owned"}
        player["astral_arcade_primary_badge"] = item_id
        return {"ok": True, "kind": kind, "item": item_id, "name": item["name"]}
    if kind == "title":
        if item["value"] not in (player.get("astral_arcade_titles") or []):
            return {"ok": False, "reason": "not_owned"}
        player["equipped_title"] = item["value"]
        return {"ok": True, "kind": kind, "item": item_id, "name": item["name"]}
    return {"ok": False, "reason": "unsupported_kind"}


def unequip_cosmetic(player: dict, kind: str) -> dict:
    """Remove the currently equipped cosmetic of a supported kind."""
    if not isinstance(player, dict):
        return {"ok": False, "reason": "invalid_player"}
    kind = str(kind or "").strip().lower()
    seasonal_field = f"astral_arcade_seasonal_equipped_{kind}"
    seasonal_item_id = player.pop(seasonal_field, None)
    player.pop(f"astral_arcade_seasonal_equipped_season_{kind}", None)
    previous = player.pop(f"astral_arcade_seasonal_previous_{kind}", None)
    fields = {"frame": "astral_arcade_equipped_frame", "badge": "astral_arcade_primary_badge"}
    if kind == "title":
        if seasonal_item_id:
            seasonal_value = COSMETIC_CATALOG.get(seasonal_item_id, {}).get("value")
            if player.get("equipped_title") == seasonal_value:
                player["equipped_title"] = previous
        else:
            player["equipped_title"] = None
        return {"ok": True, "kind": "title"}
    field = fields.get(kind)
    if not field:
        return {"ok": False, "reason": "invalid_kind"}
    player.pop(field, None)
    return {"ok": True, "kind": kind}


def claim_season_rewards(player: dict, season_id: str | None = None) -> list[dict]:
    """Grant reached milestones once, including unclaimed rewards from recent seasons."""
    if not isinstance(player, dict):
        return []
    current = player.get("astral_activity_season")
    archive = player.get("astral_activity_seasons")
    if not isinstance(archive, dict):
        archive = player["astral_activity_seasons"] = {}

    candidates = []
    if season_id is not None:
        if isinstance(current, dict) and current.get("season") == str(season_id):
            candidates.append(current)
        elif isinstance(archive.get(str(season_id)), dict):
            candidates.append(archive[str(season_id)])
        else:
            return []
    else:
        candidates.extend(value for value in archive.values() if isinstance(value, dict))
        if isinstance(current, dict):
            candidates.append(current)

    newly = []
    for season in candidates:
        claimed = season.get("claimed")
        if not isinstance(claimed, list):
            claimed = season["claimed"] = []
        points = max(0, _safe_int(season.get("points", 0)))
        for milestone in SEASON_MILESTONES:
            if points < milestone["points"] or milestone["id"] in claimed:
                continue
            if milestone["points"] >= 600000:
                player["astral_activity_season_champion"] = True
            if milestone["kind"] == "title":
                titles = player.get("astral_arcade_titles")
                if not isinstance(titles, list):
                    titles = player["astral_arcade_titles"] = []
                if milestone["value"] not in titles:
                    titles.append(milestone["value"])
            else:
                badges = player.get("astral_arcade_badges")
                if not isinstance(badges, list):
                    badges = player["astral_arcade_badges"] = []
                if milestone["value"] not in badges:
                    badges.append(milestone["value"])
            claimed.append(milestone["id"])
            reward = dict(milestone)
            reward["season"] = str(season.get("season") or "")
            newly.append(reward)
    return newly
