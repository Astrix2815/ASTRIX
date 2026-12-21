import asyncio
import base64
import copy
import hashlib
import json
import os
import shutil
import threading
import time
import aiohttp


class SaveCorruptError(RuntimeError):
  """A non-empty save file exists but neither it nor its .bak can be read.

  Raised instead of returning {} so a later save can never replace good (but
  momentarily unreadable) data with an empty / one-player file.
  """


class SaveConflictError(RuntimeError):
  """A stale player snapshot conflicts with a newer committed PostgreSQL row."""


class SaveDict(dict):
  """Dict returned by SaveStorage.load().

  Remembers a snapshot of what was loaded, so save() can tell which top-level
  keys (players) this caller actually changed and merge only those into the
  newest file on disk. That stops one command from overwriting another
  player's changes that were saved while it was awaiting something.
  """

  _astrix_base: dict | None = None


class SaveStorage:

  def __init__(self, save_file: str = "museum_saves.json"):
    # Railway persistent volumes are mounted separately from the source tree.
    # On the first volume-backed boot, migrate the existing source-tree save
    # (and its backup, if present) before any read can create a blank file.
    source_save_file = os.path.abspath(save_file)
    data_dir = os.getenv("ASTRIX_DATA_DIR", "").strip()
    if data_dir:
      os.makedirs(data_dir, exist_ok=True)
      persistent_save_file = os.path.join(data_dir, os.path.basename(save_file))
      persistent_backup_file = f"{persistent_save_file}.bak"
      legacy_dir = os.getenv("ASTRIX_LEGACY_DATA_DIR", "").strip()
      legacy_save_file = os.path.join(legacy_dir, os.path.basename(save_file)) if legacy_dir else ""
      legacy_backup_file = f"{legacy_save_file}.bak" if legacy_save_file else ""
      # When moving to a larger volume, copy the old volume first. Never
      # overwrite an existing destination and never remove the source volume.
      if not os.path.exists(persistent_save_file):
        for candidate in (legacy_save_file, source_save_file):
          if candidate and os.path.isfile(candidate):
            shutil.copy2(candidate, persistent_save_file)
            try:
              with open(persistent_save_file, "r", encoding="utf-8") as handle:
                copied = json.load(handle)
              if not isinstance(copied, dict):
                raise ValueError("migrated primary save is not a JSON object")
            except Exception as exc:
              raise SaveCorruptError(
                  f"Could not verify copied save from {candidate}; source was kept: {exc}"
              ) from exc
            break
      if not os.path.exists(persistent_backup_file):
        for candidate in (legacy_backup_file, f"{source_save_file}.bak"):
          if candidate and os.path.isfile(candidate):
            shutil.copy2(candidate, persistent_backup_file)
            try:
              with open(persistent_backup_file, "r", encoding="utf-8") as handle:
                copied = json.load(handle)
              if not isinstance(copied, dict):
                raise ValueError("migrated backup is not a JSON object")
            except Exception as exc:
              print(f"[Storage Migration Warning]: copied backup failed JSON verification: {type(exc).__name__}")
            break
      save_file = persistent_save_file

    self.save_file = save_file
    self.backup_file = f"{save_file}.bak"
    if data_dir:
      # Metadata-only diagnostics: never log player IDs, names or balances.
      try:
        exists = os.path.isfile(self.save_file)
        size = os.path.getsize(self.save_file) if exists else 0
        valid = False
        records = 0
        if exists and size:
          with open(self.save_file, "r", encoding="utf-8") as save_handle:
            snapshot = json.load(save_handle)
          valid = isinstance(snapshot, dict)
          records = sum(
              1 for key, value in snapshot.items()
              if str(key).isdigit() and isinstance(value, dict)
          ) if valid else 0
        print(
            f"[Storage Volume Check] mounted_dir={data_dir!r} "
            f"save_exists={exists} save_bytes={size} "
            f"valid_json={valid} player_records={records} "
            f"backup_exists={os.path.isfile(self.backup_file)}",
            flush=True,
        )
      except Exception as exc:
        print(f"[Storage Volume Check] unable to verify mounted save: {type(exc).__name__}: {exc}", flush=True)
    # The on-disk path may be absolute (for example /data/museum_saves.json),
    # but GitHub Contents API paths are repository-relative.
    self.github_save_path = os.path.basename(save_file)
    self._github_repo_private: bool | None = None
    self._github_default_branch: str | None = None
    self.github_remote_missing = False
    # Prefer the dedicated private-backup variables; retain legacy names as fallbacks.
    token_candidates = []
    for variable_name in ("GITHUB_TOKEN_data", "GITHUB_TOKEN", "astrix_save"):
      candidate = (os.getenv(variable_name) or "").strip()
      if candidate and all(candidate != token for _, token in token_candidates):
        token_candidates.append((variable_name, candidate))
    self.github_token_candidates = token_candidates
    self.github_token = token_candidates[0][1] if token_candidates else ""
    self.github_token_source = token_candidates[0][0] if token_candidates else ""
    self.github_auth_status = "not_configured" if not token_candidates else "unchecked"
    self.github_last_push_status = "never"
    self.github_last_push_sha256: str | None = None
    self.github_last_push_commit: str | None = None
    self.github_last_push_players = 0
    self.github_last_push_at: float | None = None
    self.github_repo = (
        os.getenv("GITHUB_REPO_data") or os.getenv("GITHUB_REPO", "")
    ).strip()
    # Never upload player saves into the public source repository. Use a
    # separate private repository for optional off-volume backups.
    if self.github_repo.casefold() in {
        "astrix2815/astrix",
        "chillchill1825-png/astrix",
    }:
      print(
          "[Storage Security]: GitHub save sync disabled because GITHUB_REPO "
          "points to the public ASTRIX source repository. Configure a private "
          "save repository to enable remote backups."
      )
      self.github_repo = ""
    self.github_branch = os.getenv("GITHUB_BRANCH", "main")
    try:
      self.github_debounce = max(0.0, float(os.getenv("GITHUB_SYNC_DEBOUNCE", "20")))
    except ValueError:
      self.github_debounce = 20.0
    # True when the startup pull from GitHub failed (timeout, 5xx, rate limit).
    # Pushing then could overwrite the newer remote backup with a stale local
    # file, so pushes stay off until the next restart pulls successfully.
    self.last_pull_failed = False
    self.push_blocked = False
    self.remote_conflict_detected = False
    self.remote_conflict_path: str | None = None
    self._gh_sync_task: asyncio.Task | None = None
    self._pending_serialized: str | None = None
    # Save reads are frequent and synchronous across command handlers. Cache the
    # parsed snapshot by the primary/backup file signatures, while returning an
    # isolated copy to each caller so mutations cannot leak between commands.
    self._load_cache_lock = threading.RLock()
    self._load_cache_signature = None
    self._load_cache_data: dict | None = None
    # Serialize disk writes so concurrent commands cannot race while merging saves.
    self._save_lock = asyncio.Lock()
    self.database_url = (os.getenv("DATABASE_URL") or "").strip()
    self.postgres_enabled = bool(self.database_url)
    self.postgres_ready = False
    self.postgres_error = None
    # Reuse a bounded async pool instead of opening a TCP/TLS connection on every save.
    self._postgres_pool = None
    self._postgres_pool_lock = asyncio.Lock()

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
    p.setdefault("language", "en")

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

  def _looks_complete(self, path: str) -> bool:
    """Cheap check that a JSON object file was not truncated mid-write."""
    try:
      size = os.path.getsize(path)
      if size <= 0:
        return False
      with open(path, "rb") as f:
        f.seek(max(0, size - 64))
        return f.read().rstrip().endswith(b"}")
    except OSError:
      return False
  def _quarantine(self, path: str, move: bool = False) -> str | None:
    """Keep an unreadable file as <path>.corrupt-<timestamp> (copy, or move)."""
    if not (os.path.exists(path) and os.path.getsize(path) > 0):
      return None
    dest = f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
    n = 1
    while os.path.exists(dest):
      dest = f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}-{n}"
      n += 1
    try:
      if move:
        os.replace(path, dest)
      else:
        shutil.copy2(path, dest)
    except Exception as e:
      print(f"[Storage ALERT]: could not keep a copy of corrupt {path}: {e}")
      return None
    print(f"[Storage ALERT]: {path} is unreadable; copy kept at {dest}")
    return dest

  def _write_local_atomic(self, serialized: str):
    # Only refresh the .bak from a main file that looks intact, otherwise a
    # truncated/corrupt main would overwrite the last good backup.
    if self._looks_complete(self.save_file):
      try:
        shutil.copy2(self.save_file, self.backup_file)
      except Exception as e:
        print(f"[Storage Backup Warning]: {e}")
    elif os.path.exists(self.save_file) and os.path.getsize(self.save_file) > 0:
      self._quarantine(self.save_file, move=True)

    tmp_file = f"{self.save_file}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
      f.write(serialized)
    # Serialize the atomic replace with load() so no reader can observe the
    # new primary file while still accepting the previous cached snapshot.
    with self._load_cache_lock:
      os.replace(tmp_file, self.save_file)
      # Explicit invalidation also covers same-size writes on coarse filesystems.
      self._invalidate_load_cache()

  async def pull_from_github(self) -> dict | None:
    if not (self.github_token and self.github_repo):
      return None
    url = (
        f"https://api.github.com/repos/{self.github_repo}/contents/{self.github_save_path}"
        f"?ref={self.github_branch}"
    )
    headers = {
        "Authorization": f"token {self.github_token}",
        "Accept": "application/vnd.github.v3+json",
    }
    self.last_pull_failed = False
    self.github_remote_missing = False
    try:
      timeout = aiohttp.ClientTimeout(total=12)
      async with aiohttp.ClientSession(timeout=timeout) as session:
        if not await self._github_repository_is_private(session, headers):
          print("[GitHub Pull Blocked]: save repository is missing, inaccessible, or not private.")
          # An unverified remote is not permission to push local state: the
          # remote may contain the only copy of newer player progress.
          self.last_pull_failed = True
          return None
        async with session.get(url, headers=headers) as resp:
          if resp.status == 404:
            self.github_remote_missing = True
            return None
          if resp.status != 200:
            txt = await resp.text()
            print(f"[GitHub Pull Status {resp.status}]: {txt[:200]}")
            self.last_pull_failed = True
            return None
          body = await resp.json()
          content_b64 = (body.get("content") or "").strip()
          if content_b64:
            raw_text = base64.b64decode(content_b64).decode("utf-8")
          elif int(body.get("size") or 0) > 0:
            # The contents API returns empty `content` for files over ~1 MB.
            # Ask for the raw bytes of the same file instead.
            raw_text = await self._fetch_raw_text(session, url, headers)
            if raw_text is None:
              self.last_pull_failed = True
              return None
          else:
            return None
          parsed = json.loads(raw_text)
          if isinstance(parsed, dict) and len(parsed) > 0:
            normalized = self._normalize_loaded_dict(parsed)
            serialized = json.dumps(normalized, ensure_ascii=False, indent=2)

            # A valid local save and a valid remote backup may both contain
            # newer player progress. Without a shared revision/sequence field
            # there is no safe way to choose one. Preserve both and pause
            # pushes rather than silently replacing either copy.
            try:
              local_data = await asyncio.to_thread(self._read_local_disk_only)
            except SaveCorruptError:
              local_data = {}

            if local_data:
              local_serialized = json.dumps(
                  self._normalize_loaded_dict(local_data),
                  ensure_ascii=False,
                  sort_keys=True,
                  separators=(",", ":"),
              )
              remote_canonical = json.dumps(
                  normalized,
                  ensure_ascii=False,
                  sort_keys=True,
                  separators=(",", ":"),
              )
              if local_serialized != remote_canonical:
                conflict_path = self._preserve_remote_conflict(serialized)
                if conflict_path:
                  self.remote_conflict_detected = True
                  self.remote_conflict_path = conflict_path
                  self.push_blocked = True
                  print(
                      "[ASTRIX] SAVE CONFLICT: local and private GitHub saves "
                      "differ. Local data was kept; remote copy was preserved "
                      f"at {conflict_path}. Automatic pulls/pushes are paused."
                  )
                else:
                  self.last_pull_failed = True
                  self.push_blocked = True
                  print(
                      "[ASTRIX] SAVE CONFLICT: remote copy could not be "
                      "preserved; refusing to overwrite the local save."
                  )
                return None
              # Identical snapshots: no disk rewrite is necessary.
              return normalized

            self._write_local_atomic(serialized)
            return normalized
    except Exception as e:
      print(f"[GitHub Pull Error]: {e}")
      self.last_pull_failed = True
    return None

  def _preserve_remote_conflict(self, serialized: str) -> str | None:
    """Keep a divergent remote snapshot beside the local save without replacing it."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    destination = f"{self.save_file}.remote-conflict-{stamp}"
    suffix = 1
    while os.path.exists(destination):
      destination = f"{self.save_file}.remote-conflict-{stamp}-{suffix}"
      suffix += 1
    temporary = f"{destination}.tmp"
    try:
      with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(serialized)
      os.replace(temporary, destination)
      return destination
    except Exception as exc:
      print(f"[ASTRIX] Could not preserve remote save conflict: {type(exc).__name__}: {exc}")
      try:
        if os.path.exists(temporary):
          os.remove(temporary)
      except OSError:
        pass
      return None

  async def _github_repository_is_private(self, session, headers: dict) -> bool:
    """Verify the private save repository, trying configured tokens in priority order."""
    if self._github_repo_private is True:
      headers["Authorization"] = f"token {self.github_token}"
      return True
    if self._github_repo_private is False:
      return False
    url = f"https://api.github.com/repos/{self.github_repo}"
    candidates = self.github_token_candidates or (
        [("configured", self.github_token)] if self.github_token else []
    )
    last_status = None
    try:
      for variable_name, token in candidates:
        candidate_headers = dict(headers)
        candidate_headers["Authorization"] = f"token {token}"
        async with session.get(url, headers=candidate_headers) as resp:
          last_status = resp.status
          if resp.status != 200:
            # A private repository returns 404 when a token lacks access.
            # Try the next configured token; never bypass the privacy check.
            continue
          metadata = await resp.json()
          if metadata.get("private") is not True:
            self._github_repo_private = False
            self.github_auth_status = "repository_public"
            print("[GitHub Sync Blocked]: GITHUB_REPO is public; player saves will not be uploaded.")
            return False
          self.github_token = token
          self.github_token_source = variable_name
          headers["Authorization"] = f"token {token}"
          self._github_repo_private = True
          self._github_default_branch = str(metadata.get("default_branch") or "main")
          self.github_auth_status = "verified"
          print(f"[GitHub Backup] Private save repository access verified using {variable_name}.")
          return True
      self.github_auth_status = f"token_access_unverified_http_{last_status or 'unknown'}"
      print(
          f"[GitHub Privacy Check]: private save repository access could not be verified "
          f"with {len(candidates)} configured token(s); last HTTP status={last_status}."
      )
      return False
    except Exception as e:
      self.github_auth_status = f"verification_error_{type(e).__name__}"
      print(f"[GitHub Privacy Check Error]: {type(e).__name__}: {e}")
      return False

  async def _fetch_raw_text(self, session, url: str, headers: dict) -> str | None:
    raw_headers = dict(headers)
    raw_headers["Accept"] = "application/vnd.github.raw"
    async with session.get(url, headers=raw_headers) as resp:
      if resp.status != 200:
        txt = await resp.text()
        print(f"[GitHub Raw Pull Status {resp.status}]: {txt[:200]}")
        return None
      return await resp.text()

  async def _push_once(self, serialized: str) -> bool:
    if not (self.github_token and self.github_repo):
      self.github_last_push_status = "not_configured"
      return False
    url = f"https://api.github.com/repos/{self.github_repo}/contents/{self.github_save_path}"
    headers = {
        "Authorization": f"token {self.github_token}",
        "Accept": "application/vnd.github.v3+json",
    }
    try:
      expected_snapshot = json.loads(serialized)
      if not isinstance(expected_snapshot, dict):
        raise ValueError("backup snapshot is not a JSON object")
      expected_snapshot = self._normalize_loaded_dict(expected_snapshot)
      expected_digest = self._snapshot_digest(expected_snapshot)
      player_records = sum(
          1 for key, value in expected_snapshot.items()
          if str(key).isdigit() and isinstance(value, dict)
      )
      timeout = aiohttp.ClientTimeout(total=12)
      async with aiohttp.ClientSession(timeout=timeout) as session:
        if not await self._github_repository_is_private(session, headers):
          self.github_last_push_status = "blocked_private_repository_check"
          print("[GitHub Sync Blocked]: save repository is missing, inaccessible, or not private.")
          return False
        sha = None
        params = {"ref": self.github_branch}
        async with session.get(url, headers=headers, params=params) as resp:
          if resp.status == 200:
            sha = (await resp.json()).get("sha")
          elif resp.status != 404:
            txt = await resp.text()
            self.github_last_push_status = f"read_http_{resp.status}"
            print(f"[GitHub Sync Read Status {resp.status}]: {txt[:200]}")
            return False
        encoded = base64.b64encode(serialized.encode("utf-8")).decode("utf-8")
        payload = {
            "message": f"Update {self.save_file} (auto-backup)",
            "content": encoded,
        }
        # On a newly-created empty repository there is no branch ref yet.
        # Omitting `branch` lets GitHub create the first commit on its default
        # branch. For a configured non-default branch, keep the explicit ref.
        if self.github_branch != (self._github_default_branch or "main"):
          payload["branch"] = self.github_branch
        if sha:
          payload["sha"] = sha
        async with session.put(url, headers=headers, json=payload) as put_resp:
          if put_resp.status not in (200, 201):
            txt = await put_resp.text()
            self.github_last_push_status = f"write_http_{put_resp.status}"
            print(f"[GitHub Sync Status {put_resp.status}]: {txt[:200]}")
            return False
          put_body = await put_resp.json()
          commit_sha = str((put_body.get("commit") or {}).get("sha") or "")
        # Verify the remote file after writing; a 200 from PUT alone is not proof
        # that the stored bytes are the intended snapshot.
        async with session.get(url, headers=headers, params=params) as verify_resp:
          if verify_resp.status != 200:
            self.github_last_push_status = f"verify_http_{verify_resp.status}"
            print(f"[GitHub Backup Verification] Read-after-write failed: HTTP {verify_resp.status}.")
            return False
          verify_body = await verify_resp.json()
          content_b64 = (verify_body.get("content") or "").strip()
          if content_b64:
            remote_text = base64.b64decode(content_b64).decode("utf-8")
          elif int(verify_body.get("size") or 0) > 0:
            remote_text = await self._fetch_raw_text(session, url, headers)
            if remote_text is None:
              self.github_last_push_status = "verify_raw_read_failed"
              return False
          else:
            self.github_last_push_status = "verify_empty_remote"
            print("[GitHub Backup Verification] Remote backup is unexpectedly empty after write.")
            return False
          remote_snapshot = json.loads(remote_text)
          if not isinstance(remote_snapshot, dict):
            raise ValueError("verified remote backup is not a JSON object")
          remote_digest = self._snapshot_digest(
              self._normalize_loaded_dict(remote_snapshot)
          )
          if remote_digest != expected_digest:
            self.github_last_push_status = "sha256_mismatch"
            print(
                "[GitHub Backup Verification] SHA-256 mismatch after write; "
                "the latest snapshot remains queued for retry."
            )
            return False
          self.github_remote_missing = False
          self.github_last_push_status = "verified"
          self.github_last_push_sha256 = expected_digest
          self.github_last_push_commit = commit_sha or None
          self.github_last_push_players = player_records
          self.github_last_push_at = time.time()
          print(
              "[GitHub Backup] Read-after-write verification PASSED: "
              f"repo={self.github_repo} path={self.github_save_path} "
              f"player_records={player_records} sha256={expected_digest} "
              f"commit={commit_sha or 'unknown'}."
          )
          return True
    except Exception as e:
      self.github_last_push_status = f"error_{type(e).__name__}"
      print(f"[GitHub Sync Error]: {e}")
    return False


  def _read_local_disk_only(self) -> dict:
    """Read the mounted local save without making a GitHub request."""
    unreadable = []
    for path in (self.save_file, self.backup_file):
      if not os.path.exists(path) or os.path.getsize(path) <= 0:
        continue
      try:
        with open(path, "r", encoding="utf-8") as f:
          data = json.load(f)
        if isinstance(data, dict) and data:
          return self._normalize_loaded_dict(data)
      except Exception as e:
        print(f"[GitHub Initial Backup] Local save read warning ({path}): {e}")
        unreadable.append(path)
    if unreadable:
      raise SaveCorruptError("Cannot create backup because local save data is unreadable: " + ", ".join(unreadable))
    return {}

  async def seed_github_backup_from_local(self) -> bool:
    """Create the first remote backup from the persistent local save, but only
    after GitHub confirmed that the private repository has no save file.
    """
    if not (
        self.github_remote_missing
        and not self.last_pull_failed
        and self.github_token
        and self.github_repo
    ):
      return False
    try:
      local_data = await asyncio.to_thread(self._read_local_disk_only)
      if not isinstance(local_data, dict) or not local_data:
        print(f"[ASTRIX] Initial GitHub backup skipped: no player records found at {self.save_file}.")
        return False
      print(f"[ASTRIX] Preparing initial private backup: {len(local_data)} player records from {self.save_file}.")
      normalized = self._normalize_loaded_dict(local_data)
      serialized = json.dumps(normalized, ensure_ascii=False, indent=2)
      pushed = await self._push_once(serialized)
      print(f"[ASTRIX] Initial private GitHub backup result: {pushed}.")
      return pushed
    except Exception as e:
      print(f"[GitHub Initial Backup Warning]: {e}")
      return False

  async def _wait_for_github_retry(self, attempt: int):
    await asyncio.sleep(min(2 ** attempt, 30))

  async def _drain_github_queue(self):
    attempts = 0
    try:
      while self._pending_serialized is not None and not self.push_blocked:
        # Debounce: wait so a burst of saves becomes ONE commit with the
        # newest data instead of one GitHub round-trip (and commit) per save.
        if self.github_debounce > 0:
          await asyncio.sleep(self.github_debounce)
        payload = self._pending_serialized
        self._pending_serialized = None
        pushed = await self._push_once(payload)
        if pushed:
          attempts = 0
          continue

        # Keep the newest unsent snapshot in memory. A later save replaces it
        # with an even newer full snapshot; never discard the only retry copy.
        if self._pending_serialized is None:
          self._pending_serialized = payload
        attempts += 1
        if attempts >= 3:
          print(
              "[ASTRIX] Private save backup failed after 3 attempts; "
              "latest snapshot remains queued for the next save/retry."
          )
          break
        await self._wait_for_github_retry(attempts)
    finally:
      self._gh_sync_task = None

  def _schedule_github_sync(self, serialized: str):
    if not (self.github_token and self.github_repo):
      return
    if self.push_blocked:
      return
    self._pending_serialized = serialized
    try:
      loop = asyncio.get_running_loop()
    except RuntimeError:
      return
    if self._gh_sync_task is None or self._gh_sync_task.done():
      self._gh_sync_task = loop.create_task(self._drain_github_queue())


  @staticmethod
  def _snapshot_digest(snapshot: dict) -> str:
    canonical = json.dumps(
        snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

  async def _get_postgres_pool(self):
    """Return the process-wide bounded Neon connection pool."""
    pool = self._postgres_pool
    if pool is not None and not pool.closed:
      return pool
    async with self._postgres_pool_lock:
      pool = self._postgres_pool
      if pool is None or pool.closed:
        try:
          from psycopg_pool import AsyncConnectionPool
        except ImportError:
          # Keep compatibility with minimal test adapters and degraded installs.
          # Production installs psycopg[pool] and takes the pooled path below.
          from contextlib import asynccontextmanager
          import psycopg

          class DirectConnectionPool:
            closed = False

            @asynccontextmanager
            async def connection(inner_self):
              async with await psycopg.AsyncConnection.connect(
                  self.database_url, connect_timeout=8
              ) as connection:
                yield connection

            async def close(inner_self):
              inner_self.closed = True

          pool = DirectConnectionPool()
        else:
          pool = AsyncConnectionPool(
              conninfo=self.database_url,
              min_size=1,
              max_size=8,
              timeout=8,
              kwargs={"connect_timeout": 8},
              open=False,
          )
          await pool.open(wait=True, timeout=12)
        self._postgres_pool = pool
    return pool

  async def close(self) -> None:
    """Close the PostgreSQL pool cleanly during cog shutdown."""
    pool = self._postgres_pool
    self._postgres_pool = None
    if pool is not None and not pool.closed:
      await pool.close()

  @staticmethod
  def _merge_concurrent_player_field(field: str, base, mine, remote):
    """Merge concurrent currency deltas without losing rewards or allowing overdrafts."""
    def is_number(value):
      return isinstance(value, (int, float)) and not isinstance(value, bool)

    if field == "coins":
      if not all(is_number(value) for value in (base, mine, remote)):
        return False, None
      if remote == mine and remote != base:
        return False, None
      merged = remote + (mine - base)
      return (merged >= 0), (merged if merged >= 0 else None)

    if field == "fragments" and all(isinstance(value, dict) for value in (base, mine, remote)):
      merged = copy.deepcopy(remote)
      for key in set(base) | set(mine):
        old_present = key in base
        new_present = key in mine
        remote_present = key in remote
        old_value = base.get(key, 0)
        new_value = mine.get(key, 0)
        if old_present and not new_present:
          if remote_present and remote.get(key) != old_value:
            return False, None
          merged.pop(key, None)
          continue
        if not old_present and not new_present:
          continue
        if old_present and new_present and not remote_present:
          return False, None
        if not old_present and new_present and remote_present:
          return False, None
        remote_value = remote.get(key, 0)
        if not all(is_number(value) for value in (old_value, new_value, remote_value)):
          return False, None
        if remote_value == new_value and remote_value != old_value:
          return False, None
        value = (
            remote_value + (new_value - old_value)
            if remote_value != old_value
            else new_value
        )
        if value < 0:
          return False, None
        if value == 0:
          merged.pop(key, None)
        else:
          merged[key] = value
      return True, merged

    return False, None

  @staticmethod
  def _merge_daily_progress(preferred: dict, fallback: dict) -> dict:
    """Merge the daily streak as one date-bound unit, never as three unrelated fields.

    The streak belongs to its last-claim date. A snapshot with the newer
    last_daily wins even when its streak is lower (a genuine missed-day reset);
    snapshots for the same date keep the larger streak to resist stale writes.
    """
    fields = ("last_daily", "streak", "daily_streak")

    def claim_date(record):
      try:
        from datetime import date
        raw = record.get("last_daily")
        return date.fromisoformat(str(raw)) if raw else None
      except (TypeError, ValueError):
        return None

    def streak_value(record):
      try:
        return max(0, int(record.get("streak", 0) or 0),
                   int(record.get("daily_streak", 0) or 0))
      except (TypeError, ValueError):
        return 0

    left = preferred if isinstance(preferred, dict) else {}
    right = fallback if isinstance(fallback, dict) else {}
    left_date, right_date = claim_date(left), claim_date(right)
    if left_date is None and right_date is not None:
      chosen = right
      streak = streak_value(right)
    elif right_date is None and left_date is not None:
      chosen = left
      streak = streak_value(left)
    elif left_date is not None and right_date is not None and left_date != right_date:
      chosen = left if left_date > right_date else right
      streak = streak_value(chosen)
    else:
      chosen = left
      streak = max(streak_value(left), streak_value(right))

    merged = copy.deepcopy(left)
    for field in fields:
      if field in chosen:
        merged[field] = copy.deepcopy(chosen[field])
      else:
        merged.pop(field, None)
    if left_date is not None or right_date is not None:
      merged["streak"] = streak
      merged["daily_streak"] = streak
    return merged

  @staticmethod
  def _merge_startup_snapshots(preferred: dict, fallback: dict) -> tuple[dict, int]:
    """Merge recoverable fields from two startup snapshots without guessing at conflicts.

    Dict-only keys are unioned recursively. When both snapshots contain different
    values for the same non-dict field, the currently active local snapshot wins;
    the complete original Neon snapshot is archived before this merge is committed.
    """
    conflicts = 0

    def merge_value(local_value, remote_value):
      nonlocal conflicts
      if local_value == remote_value:
        return copy.deepcopy(local_value)
      if isinstance(local_value, dict) and isinstance(remote_value, dict):
        merged = copy.deepcopy(local_value)
        for key, remote_child in remote_value.items():
          if key in merged:
            merged[key] = merge_value(merged[key], remote_child)
          else:
            merged[key] = copy.deepcopy(remote_child)
        if any(field in local_value or field in remote_value
               for field in ("last_daily", "streak", "daily_streak")):
          daily = SaveStorage._merge_daily_progress(local_value, remote_value)
          for field in ("last_daily", "streak", "daily_streak"):
            if field in daily:
              merged[field] = daily[field]
            else:
              merged.pop(field, None)
        return merged
      conflicts += 1
      return copy.deepcopy(local_value)

    if not isinstance(preferred, dict) or not isinstance(fallback, dict):
      raise ValueError("startup save snapshots must both be JSON objects")
    return merge_value(preferred, fallback), conflicts

  @staticmethod
  def _merge_startup_snapshots_by_freshness(sources: list[tuple[dict, dict, float, int]]) -> tuple[dict, int]:
    """Reconcile complete snapshots by per-record freshness.

    Each source is (snapshot, per-key timestamps, fallback timestamp, priority).
    Neon row timestamps are per player; local/.bak mtimes describe complete
    JSON snapshots. The daily progress helper still chooses the newest claim
    date as a coherent unit, even when that snapshot is otherwise older.
    """
    merged: dict = {}
    conflicts = 0
    all_keys = set()
    for snapshot, _timestamps, _fallback_timestamp, _priority in sources:
      if isinstance(snapshot, dict):
        all_keys.update(snapshot)

    for key in all_keys:
      candidates = []
      for snapshot, timestamps, fallback_timestamp, priority in sources:
        if not isinstance(snapshot, dict) or key not in snapshot:
          continue
        timestamp = fallback_timestamp
        if isinstance(timestamps, dict):
          timestamp = timestamps.get(key, timestamp)
        try:
          timestamp = float(timestamp or 0.0)
        except (TypeError, ValueError):
          timestamp = 0.0
        candidates.append((timestamp, int(priority), snapshot[key]))
      if not candidates:
        continue
      candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
      value = copy.deepcopy(candidates[0][2])
      for _timestamp, _priority, fallback_value in candidates[1:]:
        if value == fallback_value:
          continue
        if isinstance(value, dict) and isinstance(fallback_value, dict):
          pair, count = SaveStorage._merge_startup_snapshots(
              {str(key): value}, {str(key): fallback_value}
          )
          value = pair[str(key)]
          conflicts += count
        else:
          # Conflicting scalar/list values keep the freshest source.
          conflicts += 1
      merged[str(key)] = value
    return merged, conflicts

  async def initialize_postgres(self) -> bool:
    """Initialize Neon, archiving divergent snapshots before safe reconciliation.

    Neon is the active backend, so overlapping records are reconciled using
    per-player Neon updated_at timestamps against the local and .bak snapshot
    mtimes. The newest complete source wins; daily progress is merged by claim
    date. Before any active-table change,
    the complete local, Neon, GitHub-conflict and valid .bak snapshots are written
    to a separate JSONB archive in the same PostgreSQL transaction.
    """
    if not self.database_url:
      print("[ASTRIX PostgreSQL] DATABASE_URL is not configured; using JSON storage.")
      return False

    github_conflict_mode = bool(
        self.remote_conflict_detected
        and self.remote_conflict_path
        and os.path.isfile(self.remote_conflict_path)
    )
    if self.last_pull_failed or (self.remote_conflict_detected and not github_conflict_mode):
      print("[ASTRIX PostgreSQL] Migration paused: the private backup could not be verified or its conflicting snapshot is unavailable. JSON remains active.")
      return False

    try:
      import psycopg
      from psycopg.types.json import Jsonb
      pool = await self._get_postgres_pool()
      reconciliation_snapshot = None
      reconciliation_sources = []
      reconciliation_conflicts = 0
      async with pool.connection() as conn:
        async with conn.cursor() as cur:
          await cur.execute(
              "CREATE TABLE IF NOT EXISTS astrix_player_saves ("
              "record_key TEXT PRIMARY KEY, payload JSONB NOT NULL, "
              "updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
          )
          await cur.execute("SELECT pg_advisory_xact_lock(hashtext('astrix_player_saves_v1'))")
          await cur.execute("SELECT record_key, payload, updated_at FROM astrix_player_saves")
          rows = await cur.fetchall()
          database_snapshot = self._normalize_loaded_dict(
              {str(key): payload for key, payload, _updated_at in rows}
          )
          neon_updated_at = {
              str(key): (
                  float(updated_at.timestamp())
                  if hasattr(updated_at, "timestamp") else 0.0
              )
              for key, _payload, updated_at in rows
          }
          local_snapshot = await asyncio.to_thread(self._read_local_disk_only)
          local_snapshot = self._normalize_loaded_dict(local_snapshot or {})
          local_snapshot_mtime = (
              os.path.getmtime(self.save_file)
              if os.path.isfile(self.save_file) else 0.0
          )
          neon_conflict_mode = bool(
              rows and local_snapshot and local_snapshot != database_snapshot
          )
          reconcile_mode = github_conflict_mode or neon_conflict_mode

          remote_snapshot = None
          if github_conflict_mode:
            def read_remote_snapshot():
              with open(self.remote_conflict_path, "r", encoding="utf-8") as handle:
                value = json.load(handle)
              if not isinstance(value, dict) or not value:
                raise ValueError("preserved GitHub conflict is not a non-empty JSON object")
              return self._normalize_loaded_dict(value)
            remote_snapshot = await asyncio.to_thread(read_remote_snapshot)

          if reconcile_mode:
            if not isinstance(local_snapshot, dict) or not local_snapshot:
              raise RuntimeError("Railway local snapshot is empty; refusing conflict reconciliation")

            await cur.execute(
                "CREATE TABLE IF NOT EXISTS astrix_player_save_conflicts ("
                "id BIGSERIAL PRIMARY KEY, source TEXT NOT NULL, "
                "snapshot_hash TEXT NOT NULL, payload JSONB NOT NULL, "
                "archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), "
                "UNIQUE (source, snapshot_hash))"
            )
            archive_sources = [
                ("railway_local_before_reconciliation", local_snapshot),
            ]
            if database_snapshot:
              archive_sources.append(("neon_before_reconciliation", database_snapshot))
            if remote_snapshot is not None:
              archive_sources.append(("github_remote_conflict", remote_snapshot))

            # Keep a third recovery point when the local .bak is valid.
            backup_snapshot = None
            backup_snapshot_mtime = 0.0
            if os.path.isfile(self.backup_file):
              try:
                def read_local_backup():
                  with open(self.backup_file, "r", encoding="utf-8") as handle:
                    value = json.load(handle)
                  return self._normalize_loaded_dict(value) if isinstance(value, dict) and value else None
                backup_snapshot = await asyncio.to_thread(read_local_backup)
                backup_snapshot_mtime = os.path.getmtime(self.backup_file)
                if backup_snapshot:
                  archive_sources.append(("railway_local_backup_before_reconciliation", backup_snapshot))
              except Exception as backup_exc:
                print(f"[ASTRIX PostgreSQL] Existing JSON backup could not be parsed and was left untouched ({type(backup_exc).__name__}).")

            # Archive every source before replacing any active Neon row.
            for source, snapshot in archive_sources:
              await cur.execute(
                  "INSERT INTO astrix_player_save_conflicts "
                  "(source, snapshot_hash, payload) VALUES (%s, %s, %s) "
                  "ON CONFLICT (source, snapshot_hash) DO NOTHING",
                  (source, self._snapshot_digest(snapshot), Jsonb(snapshot)),
              )

            reconciliation_sources = [
                (local_snapshot, {}, local_snapshot_mtime, 2),
            ]
            if database_snapshot:
              reconciliation_sources.append(
                  (database_snapshot, neon_updated_at, 0.0, 3)
              )
            if backup_snapshot:
              reconciliation_sources.append(
                  (backup_snapshot, {}, backup_snapshot_mtime, 1)
              )
            if remote_snapshot is not None:
              # The remote conflict copy is retained as a recovery source.
              # Without its original commit timestamp, it fills missing data
              # but cannot override a timestamped local/Neon snapshot.
              reconciliation_sources.append((remote_snapshot, {}, 0.0, 0))
            reconciliation_snapshot, reconciliation_conflicts = (
                self._merge_startup_snapshots_by_freshness(reconciliation_sources)
            )

            await cur.execute("DELETE FROM astrix_player_saves")
            for key, value in reconciliation_snapshot.items():
              await cur.execute(
                  "INSERT INTO astrix_player_saves "
                  "(record_key, payload) VALUES (%s, %s)",
                  (str(key), Jsonb(value)),
              )
            reconciliation_sources = [source for source, _ in archive_sources]
            print(
                "[ASTRIX PostgreSQL] Snapshot reconciliation prepared: "
                f"archived_sources={len(reconciliation_sources)}, "
                f"merged_records={len(reconciliation_snapshot)}, "
                f"freshness_reconciled_field_conflicts={reconciliation_conflicts}. "
                "Original snapshots remain recoverable in the conflict archive."
            )
          elif rows:
            normalized = self._normalize_loaded_dict(database_snapshot)
            serialized = json.dumps(normalized, ensure_ascii=False, indent=2)
            await asyncio.to_thread(self._write_local_atomic, serialized)
            print(f"[ASTRIX PostgreSQL] Connected; restored {len(normalized)} records from Neon.")
          else:
            normalized = self._normalize_loaded_dict(local_snapshot or {})
            for key, value in normalized.items():
              await cur.execute(
                  "INSERT INTO astrix_player_saves (record_key, payload) VALUES (%s, %s) "
                  "ON CONFLICT (record_key) DO NOTHING",
                  (str(key), Jsonb(value)),
              )
            print(f"[ASTRIX PostgreSQL] Initial migration completed: {len(normalized)} records copied from JSON.")
        await conn.commit()

      if reconciliation_snapshot is not None:
        # Keep the working JSON mirror in step with the committed merged Neon
        # state. If this local write fails, the next boot safely repeats the
        # reconciliation from the still-archived snapshots.
        serialized = json.dumps(
            self._normalize_loaded_dict(reconciliation_snapshot),
            ensure_ascii=False,
            indent=2,
        )
        await asyncio.to_thread(self._write_local_atomic, serialized)

      self.postgres_ready = True
      self.postgres_error = None
      if reconcile_mode:
        # Resume backup writes only after archive + active snapshot have committed.
        self.remote_conflict_detected = False
        self.last_pull_failed = False
        self.push_blocked = False
        active_snapshot = (
            reconciliation_snapshot
            if reconciliation_snapshot is not None
            else await asyncio.to_thread(self._read_local_disk_only)
        )
        self._schedule_github_sync(
            json.dumps(active_snapshot, ensure_ascii=False, indent=2)
        )
        print(
            "[ASTRIX PostgreSQL] Reconciliation committed; Neon is active and "
            "the private GitHub backup refresh is queued."
        )
      return True
    except Exception as exc:
      self.postgres_ready = False
      self.postgres_error = type(exc).__name__
      print(f"[ASTRIX PostgreSQL] Initialization failed ({type(exc).__name__}); JSON remains active and unchanged: {exc}")
      return False

  async def _persist_postgres(self, serialized: str, base_snapshot: dict | None = None) -> dict | None:
    """Persist changed players with cross-replica locks and optimistic merging.

    Locks are scoped to a player key. If another replica has changed the same
    player's row since this command loaded it, disjoint top-level fields merge;
    overlapping edits fail closed rather than silently losing player progress.
    Returns the complete committed database snapshot for local cache refresh.
    """
    if not self.postgres_ready:
      return None
    try:
      import psycopg
      from psycopg.types.json import Jsonb
      snapshot = json.loads(serialized)
      if not isinstance(snapshot, dict):
        raise ValueError("save snapshot is not an object")
      pool = await self._get_postgres_pool()
      async with pool.connection() as conn:
        async with conn.cursor() as cur:
          changed_keys = {
              key for key in (set(base_snapshot or {}) | set(snapshot))
              if (base_snapshot is None
                  or base_snapshot.get(key) != snapshot.get(key)
                  or (key in base_snapshot) != (key in snapshot))
          }
          for key in sorted(changed_keys):
            await cur.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                ("astrix_player_saves_v1", str(key)),
            )
            await cur.execute(
                "SELECT payload FROM astrix_player_saves "
                "WHERE record_key = %s FOR UPDATE",
                (str(key),),
            )
            row = await cur.fetchone()
            remote_exists = row is not None
            remote = row[0] if remote_exists else None
            base_exists = isinstance(base_snapshot, dict) and key in base_snapshot
            mine_exists = key in snapshot
            base = base_snapshot.get(key) if base_exists else None
            mine = snapshot.get(key) if mine_exists else None

            if base_snapshot is None:
              if remote_exists and (not mine_exists or remote != mine):
                raise SaveConflictError(
                    f"player record {key} changed; reload before saving"
                )
              if not mine_exists:
                continue
              merged = mine
            elif remote_exists == base_exists and remote == base:
              merged = mine
            elif not base_exists and not remote_exists:
              merged = mine
            elif base_exists and remote_exists and mine_exists:
              if not all(isinstance(value, dict) for value in (base, mine, remote)):
                raise SaveConflictError(
                    f"player record {key} changed concurrently; reload before saving"
                )
              merged = copy.deepcopy(remote)
              missing = object()
              daily_fields = {"last_daily", "streak", "daily_streak"}
              daily_changed = any(
                  base.get(field, missing) != mine.get(field, missing)
                  for field in daily_fields
              )
              if daily_changed:
                daily = self._merge_daily_progress(mine, remote)
                for field in daily_fields:
                  if field in daily:
                    merged[field] = daily[field]
                  else:
                    merged.pop(field, None)
              for field in set(base) | set(mine):
                if daily_changed and field in daily_fields:
                  continue
                old_value = base.get(field, missing)
                new_value = mine.get(field, missing)
                if old_value == new_value:
                  continue
                remote_value = remote.get(field, missing)
                # Player normalization treats an absent fragments field as an
                # empty collection. Older Neon rows may predate that default,
                # so compare them semantically as {} instead of rejecting a
                # safe fragment delta because one snapshot omitted the field.
                if field == "fragments":
                  old_value = {} if old_value is missing else old_value
                  new_value = {} if new_value is missing else new_value
                  remote_value = {} if remote_value is missing else remote_value
                if remote_value != old_value and (
                    remote_value != new_value or field in {"coins", "fragments"}
                ):
                  mergeable, merged_value = self._merge_concurrent_player_field(
                      field, old_value, new_value, remote_value
                  )
                  if not mergeable:
                    raise SaveConflictError(
                        f"player record {key} field {field} changed concurrently"
                    )
                  merged[field] = merged_value
                  continue
                if new_value is missing:
                  merged.pop(field, None)
                else:
                  merged[field] = copy.deepcopy(new_value)
            else:
              raise SaveConflictError(
                  f"player record {key} was added or removed by another replica"
              )

            if not mine_exists:
              await cur.execute(
                  "DELETE FROM astrix_player_saves WHERE record_key = %s",
                  (str(key),),
              )
            else:
              await cur.execute(
                  "INSERT INTO astrix_player_saves "
                  "(record_key, payload, updated_at) VALUES (%s, %s, NOW()) "
                  "ON CONFLICT (record_key) DO UPDATE "
                  "SET payload = EXCLUDED.payload, updated_at = NOW()",
                  (str(key), Jsonb(merged)),
              )
          await cur.execute("SELECT record_key, payload FROM astrix_player_saves")
          rows = await cur.fetchall()
        await conn.commit()
      return {str(key): payload for key, payload in rows}
    except SaveConflictError:
      raise
    except Exception as exc:
      self.postgres_ready = False
      self.postgres_error = type(exc).__name__
      print(f"[ASTRIX PostgreSQL] Save mirror failed ({type(exc).__name__}); Neon writes are paused and local JSON/GitHub recovery remains active: {exc}")
      return None

  def _disk_signature(self) -> tuple:
    """Detect local or backup changes without parsing the complete save file."""
    signature = []
    for path in (self.save_file, self.backup_file):
      try:
        stat = os.stat(path)
        signature.append((stat.st_mtime_ns, stat.st_size))
      except OSError:
        signature.append(None)
    return tuple(signature)

  def _invalidate_load_cache(self) -> None:
    with self._load_cache_lock:
      self._load_cache_signature = None
      self._load_cache_data = None

  def load(self) -> dict:
    with self._load_cache_lock:
      signature = self._disk_signature()
      if (
          self._load_cache_data is not None
          and signature == self._load_cache_signature
      ):
        # The cached object is private and never returned directly. A caller
        # gets its own mutable copy; the cached object is the comparison baseline.
        data = copy.deepcopy(self._load_cache_data)
      else:
        data = self._read_disk()
        self._load_cache_data = copy.deepcopy(data)
        self._load_cache_signature = self._disk_signature()
      base_snapshot = self._load_cache_data

    if not data:
      return data
    snap = SaveDict(data)
    # Avoid a second full deep-copy on every read. Callers only mutate data;
    # the cached baseline is replaced after a successful merge.
    snap._astrix_base = base_snapshot
    return snap

  def load_player_context(self, uid: str, guild_id: int | None = None) -> tuple[dict, str | None]:
    """Read one player's locale settings and guild timezone without copying all saves."""
    key = str(uid)
    with self._load_cache_lock:
      signature = self._disk_signature()
      if (
          self._load_cache_data is None
          or signature != self._load_cache_signature
      ):
        data = self._read_disk()
        self._load_cache_data = copy.deepcopy(data)
        self._load_cache_signature = self._disk_signature()
      raw_player = self._load_cache_data.get(key)
      player = copy.deepcopy(self.normalize_player(raw_player if isinstance(raw_player, dict) else {}))
      guild_zones = self._load_cache_data.get("_guild_timezones", {})
      guild_timezone = (
          guild_zones.get(str(guild_id))
          if guild_id is not None and isinstance(guild_zones, dict)
          else None
      )
      return player, guild_timezone

  def load_player(self, uid: str) -> dict:
    """Return an isolated player snapshot without copying every player's save."""
    key = str(uid)
    with self._load_cache_lock:
      signature = self._disk_signature()
      if (
          self._load_cache_data is None
          or signature != self._load_cache_signature
      ):
        data = self._read_disk()
        self._load_cache_data = copy.deepcopy(data)
        self._load_cache_signature = self._disk_signature()
      player = self._load_cache_data.get(key)
      if not isinstance(player, dict):
        return {}
      return copy.deepcopy(self.normalize_player(player))

  def _read_disk(self) -> dict:
    """Return the saved data, {} only when there is genuinely nothing saved.

    A non-empty save/.bak that cannot be parsed is NOT "empty": it is kept as
    .corrupt-<timestamp> and SaveCorruptError is raised (unless GitHub can
    restore it) so the next save cannot overwrite it with a near-empty file.
    """
    unreadable: list[str] = []
    main_bad = False
    for path in (self.save_file, self.backup_file):
      if os.path.exists(path) and os.path.getsize(path) > 0:
        try:
          with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
          if isinstance(data, dict):
            if len(data) > 0:
              if main_bad:
                # Main was corrupt but the backup is fine: keep the corrupt
                # main aside (so it cannot clobber .bak on the next save).
                self._quarantine(self.save_file, move=True)
                print(f"[Storage ALERT]: restored saves from {path}.")
              return self._normalize_loaded_dict(data)
            continue  # a valid but empty object: nothing to lose
          raise ValueError("save file is not a JSON object")
        except Exception as e:
          print(f"[Storage Load Warning {path}]: {e}")
          unreadable.append(path)
          if path == self.save_file:
            main_bad = True

    if self.github_token and self.github_repo:
      try:
        asyncio.get_running_loop()
        # Đang ở trong event loop: ưu tiên gọi await pull_from_github() ở bước khởi động async.
      except RuntimeError:
        res = asyncio.run(self.pull_from_github())
        if isinstance(res, dict):
          return res
      except Exception as e:
        print(f"[Storage Sync Pull Warning]: {e}")

    if unreadable:
      kept = [self._quarantine(p) for p in unreadable]
      raise SaveCorruptError(
          "Save data exists but cannot be read ("
          + ", ".join(unreadable)
          + "); refusing to continue with an empty save. Copies: "
          + ", ".join(k for k in kept if k)
      )
    return {}

  async def save(self, data: dict):
    if not isinstance(data, dict):
      print("[Storage Save Aborted]: data is not a dict.")
      return
    # Neon is authoritative while healthy: commit there first, then refresh
    # the local JSON snapshot from the complete committed database state.
    async with self._save_lock:
      base_snapshot = copy.deepcopy(getattr(data, "_astrix_base", None))
      if self.postgres_ready:
        await asyncio.to_thread(self._merge_into_latest, data)
        await asyncio.to_thread(self._protect_unsnapshotted, data)
        serialized = json.dumps(data, ensure_ascii=False, indent=2)
        try:
          committed_snapshot = await self._persist_postgres(serialized, base_snapshot)
        except SaveConflictError as exc:
          print(
              "[ASTRIX PostgreSQL] Concurrent player update rejected safely; "
              f"no stale local snapshot was written ({exc}). Reload player data and retry."
          )
          raise
        if committed_snapshot is not None:
          serialized = json.dumps(
              self._normalize_loaded_dict(committed_snapshot),
              ensure_ascii=False,
              indent=2,
          )
          await asyncio.to_thread(self._write_local_atomic, serialized)
          data.clear()
          data.update(json.loads(serialized))
          if isinstance(data, SaveDict):
            data._astrix_base = copy.deepcopy(dict(data))
        else:
          serialized = await asyncio.to_thread(self.save_sync, data, False)
      else:
        serialized = await asyncio.to_thread(self.save_sync, data, False)
      if serialized:
        self._schedule_github_sync(serialized)

  def save_sync(self, data: dict, schedule_github: bool = True) -> str | None:
    if not isinstance(data, dict):
      print("[Storage Save Aborted]: data is not a dict.")
      return None

    self._merge_into_latest(data)
    self._protect_unsnapshotted(data)
    serialized = json.dumps(data, ensure_ascii=False, indent=2)
    self._write_local_atomic(serialized)
    if schedule_github:
      self._schedule_github_sync(serialized)
    return serialized

  def _protect_unsnapshotted(self, data: dict) -> None:
    """Never let a dict that did not come from load() shrink the save.

    Such a dict carries no snapshot, so a missing key cannot be told apart
    from "never loaded": restore those keys from disk instead of dropping them.
    An unreadable non-empty save raises SaveCorruptError (nothing is written).
    """
    if isinstance(getattr(data, "_astrix_base", None), dict):
      return
    latest = self._read_disk()  # may raise SaveCorruptError: refuse to write
    for key, theirs in latest.items():
      if key not in data:
        data[key] = theirs

  def _merge_into_latest(self, data: dict) -> None:
    """Merge this caller's changes (per top-level key) with the newest save.

    Keys the caller did not touch are refreshed from disk, keys it changed,
    added or deleted win. Falls back to a plain full write on any problem.
    """
    base = getattr(data, "_astrix_base", None)
    if not isinstance(base, dict):
      return
    try:
      latest = self._read_disk()
      if not latest:
        return  # nothing usable on disk: keep the caller's full state
      for key in list(data.keys()):
        mine = data[key]
        if key not in base or mine != base[key]:
          continue  # added or changed by this caller: it wins
        if key in latest and latest[key] != mine:
          data[key] = latest[key]  # someone else changed it meanwhile
        elif key not in latest:
          del data[key]  # someone else deleted it meanwhile
      for key, theirs in latest.items():
        if key not in data and key not in base:
          data[key] = theirs  # added by someone else meanwhile
      if isinstance(data, SaveDict):
        data._astrix_base = copy.deepcopy(dict(data))
    except SaveCorruptError as e:
      # `data` came from an earlier successful load(), so it is the complete
      # state; the unreadable file was already copied aside by _read_disk.
      print(f"[Storage ALERT]: {e}")
    except Exception as e:
      print(f"[Storage Merge Warning]: {e}")