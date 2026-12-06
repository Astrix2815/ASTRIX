import asyncio
import base64
import json
import os
import shutil
import aiohttp


class SaveStorage:

  def __init__(self, save_file: str = "museum_saves.json"):
    self.save_file = save_file
    self.backup_file = f"{save_file}.bak"
    self.github_token = os.getenv("GITHUB_TOKEN") or os.getenv("astrix_save")
    self.github_repo = os.getenv("GITHUB_REPO", "")
    self.github_branch = os.getenv("GITHUB_BRANCH", "main")
    self._gh_sync_task: asyncio.Task | None = None

  def normalize_player(self, raw_player: dict | None) -> dict:
    p = dict(raw_player) if isinstance(raw_player, dict) else {}
    p.setdefault("coins", 500)
    p.setdefault("museum_lv", 1)
    p.setdefault("dig_lv", 1)
    p.setdefault("dig_start", None)
    p.setdefault("started", False)
    p.setdefault("last_daily", None)
    p.setdefault("daily_streak", 0)
    p.setdefault("last_vote", None)
    p.setdefault("fragments", {})
    p.setdefault("completed", [])
    p.setdefault("displayed", [])
    p.setdefault("team", [])  # Danh sách slug/tên nhân vật tối đa 4 slot
    p.setdefault("achievements", [])
    p.setdefault("equipped_title", None)

    stats = dict(p.get("stats") or {})
    stats.setdefault("expeditions_claimed", 0)
    stats.setdefault("gacha_pulls", 0)
    stats.setdefault("pity_epic", 0)
    p["stats"] = stats

    if not isinstance(p["team"], list):
      p["team"] = []
    p["team"] = p["team"][:4]
    return p

  def _normalize_loaded_dict(self, data: dict) -> dict:
    for key, val in list(data.items()):
      if not str(key).startswith("_") and isinstance(val, dict):
        data[key] = self.normalize_player(val)
    return data

  def _write_local_atomic(self, serialized: str):
    if os.path.exists(self.save_file) and os.path.getsize(self.save_file) > 0:
      try:
        shutil.copy2(self.save_file, self.backup_file)
      except Exception as e:
        print(f"[Storage Backup Warning]: {e}")

    tmp_file = f"{self.save_file}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
      f.write(serialized)
    os.replace(tmp_file, self.save_file)

  async def pull_from_github(self) -> dict | None:
    if not (self.github_token and self.github_repo):
      return None
    url = (
        f"https://api.github.com/repos/{self.github_repo}/contents/{self.save_file}"
        f"?ref={self.github_branch}"
    )
    headers = {
        "Authorization": f"token {self.github_token}",
        "Accept": "application/vnd.github.v3+json",
    }
    try:
      timeout = aiohttp.ClientTimeout(total=12)
      async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url, headers=headers) as resp:
          if resp.status == 404:
            return None
          if resp.status != 200:
            txt = await resp.text()
            print(f"[GitHub Pull Status {resp.status}]: {txt[:200]}")
            return None
          body = await resp.json()
          content_b64 = (body.get("content") or "").strip()
          if not content_b64:
            return None
          raw_text = base64.b64decode(content_b64).decode("utf-8")
          parsed = json.loads(raw_text)
          if isinstance(parsed, dict) and len(parsed) > 0:
            normalized = self._normalize_loaded_dict(parsed)
            serialized = json.dumps(normalized, ensure_ascii=False, indent=2)
            self._write_local_atomic(serialized)
            return normalized
    except Exception as e:
      print(f"[GitHub Pull Error]: {e}")
    return None

  async def _push_to_github(self, serialized: str):
    if not (self.github_token and self.github_repo):
      return
    url = f"https://api.github.com/repos/{self.github_repo}/contents/{self.save_file}"
    headers = {
        "Authorization": f"token {self.github_token}",
        "Accept": "application/vnd.github.v3+json",
    }
    try:
      timeout = aiohttp.ClientTimeout(total=12)
      async with aiohttp.ClientSession(timeout=timeout) as session:
        sha = None
        params = {"ref": self.github_branch}
        async with session.get(url, headers=headers, params=params) as resp:
          if resp.status == 200:
            sha = (await resp.json()).get("sha")
        encoded = base64.b64encode(serialized.encode("utf-8")).decode("utf-8")
        payload = {
            "message": "Update museum_saves.json (auto-backup)",
            "content": encoded,
            "branch": self.github_branch,
        }
        if sha:
          payload["sha"] = sha
        async with session.put(url, headers=headers, json=payload) as put_resp:
          if put_resp.status not in (200, 201):
            txt = await put_resp.text()
            print(f"[GitHub Sync Status {put_resp.status}]: {txt[:200]}")
    except Exception as e:
      print(f"[GitHub Sync Error]: {e}")

  def load(self) -> dict:
    for path in (self.save_file, self.backup_file):
      if os.path.exists(path) and os.path.getsize(path) > 0:
        try:
          with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and len(data) > 0:
              return self._normalize_loaded_dict(data)
        except Exception as e:
          print(f"[Storage Load Warning {path}]: {e}")

    if self.github_token and self.github_repo:
      try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
          fut = asyncio.run_coroutine_threadsafe(self.pull_from_github(), loop)
          res = fut.result(timeout=12)
          if isinstance(res, dict):
            return res
      except RuntimeError:
        res = asyncio.run(self.pull_from_github())
        if isinstance(res, dict):
          return res
      except Exception as e:
        print(f"[Storage Sync Pull Warning]: {e}")

    return {}

  async def save(self, data: dict):
    if not isinstance(data, dict):
      print("[Storage Save Aborted]: data is not a dict.")
      return

    serialized = json.dumps(data, ensure_ascii=False, indent=2)
    self._write_local_atomic(serialized)

    if self.github_token and self.github_repo:
      await self._push_to_github(serialized)
