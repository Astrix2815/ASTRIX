"""Collection milestone rewards, isolated from Discord and save I/O."""

COLLECTION_MILESTONES = (
    (10, 1000, 0),
    (25, 2500, 2),
    (50, 6000, 5),
    (100, 15000, 10),
    (200, 40000, 20),
    (400, 100000, 40),
)


def milestone_status(restored: int, claimed) -> list[dict]:
  """Describe every milestone without mutating player data."""
  try:
    count = max(0, int(restored))
  except (TypeError, ValueError):
    count = 0
  claimed_ids = set()
  for value in claimed or []:
    try:
      claimed_ids.add(int(value))
    except (TypeError, ValueError):
      continue
  return [
      {
          "need": need,
          "coins": coins,
          "shards": shards,
          "claimed": need in claimed_ids,
          "ready": count >= need and need not in claimed_ids,
      }
      for need, coins, shards in COLLECTION_MILESTONES
  ]


def claim_milestones(player: dict, restored: int, shard_key: str) -> list[dict]:
  """Pay every eligible milestone once; call under the existing user lock."""
  if not isinstance(player, dict) or not isinstance(shard_key, str) or not shard_key:
    return []
  claimed = player.setdefault("collection_claimed", [])
  if not isinstance(claimed, list):
    claimed = []
    player["collection_claimed"] = claimed
  rewards = []
  for milestone in milestone_status(restored, claimed):
    if not milestone["ready"]:
      continue
    player["coins"] = max(0, int(player.get("coins", 0))) + milestone["coins"]
    player[shard_key] = max(0, int(player.get(shard_key, 0))) + milestone["shards"]
    claimed.append(milestone["need"])
    rewards.append(dict(milestone))
  return rewards
