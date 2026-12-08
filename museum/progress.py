"""Pure-Python progression helpers: derived daily quests, collection milestones,
profile showcase. No discord imports so they can be unit-tested anywhere."""

from __future__ import annotations

SHOWCASE_MAX = 5

# (relics restored, coins, shards)
COLLECTION_MILESTONES = [
    (10, 1000, 0),
    (25, 2500, 2),
    (50, 6000, 5),
    (100, 15000, 10),
    (200, 40000, 20),
    (400, 100000, 40),
]


def snapshot_base(player: dict) -> dict:
  """Start-of-day baseline used to derive today's quest progress."""
  return {
      "museum_lv": int(player.get("museum_lv", 1)),
      "completed": list(player.get("completed", [])),
      "displayed": list(player.get("displayed", [])),
      "fragments": {k: int(v) for k, v in (player.get("fragments") or {}).items()},
  }


def derive_quest_progress(base: dict, player: dict, game_of) -> dict[str, int]:
  """Progress for quests that are measured by comparing with the day baseline.

  `game_of(name) -> str | None` maps a relic name to its game.
  """
  if not isinstance(base, dict):
    return {}
  done_now = set(player.get("completed", []))
  done_then = set(base.get("completed", []))
  new_done = done_now - done_then

  frags_then = base.get("fragments", {})
  touched = set(new_done)
  for name, cnt in (player.get("fragments") or {}).items():
    if int(cnt) > int(frags_then.get(name, 0)):
      touched.add(name)
  games = {g for g in (game_of(n) for n in touched) if g}

  shown_new = set(player.get("displayed", [])) - set(base.get("displayed", []))
  return {
      "museum_upgrade": max(0, int(player.get("museum_lv", 1)) - int(base.get("museum_lv", 1))),
      "restore_relic": len(new_done),
      "multiverse_explorer": len(games),
      "museum_collector": len(shown_new),
  }


def milestone_status(restored: int, claimed) -> list[dict]:
  claimed = set(int(c) for c in claimed or [])
  out = []
  for need, coins, shards in COLLECTION_MILESTONES:
    out.append({
        "need": need, "coins": coins, "shards": shards,
        "claimed": need in claimed,
        "ready": restored >= need and need not in claimed,
    })
  return out


def claim_milestones(player: dict, restored: int, shard_key: str) -> list[dict]:
  """Pay out every ready milestone once and record it."""
  got = []
  claimed = player.setdefault("collection_claimed", [])
  for m in milestone_status(restored, claimed):
    if m["ready"]:
      player["coins"] = int(player.get("coins", 0)) + m["coins"]
      player[shard_key] = int(player.get(shard_key, 0)) + m["shards"]
      claimed.append(m["need"])
      got.append(m)
  return got


def showcase_add(player: dict, name: str) -> str:
  """Returns '' on success or an error key: not_owned / full / duplicate."""
  if name not in set(player.get("completed", [])):
    return "not_owned"
  sc = player.setdefault("showcase", [])
  if name in sc:
    return "duplicate"
  if len(sc) >= SHOWCASE_MAX:
    return "full"
  sc.append(name)
  return ""


def showcase_clean(player: dict) -> list[str]:
  """Drop entries the player no longer owns; keep order, cap length."""
  owned = set(player.get("completed", []))
  sc = [n for n in player.get("showcase", []) if n in owned]
  player["showcase"] = sc[:SHOWCASE_MAX]
  return player["showcase"]
