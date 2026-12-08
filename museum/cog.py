    view = CuratorProfileView(
        self, requester_id=ctx.author.id, target_user=target,
        overview_embed=embed, entries=showcase_entries, player=player,
    )
    overview_image = view._render_profile_dashboard()
    view.overview_image = overview_image
    embed.set_image(url="attachment://astrix_profile_dashboard.png")

          "rarity": info.get("rarity") or ent.get("rarity") or "Common",
          "subtitle": ent.get("subtitle") or f"{game} {section}",
          "lore": ent.get("lore") or f"{section}: {name}.",
          "local_image": info.get("local_image") or ent.get("local_image"),
          "image_url": info.get("image_url") or ent.get("image_url"),
          "is_unlocked": slug in owned_norm,
      })

    if callable(UnlockedCollectionView):
      view = UnlockedCollectionView(
          self,
          requester_id=ctx.author.id,
          target_user=target,
          entries=unlocked_entries,
          unlocked_chars=unlocked_chars,
          unlocked_arms=unlocked_arms,
          fragments=player.get("fragments") or {},
      )
      emb, fls = view.build_payload()
      return await ctx.send(embed=emb, files=fls, view=view)

    embed = discord.Embed(
        title=f"🔓 {target.display_name}'s Unlocked & Shard Progress",
        description=(
            f"🧙 Unlocked Characters: **{len(unlocked_chars)}** •"
            f" ⚔️ Unlocked Weapons: **{len(unlocked_arms)}**"
        ),
        color=discord.Color.blurple(),
    )
    char_lines = [f"✅ **{c}**" for c in unlocked_chars[:25]]
    if len(unlocked_chars) > 25:
      char_lines.append(f"*...and {len(unlocked_chars) - 25} more*")
    safe_add_fields(
        embed, f"🧙 Unlocked Characters ({len(unlocked_chars)})", char_lines
    )

    arm_lines = [f"✅ **{w}**" for w in unlocked_arms[:25]]
    if len(unlocked_arms) > 25:
      arm_lines.append(f"*...and {len(unlocked_arms) - 25} more*")
    safe_add_fields(
        embed, f"⚔️ Unlocked Weapons / Armaments ({len(unlocked_arms)})", arm_lines
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="quest",
      aliases=["q", "quests", "dq"],
      description="View & claim quick Daily Quests",
  )
  async def quest_cmd(self, ctx: commands.Context, action: str = ""):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    player["started"] = True
    dq = self._ensure_daily_quests(player)
    progress = dq["progress"]
    claimed = set(dq["claimed"])
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")

    claim_mode = action.strip().lower() in ("claim", "all", "collect")
    newly_claimed = []

    if claim_mode:
      for q in DAILY_QUESTS:
        qid = q["id"]
        cur = int(progress.get(qid, 0))
        tgt = int(q.get("target", 1))
        if cur >= tgt and qid not in claimed:
          claimed.add(qid)
          c_rew = int(q.get("reward_coins", 0))
          s_rew = int(q.get("reward_shards", 0))
          player["coins"] = int(player.get("coins", 0)) + c_rew
          player[shard_k] = int(player.get(shard_k, 0)) + s_rew
          newly_claimed.append(
              f"✅ **{q['name']}** (+{c_rew:,} Coins, +{s_rew}"
              f" {shard_emoji} {shard_name})"
          )
      dq["claimed"] = list(claimed)
      if newly_claimed:
        self._evaluate_achievements(player)
        await self._save_data(data)

    lines = []
    for q in DAILY_QUESTS:
      qid = q["id"]
      cur = min(int(progress.get(qid, 0)), int(q.get("target", 1)))
      tgt = int(q.get("target", 1))
      if qid in claimed:
        badge = "✅ Claimed"
      elif cur >= tgt:
        badge = "🎁 Ready (`a q claim`)"
      else:
        badge = f"`{cur}/{tgt}`"
      lines.append(
          f"• **{q['name']}** {badge} — {q['desc']}\n"
          f"  └ Reward: **+{q.get('reward_coins', 0):,} Coins** &"
          f" **+{q.get('reward_shards', 0)}** {shard_emoji} {shard_name}"
      )

    embed = discord.Embed(
        title=f"📋 Daily Quests ({dq['date']})",
        description=(
            "Quick tasks synced automatically with your play. Use `a q claim`"
            " to collect completed rewards."
            + ("\n" + "\n".join(newly_claimed) if newly_claimed else "")
        ),
        color=discord.Color.teal(),
    )
    safe_add_fields(embed, "Today's Tasks", lines)
    await ctx.send(embed=embed)

  @commands.command(name="admin_unlock_all", hidden=True)
  @commands.is_owner()
  async def admin_unlock_all_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    summary = await self.grant_full_unlock(str(target.id))
    await ctx.send(f"Target: {target.mention}\n{summary}", delete_after=15)

  @commands.command(name="admin_event", hidden=True)
  @commands.is_owner()
  async def admin_event_cmd(
      self,
      ctx: commands.Context,
      multiplier: float = 2.0,
      hours: float = 24.0,
      *,
      name: str = "Multiverse Fever",
  ):
    msg = await self.set_global_event(multiplier, hours, name)
    await ctx.send(msg)

  # ------------------------------------------------------------------
  # Admin helpers (dùng chung cho lệnh admin_* và Owner Panel)
  # ------------------------------------------------------------------
  @staticmethod
  def _admin_parse_amount(token: str) -> int | None:
    m = re.fullmatch(r"([+-]?\d[\d,_]*)([kKmMbB]?)", (token or "").strip())
    if not m:
      return None
    try:
      base = int(m.group(1).replace(",", "").replace("_", ""))
    except ValueError:
      return None
    mult = {"": 1, "k": 1_000, "m": 1_000_000, "b": 1_000_000_000}
    return base * mult[m.group(2).lower()]

  def _admin_split_amount_name(self, raw: str) -> tuple[int | None, str]:
    tokens = (raw or "").split()
    if not tokens:
      return None, ""
    amt = self._admin_parse_amount(tokens[0])
    if amt is not None:
      return amt, " ".join(tokens[1:]).strip()
    amt = self._admin_parse_amount(tokens[-1])
    if amt is not None:
      return amt, " ".join(tokens[:-1]).strip()
    return None, " ".join(tokens)

  def _admin_resolve_target(self, name: str) -> tuple[str, str, str] | None:
    """Trả về (kind, key, display) với kind: coins/shards/geode/shop/entry."""
    slug = _norm_slug(name)
    if not slug:
      return None
    if slug in ("coin", "coins"):
      return "coins", "coins", "Coins"
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")
    if slug in {
        "shard",
        "shards",
        "astralshard",
        "astralshards",
        _norm_slug(shard_name),
    }:
      return "shards", self._shard_key(), shard_name
    for key, st in GEODE_STONES.items():
      if slug in {key, f"{key}geode", f"{key}geodestone", _norm_slug(st["name"])}:
        return "geode", key, st["name"]
    for key, it in SHOP_ITEMS.items():
      if slug in {_norm_slug(key), _norm_slug(it["name"])}:
        return "shop", key, it["name"]
    match, _ = self._find_pool_entry(name)
    if match:
      return "entry", match, match
    return None

  def _admin_apply_give(
      self, player: dict, kind: str, key: str, display: str, amount: int
  ) -> str:
    if kind == "coins":
      player["coins"] = int(player.get("coins", 0)) + amount
      return f"**+{amount:,} Coins** (now {player['coins']:,})"
    if kind == "shards":
      player[key] = int(player.get(key, 0)) + amount
      emoji = SHARD_CURRENCY.get("emoji", "💠")
      return f"**+{amount:,} {emoji} {display}** (now {player[key]:,})"
    if kind == "geode":
      stones = player.setdefault("stones", {})
      stones[key] = int(stones.get(key, 0)) + amount
      emoji = GEODE_STONES[key].get("emoji", "🪨")
      return f"**+{amount:,} {emoji} {display}** (now {stones[key]:,})"
    if kind == "shop":
      it = SHOP_ITEMS[key]
      if it.get("consumable"):
        cons = player.setdefault("consumables", {})
        cons[key] = int(cons.get(key, 0)) + amount
        return f"**+{amount:,}x {display}** (now {cons[key]:,})"
      owned = player.setdefault("owned_items", [])
      if key in owned:
        return f"*already owns {display}*"
      owned.append(key)
      if it.get("toggleable"):
        player.setdefault("item_toggles", {})[key] = True
      if key == "auto_curate":
        self._auto_curate_displays(player)
      return f"**{display}** (pass unlocked)"
    # kind == "entry": character / armament / relic
    if self._is_completed_item(player, display):
      return f"*already owns {display}*"
    frags = player.setdefault("fragments", {})
    cur = int(frags.get(display, 0)) + amount
    if cur >= 3:
      frags.pop(display, None)
      player.setdefault("completed", []).append(display)
      self._auto_curate_displays(player)
      return f"**{display}** (3/3 — fully unlocked)"
    frags[display] = cur
    return f"**+{amount} fragment(s) of {display}** ({cur}/3)"

  def _admin_apply_take(
      self, player: dict, kind: str, key: str, display: str, amount: int
  ) -> str:
    if kind == "coins":
      removed = min(amount, max(0, int(player.get("coins", 0))))
      player["coins"] = int(player.get("coins", 0)) - removed
      return f"**-{removed:,} Coins** (now {player['coins']:,})"
    if kind == "shards":
      cur = max(0, int(player.get(key, 0)))
      removed = min(amount, cur)
      player[key] = cur - removed
      return f"**-{removed:,} {display}** (now {player[key]:,})"
    if kind == "geode":
      stones = player.setdefault("stones", {})
      cur = max(0, int(stones.get(key, 0)))
      removed = min(amount, cur)
      stones[key] = cur - removed
      return f"**-{removed:,} {display}** (now {stones[key]:,})"
    if kind == "shop":
      if SHOP_ITEMS[key].get("consumable"):
        cons = player.setdefault("consumables", {})
        cur = max(0, int(cons.get(key, 0)))
        removed = min(amount, cur)
        cons[key] = cur - removed
        return f"**-{removed:,}x {display}** (now {cons[key]:,})"
      owned = player.setdefault("owned_items", [])
      if key not in owned:
        return f"*does not own {display}*"
      owned.remove(key)
      player.setdefault("item_toggles", {}).pop(key, None)
      return f"**{display}** (pass revoked)"
    # entry: thu hồi hoàn toàn
    target = _norm_slug(display)
    had = self._is_completed_item(player, display) or display in (
        player.get("fragments") or {}
    )
    player["completed"] = [
        x
        for x in (player.get("completed") or [])
        if not (isinstance(x, str) and _norm_slug(x) == target)
    ]
    player["displayed"] = [
        x
        for x in (player.get("displayed") or [])
        if not (isinstance(x, str) and _norm_slug(x) == target)
    ]
    player["team"] = [
        x
        for x in (player.get("team") or [])
        if not (isinstance(x, str) and _norm_slug(x) == target)
    ]
    (player.get("fragments") or {}).pop(display, None)
    eq = player.get("equipped_armaments") or {}
    for k in list(eq.keys()):
      if _norm_slug(str(k)) == target or _norm_slug(str(eq[k])) == target:
        del eq[k]
    return f"**{display}** (revoked)" if had else f"*did not own {display}*"

  async def admin_reset_cooldowns(self, uid: str) -> str:
    data = self._load_saves()
    player = self._get_player(uid, data)
    player["last_daily"] = None
    player["last_vote"] = None
    data.pop("_fissure_cooldown_until", None)
    await self._save_data(data)
    return (
        "⏱️ Reset `a daily`, `a vote` and the server-wide Fissure Beacon"
        " cooldown."
    )

  def admin_make_backup_file(self) -> "discord.File | None":
    path = self.storage.save_file
    if not os.path.isfile(path):
      return None
    with open(path, "rb") as f:
      buf = io.BytesIO(f.read())
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return discord.File(buf, filename=f"museum_saves_{stamp}.json")

  # ------------------------------------------------------------------
  # Admin commands
  # ------------------------------------------------------------------
  @commands.command(name="admin_give", hidden=True)
  @commands.is_owner()
  async def admin_give_cmd(
      self, ctx: commands.Context, user: discord.Member, *, args: str = ""
  ):
    amount, name = self._admin_split_amount_name(args)
    if amount is None or not name:
      return await ctx.send(
          "❌ Usage: `a admin_give @user <amount> <name>`\n"
          "Name = `coins`, `astral shards`, `rough`/`astral`/`primordial`, a"
          " shop item, or a character/armament (amount = fragments, `3` ="
          " full unlock). Amount accepts `50k` / `5m`.",
          delete_after=25,
      )
    if amount <= 0:
      return await ctx.send(
          "❌ Amount must be positive. Use `a admin_take` to remove things.",
          delete_after=15,
      )
    amount = min(amount, 1_000_000_000_000)

    self._sync_character_registry()
    target = self._admin_resolve_target(name)
    if not target:
      return await ctx.send(
          f"❌ Unknown name `{name}`. Try `coins`, `astral shards`, `rough`,"
          " `astral`, `primordial`, a shop item id, or a character/armament"
          " name.",
          delete_after=15,
      )
    kind, key, display = target

    data = self._load_saves()
    player = self._get_player(str(user.id), data)
    player["started"] = True
    summary = self._admin_apply_give(player, kind, key, display, amount)
    self._evaluate_achievements(player)
    await self._save_data(data)
    await ctx.send(
        f"✅ Gave {summary} to {user.mention}.",
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_take", hidden=True)
  @commands.is_owner()
  async def admin_take_cmd(
      self, ctx: commands.Context, user: discord.Member, *, args: str = ""
  ):
    amount, name = self._admin_split_amount_name(args)
    if not name:
      return await ctx.send(
          "❌ Usage: `a admin_take @user <amount> <name>` (amount is ignored"
          " for passes and characters/armaments, which are revoked).",
          delete_after=20,
      )
    self._sync_character_registry()
    target = self._admin_resolve_target(name)
    if not target:
      return await ctx.send(f"❌ Unknown name `{name}`.", delete_after=15)
    kind, key, display = target
    if amount is None:
      amount = 1
    if amount <= 0:
      return await ctx.send("❌ Amount must be positive.", delete_after=15)
    amount = min(amount, 1_000_000_000_000)

    data = self._load_saves()
    player = self._get_player(str(user.id), data)
    summary = self._admin_apply_take(player, kind, key, display, amount)
    await self._save_data(data)
    await ctx.send(
        f"🧹 Took {summary} from {user.mention}.",
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_set", hidden=True)
  @commands.is_owner()
  async def admin_set_cmd(
      self,
      ctx: commands.Context,
      user: discord.Member,
      field: str = "",
      value: str = "",
  ):
    shard_k = self._shard_key()
    fields: dict[str, tuple[str, str]] = {
        "coins": ("coins", "Coins"),
        "coin": ("coins", "Coins"),
        "shards": (shard_k, "Astral Shards"),
        "shard": (shard_k, "Astral Shards"),
        "museum_lv": ("museum_lv", "Museum Lv"),
        "museum": ("museum_lv", "Museum Lv"),
        "dig_lv": ("dig_lv", "Dig Lv"),
        "dig": ("dig_lv", "Dig Lv"),
        "streak": ("daily_streak", "Daily Streak"),
        "rough": ("stones:rough", "Rough Geodes"),
        "astral": ("stones:astral", "Astral Geodes"),
        "primordial": ("stones:primordial", "Primordial Cores"),
    }
    f_key = (field or "").strip().lower().replace(" ", "_")
    val = self._admin_parse_amount(value)
    if f_key not in fields or val is None or val < 0:
      return await ctx.send(
          "❌ Usage: `a admin_set @user <field> <value>`\nFields: "
          + ", ".join(f"`{k}`" for k in (
              "coins", "shards", "rough", "astral", "primordial",
              "museum_lv", "dig_lv", "streak",
          )),
          delete_after=20,
      )
    path, label = fields[f_key]
    val = min(val, 1_000_000_000_000)
    if path in ("museum_lv", "dig_lv"):
      val = max(1, min(val, 999))

    data = self._load_saves()
    player = self._get_player(str(user.id), data)
    player["started"] = True
    if path.startswith("stones:"):
      player.setdefault("stones", {})[path.split(":", 1)[1]] = val
    else:
      player[path] = val
    await self._save_data(data)
    await ctx.send(
        f"🛠️ Set **{label}** of {user.mention} to **{val:,}**.",
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_info", hidden=True)
  @commands.is_owner()
  async def admin_info_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(target.id), data)
    shard_k = self._shard_key()
    stones = player.get("stones") or {}
    cons = player.get("consumables") or {}
    lines = [
        f"💰 Coins: **{int(player.get('coins', 0)):,}** •"
        f" {SHARD_CURRENCY.get('emoji', '💠')}"
        f" {SHARD_CURRENCY.get('name', 'Astral Shards')}:"
        f" **{int(player.get(shard_k, 0)):,}**",
        "🪨 Geodes: "
        + " • ".join(
            f"{st.get('emoji', '🪨')} **{int(stones.get(k, 0)):,}**"
            for k, st in GEODE_STONES.items()
        ),
        f"🏛️ Museum Lv.**{player.get('museum_lv', 1)}** • ⛏️ Dig"
        f" Lv.**{player.get('dig_lv', 1)}**",
        f"📚 Completed: **{len(player.get('completed') or [])}** /"
        f" {len(self.artifact_pool)} • Fragment entries:"
        f" **{len(player.get('fragments') or {})}**",
        f"🛍️ Passes: **{len(player.get('owned_items') or [])}** •"
        f" Consumables: **{sum(int(v) for v in cons.values())}**",
        f"🏆 Achievements: **{len(player.get('achievements') or [])}** /"
        f" {len(ACHIEVEMENTS)} • Title:"
        f" `{player.get('equipped_title') or 'None'}`",
        f"🔥 Daily streak: **{player.get('daily_streak', 0)}** • last daily:"
        f" `{player.get('last_daily') or '-'}`",
        f"🗳️ Last vote: `{player.get('last_vote') or '-'}`",
        f"⏳ Expedition end: `{player.get('expedition_end') or '-'}`",
    ]
    embed = discord.Embed(
        title=f"🔎 Admin Info — {target.display_name}",
        description="\n".join(lines),
        color=discord.Color.dark_gold(),
    )
    await ctx.send(embed=embed)

  @commands.command(name="admin_ach", hidden=True)
  @commands.is_owner()
  async def admin_ach_cmd(
      self, ctx: commands.Context, user: discord.Member, *, name: str = ""
  ):
    q = _norm_slug(name)
    if not q:
      return await ctx.send(
          "❌ Usage: `a admin_ach @user <achievement id/name/title|all>`"
          " (no Coin reward is paid).",
          delete_after=20,
      )
    if q == "all":
      chosen = list(ACHIEVEMENTS)
    else:
      chosen = [
          a
          for a in ACHIEVEMENTS
          if q in {_norm_slug(a["id"]), _norm_slug(a["name"]), _norm_slug(a["title"])}
      ]
    if not chosen:
      ids = ", ".join(f"`{a['id']}`" for a in ACHIEVEMENTS)
      return await ctx.send(
          f"❌ Unknown achievement `{name}`. IDs: {ids}", delete_after=20
      )
    data = self._load_saves()
    player = self._get_player(str(user.id), data)
    player["started"] = True
    have = player.setdefault("achievements", [])
    added = 0
    for a in chosen:
      if a["id"] not in have:
        have.append(a["id"])
        added += 1
    if not player.get("equipped_title") and chosen:
      player["equipped_title"] = chosen[0]["title"]
    await self._save_data(data)
    await ctx.send(
        f"🏆 Granted **{added}** achievement(s) to {user.mention}.",
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_resetcd", hidden=True)
  @commands.is_owner()
  async def admin_resetcd_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    msg = await self.admin_reset_cooldowns(str(target.id))
    await ctx.send(
        f"{msg} (Target: {target.mention})",
        delete_after=15,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_backup", hidden=True)
  @commands.is_owner()
  async def admin_backup_cmd(self, ctx: commands.Context):
    file = self.admin_make_backup_file()
    if file is None:
      return await ctx.send("❌ No local save file found.", delete_after=10)
    try:
      await ctx.author.send("📦 Museum save backup:", file=file)
    except discord.Forbidden:
      return await ctx.send(
          "❌ I can't DM you. Enable DMs from server members.", delete_after=10
      )
    except discord.HTTPException as e:
      return await ctx.send(f"❌ Could not send backup: `{e}`", delete_after=10)
    await ctx.send("📬 Backup sent to your DMs.", delete_after=8)

  @commands.command(name="admin_skip", hidden=True)
  @commands.is_owner()
  async def admin_skip_cmd(
      self, ctx: commands.Context, user: discord.Member = None
  ):
    target = user or ctx.author
    data = self._load_saves()
    player = self._get_player(str(target.id), data)
    past_iso = (datetime.now() - timedelta(hours=36)).isoformat()
    player["expedition_end"] = past_iso
    player["dig_start"] = past_iso
    await self._save_data(data)
    await ctx.send(
        f"⏩ Fast-forwarded expedition of {target.mention} past the 24h cap!"
        " Run `a claim`.",
        delete_after=10,
        allowed_mentions=discord.AllowedMentions.none(),
    )

  @commands.command(name="admin_reset", hidden=True)
  @commands.is_owner()
  async def admin_reset_cmd(self, ctx: commands.Context, user: discord.Member):
    data = self._load_saves()
    if str(user.id) in data:
      del data[str(user.id)]
      await self._save_data(data)
    await ctx.send(
        f"🗑️ Reset Museum data for {user.mention}.", delete_after=10
    )

  @commands.hybrid_command(
      name="shop",
      description="Browse Passes, Buffs & Items or buy/toggle/use them",
  )
  async def shop_cmd(
      self,
      ctx: commands.Context,
      action: str = "",
      *,
      item_id: str = "",
  ):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    act = action.strip().lower()
    raw_tail = item_id.strip()
    target_id = raw_tail.lower()

    if act and act not in ("buy", "toggle", "use") and act in SHOP_ITEMS:
      target_id = f"{act} {raw_tail}".strip().lower()
      act = "buy"

    if act == "buy":
      if not target_id:
        valid_ids = ", ".join(f"`{k}`" for k in SHOP_ITEMS)
        return await ctx.send(
            f"❌ Specify an item ID: `a shop buy <id> [qty]` ({valid_ids})."
        )
      parts = target_id.split()
      qty = 1
      if len(parts) >= 2 and parts[-1].isdigit():
        qty = int(parts[-1])
        item_key = " ".join(parts[:-1])
      elif len(parts) >= 2 and parts[0].isdigit():
        qty = int(parts[0])
        item_key = " ".join(parts[1:])
      else:
        item_key = target_id
      msg = await self.process_shop_buy(
          str(ctx.author.id), item_key, qty=qty, channel=ctx.channel
      )
      return await ctx.send(msg)

    if act == "toggle":
      toggleables = [k for k, v in SHOP_ITEMS.items() if v.get("toggleable")]
      if target_id not in SHOP_ITEMS or not SHOP_ITEMS[target_id].get(
          "toggleable"
      ):
        opts = ", ".join(f"`{k}`" for k in toggleables)
        return await ctx.send(
            f"❌ That item cannot be toggled. Valid toggles: {opts}."
        )
      if target_id not in player.get("owned_items", []):
        return await ctx.send(
            f"❌ You don't own **{SHOP_ITEMS[target_id]['name']}** yet! Buy"
            f" it with `a shop buy {target_id}`."
        )
      cur = player.get("item_toggles", {}).get(target_id, True)
      player.setdefault("item_toggles", {})[target_id] = not cur
      if target_id == "auto_curate" and not cur:
        self._auto_curate_displays(player)
      await self._save_data(data)
      state_txt = "ON" if not cur else "OFF"
      return await ctx.send(
          f"🔁 Toggled **{SHOP_ITEMS[target_id]['name']}** ->"
          f" **`{state_txt}`**."
      )

    if act == "use":
      if target_id == "fissure_beacon":
        cnt = player.get("consumables", {}).get("fissure_beacon", 0)
        if cnt <= 0:
          return await ctx.send(
              "❌ You have no **Fissure Beacon**! Buy one with `a shop buy"
              " fissure_beacon`."
          )
        active_ev = self._get_active_event(data)
        if active_ev:
          return await ctx.send(
              f"⏳ A Global Event (**{active_ev['name']}**) is already active"
              f" (`{active_ev['time_left']}` left)! Wait for it to end before"
              " igniting a **Fissure Beacon**."
          )
        cd_left = self._get_fissure_cooldown_left(data)
        if cd_left:
          return await ctx.send(
              f"⏳ **Fissure Beacon** is on cooldown! Try again in"
              f" **{cd_left}**."
          )
        player["consumables"]["fissure_beacon"] = cnt - 1
        data["_fissure_cooldown_until"] = (
            datetime.now() + timedelta(hours=6)
        ).isoformat()
        await self._save_data(data)
        ev_msg = await self.set_global_event(
            multiplier=2.0,
            hours=2.0,
            name=f"{ctx.author.display_name}'s Geode Fissure",
        )
        return await ctx.send(
            f"🏮 Ignited **Fissure Beacon**! ({cnt - 1} left)\n{ev_msg}"
        )
      return await ctx.send(
          "❌ No usable action for that item. Try `a shop use fissure_beacon`."
      )

    view = MuseumShopView(self, ctx.author.id, player)
    await ctx.send(embed=view.build_embed(), view=view)

  @commands.hybrid_command(
      name="menu",
      aliases=["hub"],
      description="Open the unified ASTRIX navigation hub",
  )
  async def menu_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    view = MuseumHubView(self, ctx.author.id, ctx.author.display_name)
    await ctx.send(embed=view.build_home_embed(player), view=view)

  @commands.hybrid_command(
      name="start",
      description="Create your Museum profile & claim Starter Gift",
  )
  async def start_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    if player["started"]:
      return await ctx.send(
          "🏛️ Your Museum is already active! Try `a dig`, `a museum`, `a"
          " shop`, or `a index`."
      )
    player["started"] = True
    notes = self._evaluate_achievements(player)
    await self._save_data(data)
    await ctx.send(
        "🏛️ **Welcome to the Multiverse Museum!** Claimed **500 Coins** &"
        " **1x 🪨 Rough Geode Stone**.\n"
        + ("\n".join(notes) if notes else "")
    )

  @commands.hybrid_command(
      name="dig", description="Start an AFK excavation expedition"
  )
  async def dig_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    player["started"] = True
    if player.get("expedition_end") or player.get("dig_start"):
      return await ctx.send(
          "⛏️ Your expedition team is already digging! Use `a claim` to collect"
          " rewards."
      )
    now_iso = datetime.now().isoformat()
    player["expedition_end"] = now_iso
    player["dig_start"] = now_iso
    await self._save_data(data)
    cap_hrs = 36 if self._has_active_item(player, "afk_radar") else 24
    await ctx.send(
        "⛏️ **Expedition Dispatched!** Your crew is excavating the Multiverse"
        f" (AFK cap: **{cap_hrs}h**). Run `a claim` anytime!"
    )

  @commands.hybrid_command(
      name="claim",
      description="Collect Coins, fragments & Geode stones from your expedition",
  )
  async def claim_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    start_str = player.get("expedition_end") or player.get("dig_start")
    if not start_str:
      return await ctx.send("❌ No active expedition! Run `a dig` first.")

    has_radar = self._has_active_item(player, "afk_radar")
    has_charm = self._has_active_item(player, "luck_charm")
    has_ledger = self._has_active_item(player, "vault_ledger")
    team_buffs = self._get_team_buffs(player)
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")

    max_hrs = 36.0 if has_radar else 24.0
    elapsed_hrs = expedition_elapsed_hours(
        start_str, max_hours=max_hrs, minimum_seconds=180
    )
    if elapsed_hrs is None:
      return await ctx.send(
          "⏳ Your expedition needs at least **3 minutes** before it can be "
          "claimed. Your expedition is still active."
      )
    player["expedition_end"] = None
    player["dig_start"] = None
    player["expeditions_claimed"] = player.get("expeditions_claimed", 0) + 1
    self._add_quest_progress(player, "claim_expedition", 1)
    self._add_quest_progress(player, "dig_or_geode", 1)

    ev = self._get_active_event(data)
    b_type, b_val = self._get_title_buff(player)
    luck_mult = (
        1.0
        + (b_val if b_type == "luck" else 0.0)
        + (0.15 if has_charm else 0.0)
        + float(team_buffs.get("luck_mult", 0.0))
    ) * (ev["multiplier"] if ev else 1.0)
    income_mult = (
        (1.0 + (b_val if b_type == "income" else 0.0))
        + (0.15 if has_radar else 0.0)
        + (0.15 if has_ledger else 0.0)
        + float(team_buffs.get("coin_mult", 0.0))
    ) * (ev["multiplier"] if ev else 1.0)
    extra_frags = (
        int(b_val) if b_type == "extra_drop" else 0
    ) + int(team_buffs.get("extra_drop", 0))
    dup_coins = 85 if has_ledger else 35

    coins_earned = int((70 + elapsed_hrs * 42 * player["dig_lv"]) * income_mult)
    player["coins"] += coins_earned

    shard_earned = 0
    dig_chance = float(SHARD_CURRENCY.get("dig_drop_chance", 0.14))
    if ev:
      dig_chance = min(0.50, dig_chance * 1.35)
    if random.random() < dig_chance:
      s_min = int(SHARD_CURRENCY.get("dig_min", 1))
      s_max = max(s_min, int(SHARD_CURRENCY.get("dig_max", 2)))
      shard_earned = random.randint(s_min, s_max)
      player[shard_k] = int(player.get(shard_k, 0)) + shard_earned

    drops = max(1, min(5, int(elapsed_hrs // 3) + 1)) + extra_frags
    found_lines = []
    unlocked_any = False
    completed_set = set(player["completed"])
    fragments = player["fragments"]
    for _ in range(drops):
      item_name = self._roll_item(luck_mult, currency="coins")
      if item_name in completed_set:
        player["coins"] += dup_coins
        found_lines.append(f"• Duplicate **{item_name}** (+{dup_coins} Coins)")
      else:
        cur = fragments.get(item_name, 0) + 1
        if cur >= 3:
          fragments.pop(item_name, None)
          completed_set.add(item_name)
          player["completed"].append(item_name)
          unlocked_any = True
          found_lines.append(f"• ✨ **RESTORED:** **{item_name}** (3/3)!")
        else:
          fragments[item_name] = cur
          found_lines.append(f"• 🧩 **{item_name}** Fragment (`{cur}/3`)")

    if unlocked_any:
      self._auto_curate_displays(player)

    stone_msg = ""
    if ev or random.random() < 0.40:
      s_key = random.choices(
          ["rough", "astral", "primordial"],
          weights=[60, 30, 10] if ev else [75, 22, 3],
          k=1,
      )[0]
      player["stones"][s_key] = player["stones"].get(s_key, 0) + 1
      stone_msg = (
          f"\n🎁 **Geode Drop:** +1x {GEODE_STONES[s_key]['emoji']}"
          f" **{GEODE_STONES[s_key]['name']}**"
      )

    shard_msg = (
        f"\n{shard_emoji} **{shard_name}:** **+{shard_earned}**"
        if shard_earned > 0
        else ""
    )

    auto_logs = self._run_auto_upgrade(player)
    notes = self._evaluate_achievements(player)
    await self._save_data(data)

    embed = discord.Embed(
        title="⛏️ Expedition Rewards Claimed",
        description=(
            f"Duration: **{elapsed_hrs:.1f}h** • Earned: **+{coins_earned:,}"
            f" Coins**{shard_msg}{stone_msg}"
        ),
        color=discord.Color.green(),
    )
    safe_add_fields(embed, "📦 Excavated Relics", found_lines)
    if auto_logs:
      safe_add_fields(embed, "⚙️ Auto-Pass Actions", auto_logs)
    if notes:
      safe_add_fields(embed, "🏆 Unlocked", notes)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="museum",
      description="View your Museum displays, level & passive income",
  )
  async def museum_cmd(self, ctx: commands.Context, action: str = ""):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    act = action.strip().lower()

    if act in ("upgrade", "max"):
      if act == "max":
        ups = 0
        spent = 0
        while (
            player["coins"] >= player["museum_lv"] * 1000
            and player["museum_lv"] < 100
        ):
          c = player["museum_lv"] * 1000
          player["coins"] -= c
          spent += c
          player["museum_lv"] += 1
          ups += 1
        if ups == 0:
          need = player["museum_lv"] * 1000
          return await ctx.send(
              f"❌ Not enough Coins to upgrade (Need **{need:,}**, Balance:"
              f" **{player['coins']:,}**)."
          )
        self._auto_curate_displays(player)
        await self._save_data(data)
        return await ctx.send(
            f"🏛️ Bulk-upgraded Museum **+{ups} Lv** to"
            f" **Lv.{player['museum_lv']}** (Spent **{spent:,} Coins**)! Max"
            f" slots: **{player['museum_lv'] + 2}**."
        )

      cost = player["museum_lv"] * 1000
      if player["coins"] < cost:
        return await ctx.send(
            f"❌ Upgrade requires **{cost:,} Coins** (Balance:"
            f" **{player['coins']:,}**)."
        )
      player["coins"] -= cost
      player["museum_lv"] += 1
      self._auto_curate_displays(player)
      await self._save_data(data)
      return await ctx.send(
          f"🏛️ Upgraded Museum to **Lv.{player['museum_lv']}**! Max display"
          f" slots: **{player['museum_lv'] + 2}**."
      )

    if act in ("auto", "optimize"):
      max_slots = player["museum_lv"] + 2
      pool = self.artifact_pool
      best = sorted(
          player["completed"],
          key=lambda n: (
              TIER_ORDER.index(pool.get(n, {}).get("rarity", "Common"))
              if pool.get(n, {}).get("rarity", "Common") in TIER_ORDER
              else 0
          ),
          reverse=True,
      )
      player["displayed"] = best[:max_slots]
      await self._save_data(data)
      return await ctx.send(
          f"✨ Auto-equipped your top **{len(player['displayed'])}** relics"
          " onto Museum pedestals!"
      )

    max_slots = player["museum_lv"] + 2
    if not player["displayed"] and player["completed"]:
      player["displayed"] = player["completed"][:max_slots]
      await self._save_data(data)

    view = MuseumView(
        self, ctx.author.id, player, display_name=ctx.author.display_name
    )
    embed, files = view.build_payload(player=player)
    await ctx.send(embed=embed, files=files, view=view)

  @commands.hybrid_command(
      name="index",
      description=(
          "Browse or search Weapons, Light Cones, Artifacts & Characters"
      ),
  )
  async def index_cmd(self, ctx: commands.Context, *, query: str = ""):
    self._sync_character_registry()
    view = MuseumIndexView(self, ctx.author.id)
    if query:
      q = query.strip().lower()
      for tab_key, _, _ in view.CATEGORY_TABS:
        view.cat_key = tab_key
        items = view.get_filtered()
        found = next(
            (i for i, e in enumerate(items) if q in e.get("name", "").lower()),
            None,
        )
        if found is not None:
          view.page = found // view.per_page
          view.cursor = found % view.per_page
          view.show_detail = True
          break
      else:
        view.cat_key = "characters"
    embed, files = view.build_payload()
    await ctx.send(embed=embed, files=files, view=view)

  @commands.hybrid_command(
      name="progress",
      aliases=["pro", "prog", "pr"],
      description="Track your artifact restoration progress",
  )
  async def progress_cmd(self, ctx: commands.Context):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    total = max(1, len(self.artifact_pool))
    done = len(player["completed"])
    pct = done / total * 100
    frag_lines = [
        f"🧩 **{k}** — `{v}/3` fragments"
        for k, v in sorted(
            player["fragments"].items(), key=lambda x: x[1], reverse=True
        )[:15]
    ]
    embed = discord.Embed(
        title="📊 Multiverse Restoration Progress",
        description=(
            f"Restored: **{done}/{total}** (**{pct:.1f}%**) • In-Progress"
            f" Fragments: **{len(player['fragments'])}**"
        ),
        color=discord.Color.blue(),
    )
    safe_add_fields(embed, "🔨 Partial Fragments", frag_lines)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="inv",
      aliases=["inventory"],
      description="View your fragments, Geode stones & unlocked items",
  )
  async def inv_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    st = player["stones"]
    cons = player.get("consumables", {})
    perms = player.get("owned_items", [])
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")
    embed = discord.Embed(
        title=f"🎒 {ctx.author.display_name}'s Inventory",
        description=(
            f"💰 Coins: **{player['coins']:,}** • {shard_emoji}"
            f" {shard_name}: **{player.get(shard_k, 0):,}**\n🪨 Rough Geode:"
            f" **{st.get('rough', 0)}** | 💎 Astral Geode:"
            f" **{st.get('astral', 0)}** | 🌟 Primordial Core:"
            f" **{st.get('primordial', 0)}**\n🏮 Fissure Beacons:"
            f" **{cons.get('fissure_beacon', 0)}** • Passes/Buffs:"
            f" **{len(perms)}**"
        ),
        color=discord.Color.gold(),
    )
    comp_lines = [f"✅ **{name}**" for name in player["completed"][:20]]
    safe_add_fields(
        embed, f"🏺 Unlocked Relics ({len(player['completed'])})", comp_lines
    )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="pull",
      description=(
          "Open Supply Crates x1, x10, or x50 with Coins or Astral Shards"
      ),
  )
  @commands.cooldown(1, 3.0, commands.BucketType.user)
  async def pull_cmd(
      self,
      ctx: commands.Context,
      count: str = "",
      currency: str = "coins",
  ):
    self._sync_character_registry()
    uid = str(ctx.author.id)
    data = self._load_saves()
    player = self._get_player(uid, data)
    player["started"] = True
    await self._save_data(data)

    c_tok = (count or "").strip().lower()
    cur_tok = (currency or "").strip().lower()
    if c_tok in ("shards", "shard", "astral_shards", "astral"):
      cur_type = "shards"
      roll_cnt = 1
    else:
      cur_type = (
          "shards"
          if cur_tok in ("shards", "shard", "astral_shards", "astral")
          else "coins"
      )
      if c_tok.isdigit():
        roll_cnt = max(1, min(100, int(c_tok)))
      elif c_tok == "":
        roll_cnt = 1
      else:
        roll_cnt = 1

    res = await self.run_supply_pull(
        uid, count=roll_cnt, data=data, currency=cur_type
    )
    if res.get("error"):
      view = PullBannerView(
          self,
          ctx.author.id,
          results=[],
          currency=cur_type,
          description=res["error"],
      )
      emb, fls = view.build_payload()
      return await ctx.send(res["error"], embed=emb, files=fls, view=view)

    view = PullBannerView(
        self,
        ctx.author.id,
        results=res.get("entries") or res.get("results") or [],
        currency=cur_type,
        description=res.get("summary") or "",
    )
    emb, fls = view.build_payload()
    await ctx.send(embed=emb, files=fls, view=view)

  @commands.hybrid_command(
      name="geode",
      aliases=["stones"],
      description="View & buy Geode Stones for gacha pulls",
  )
  async def geode_cmd(self, ctx: commands.Context, buy_tier: str = ""):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    ev = self._get_active_event(data)

    if buy_tier:
      key = buy_tier.strip().lower()
      if key not in GEODE_STONES:
        return await ctx.send("❌ Valid stones: `rough`, `astral`, `primordial`.")
      st = GEODE_STONES[key]
      if st["event_only"] and not ev:
        return await ctx.send(
            "🔒 **Primordial Relic Core** is only available during an active"
            " Geode Event!"
        )
      if player["coins"] < st["cost"]:
        return await ctx.send(
            f"❌ Need **{st['cost']:,} Coins** (Balance: **{player['coins']:,}**)."
        )
      player["coins"] -= st["cost"]
      player["stones"][key] = player["stones"].get(key, 0) + 1
      await self._save_data(data)
      return await ctx.send(
          f"🛍️ Purchased **1x {st['emoji']} {st['name']}**! Crack it with `a"
          f" crack {key}`."
      )

    embed = discord.Embed(
        title="💎 Archaeological Geode Gacha & Inventory",
        description=(
            "Inventory: 🪨 Rough:"
            f" **{player['stones'].get('rough', 0)}** | 💎 Astral:"
            f" **{player['stones'].get('astral', 0)}** | 🌟 Primordial:"
            f" **{player['stones'].get('primordial', 0)}**\nBuy: `a geode"
            " <rough|astral|primordial>` • Open: `a crack <type> [1|5]`"
        ),
        color=discord.Color.purple(),
    )
    for st in GEODE_STONES.values():
      lock_tag = " **[EVENT ONLY]**" if st["event_only"] and not ev else ""
      embed.add_field(
          name=f"{st['emoji']} {st['name']} — {st['cost']:,} Coins{lock_tag}",
          value=st["desc"],
          inline=False,
      )
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="crack",
      description="Crack open Ancient Geode Stones for Rare+ relics",
  )
  @commands.cooldown(1, 3.0, commands.BucketType.user)
  async def crack_cmd(
      self, ctx: commands.Context, stone_type: str = "", count: int = 1
  ):
    self._sync_character_registry()
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    ev = self._get_active_event(data)
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")

    key = stone_type.strip().lower()
    if not key:
      for cand in ("primordial", "astral", "rough"):
        if player["stones"].get(cand, 0) > 0:
          key = cand
          break

    if key not in GEODE_STONES or player["stones"].get(key, 0) <= 0:
      return await ctx.send(
          "❌ You don't have that Geode Stone! Use `a geode` to buy or `a dig`"
          " to find them."
      )

    count = min(5 if count >= 5 else 1, player["stones"][key])
    st = GEODE_STONES[key]
    player["stones"][key] -= count
    player["stones_cracked"] = player.get("stones_cracked", 0) + count
    self._add_quest_progress(player, "dig_or_geode", count)

    has_charm = self._has_active_item(player, "luck_charm")
    full_chance = min(
        0.95, st["full_item_chance"] + (0.10 if has_charm else 0.0)
    )

    b_type, b_val = self._get_title_buff(player)
    luck_mult = (
        1.0
        + (b_val if b_type == "luck" else 0.0)
        + (0.15 if has_charm else 0.0)
    ) * (ev["multiplier"] if ev else 1.0)

    lines = []
    last_local_img = None
    unlocked_any = False
    completed_set = set(player["completed"])
    fragments = player["fragments"]
    pool = self.artifact_pool
    shards_gained = 0
    g_chance = float(SHARD_CURRENCY.get("geode_drop_chance", 0.25))

    for _ in range(count):
      if random.random() < g_chance:
        g_min = int(SHARD_CURRENCY.get("geode_min", 1))
        g_max = max(g_min, int(SHARD_CURRENCY.get("geode_max", 3)))
        shards_gained += random.randint(g_min, g_max)

      item_name = self._roll_item(
          luck_mult, min_tier=st["min_tier"], currency="coins"
      )
      info = pool[item_name]
      last_local_img = info.get("local_image") or last_local_img
      r = info.get("rarity", "Common")
      emoji = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]

      if random.random() < full_chance:
        if item_name not in completed_set:
          completed_set.add(item_name)
          player["completed"].append(item_name)
          unlocked_any = True
          lines.append(
              f"{emoji} ✨ **JACKPOT FULL 3/3:** **{item_name}**"
              f" `[{info.get('game', 'HSR')}]`!"
          )
        else:
          ref = int(st["cost"] * 0.45)
          player["coins"] += ref
          lines.append(
              f"{emoji} Duplicate **{item_name}** -> Refunded **+{ref:,}"
              " Coins**!"
          )
      else:
        frags = st["bonus_fragments"]
        cur = fragments.get(item_name, 0) + frags
        if cur >= 3:
          fragments.pop(item_name, None)
          completed_set.add(item_name)
          player["completed"].append(item_name)
          unlocked_any = True
          lines.append(f"{emoji} ✨ **COMPLETED (3/3):** **{item_name}**!")
        else:
          fragments[item_name] = cur
          lines.append(f"{emoji} **+{frags}x [{item_name}]** (`{cur}/3`)")

    if shards_gained > 0:
      player[shard_k] = int(player.get(shard_k, 0)) + shards_gained
      lines.append(
          f"{shard_emoji} Found **+{shards_gained} {shard_name}** inside the"
          " geode!"
      )

    if unlocked_any:
      self._auto_curate_displays(player)
    notes = self._evaluate_achievements(player)
    await self._save_data(data)

    embed = discord.Embed(
        title=f"{st['emoji']} Cracked {count}x {st['name']}",
        color=discord.Color.gold(),
    )
    safe_add_fields(embed, "🎲 Appraisal Results", lines)
    if notes:
      safe_add_fields(embed, "🏆 Unlocked", notes)

    files = []
    if last_local_img and os.path.exists(last_local_img):
      safe_f = re.sub(
          r"[^a-zA-Z0-9._-]", "_", os.path.basename(last_local_img)
      )
      files.append(discord.File(last_local_img, filename=safe_f))
      embed.set_thumbnail(url=f"attachment://{safe_f}")
    await ctx.send(embed=embed, files=files)

  @commands.hybrid_command(
      name="event", description="Check active Server Geode Event & rates"
  )
  async def event_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    ev = self._get_active_event(data)
    if not ev:
      return await ctx.send(
          "💤 No active Global Event right now. Events trigger automatically,"
          " via `a shop use fissure_beacon`, or via Admin!"
      )
    await ctx.send(
        f"🌋 **ACTIVE EVENT: `{ev['name']}`** (`x{ev['multiplier']:.2f}`"
        f" multiplier)\n⏳ Time Remaining: **{ev['time_left']}**\n"
        "• **Primordial Relic Core (`🌟`)** unlocked in `a geode`!"
    )

  @commands.hybrid_command(
      name="ach",
      aliases=["achievements", "titles"],
      description="View Achievements & equip Titles",
  )
  async def ach_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    before_ach = set(player.get("achievements", []))
    notes = self._evaluate_achievements(player)
    if notes or set(player.get("achievements", [])) != before_ach:
      await self._save_data(data)
    view = AchievementsView(
        ctx.author.id, player["achievements"], player.get("equipped_title")
    )
    await ctx.send(embed=view.build_embed(), view=view)

  @commands.hybrid_command(
      name="title",
      description="Equip an unlocked Achievement Title for stat buffs",
  )
  async def title_cmd(self, ctx: commands.Context, *, title_name: str = ""):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    unlocked = [
        ACHIEVEMENT_MAP[a]["title"]
        for a in player.get("achievements", [])
        if a in ACHIEVEMENT_MAP
    ]
    if not unlocked:
      return await ctx.send("🔒 No Titles unlocked yet! Check `a ach`.")
    if not title_name:
      idx = (
          (unlocked.index(player["equipped_title"]) + 1) % len(unlocked)
          if player["equipped_title"] in unlocked
          else 0
      )
      chosen = unlocked[idx]
    else:
      q_low = title_name.lower()
      chosen = next((t for t in unlocked if q_low in t.lower()), None)
      if not chosen:
        return await ctx.send(f"❌ Title `{title_name}` not unlocked.")
    player["equipped_title"] = chosen
    await self._save_data(data)
    await ctx.send(
        f"🎖️ Equipped Title **`{chosen}`** — Buff:"
        f" **{TITLE_TO_ACH[chosen]['buff_text']}**"
    )

  @commands.hybrid_command(
      name="top",
      aliases=["lb", "leaderboard"],
      description="View server Museum rankings",
  )
  async def top_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    rows = []
    for uid, p in data.items():
      if uid.startswith("_") or not isinstance(p, dict):
        continue
      rows.append((uid, p.get("coins", 0), len(p.get("completed", []))))
    rows.sort(key=lambda x: (x[2], x[1]), reverse=True)
    lines = [
        (
            f"{'🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'**#{i}**'}"
            f" <@{uid}> — **{rels}** relics • **{coins:,}** Coins"
        )
        for i, (uid, coins, rels) in enumerate(rows[:10], start=1)
    ]
    embed = discord.Embed(
        title="🏆 Multiverse Museum Leaderboard", color=discord.Color.gold()
    )
    safe_add_fields(embed, "Top 10 Curators", lines)
    await ctx.send(embed=embed)

  @commands.hybrid_command(
      name="bal",
      aliases=["balance"],
      description="Check Coins, active Title, Geodes & cooldowns",
  )
  async def bal_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    st = player["stones"]
    streak_val = max(player.get("streak", 0), player.get("daily_streak", 0))
    shard_k = self._shard_key()
    shard_emoji = SHARD_CURRENCY.get("emoji", "💠")
    shard_name = SHARD_CURRENCY.get("name", "Astral Shards")
    await ctx.send(
        f"💰 **{ctx.author.display_name}'s Balance:** **{player['coins']:,}"
        f" Coins** • {shard_emoji} **{shard_name}:**"
        f" **{player.get(shard_k, 0):,}** | Streak: **{streak_val}d**\n🎖️"
        f" Active Title: `{player.get('equipped_title') or 'None'}`\n🪨"
        f" Stones: Rough **{st.get('rough', 0)}** • Astral"
        f" **{st.get('astral', 0)}** • Primordial"
        f" **{st.get('primordial', 0)}**"
    )

  @commands.hybrid_command(
      name="daily", description="Claim daily Coins & streak bonus"
  )
  async def daily_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    today_date = datetime.now().date()
    today = today_date.isoformat()
    if player.get("last_daily") == today:
      return await ctx.send(
          "⏳ You already claimed today's Daily reward! Come back tomorrow."
      )
    cur_streak = daily_streak_for_claim(
        player.get("last_daily"),
        max(player.get("streak", 0), player.get("daily_streak", 0)),
        today=today_date,
    )
    player["last_daily"] = today
    player["streak"] = cur_streak
    player["daily_streak"] = cur_streak
    daily_table = (300, 350, 400, 450, 500, 600, 1000)
    reward = daily_table[(cur_streak - 1) % len(daily_table)]
    player["coins"] += reward
    notes = self._evaluate_achievements(player)
    await self._save_data(data)
    await ctx.send(
        f"📅 **Daily Check-In (Streak: {cur_streak} days)!** Claimed"
        f" **+{reward:,} Coins**.\n"
        + ("\n".join(notes) if notes else "")
    )

  @commands.hybrid_command(
      name="vote", description="Vote for ASTRIX and open the voting page"
  )
  async def vote_cmd(self, ctx: commands.Context):
    data = self._load_saves()
    player = self._get_player(str(ctx.author.id), data)
    now = datetime.now()
    last_v = player.get("last_vote")
    if last_v:
      try:
        elapsed = (now - datetime.fromisoformat(last_v)).total_seconds()
      except (TypeError, ValueError):
        elapsed = 43200
      if elapsed < 43200:
        rem_h = max(1, int((43200 - elapsed) // 3600) + 1)
        return await ctx.send(
            f"🗳️ Vote for ASTRIX: {VOTE_URL}\n"
            f"⏳ Your next verified vote reward will be available in **~{rem_h}h**."
        )

    await ctx.send(
        "🗳️ Thanks for supporting ASTRIX! Vote here: "
        f"{VOTE_URL}\n"
        "🔒 Rewards are granted after the vote is verified. "
        "Automatic vote verification is being prepared; this command does "
        "not grant Coins or items by itself."
    )



async def setup(bot: commands.Bot):
  globals()["discord"] = discord
  await bot.add_cog(MuseumGame(bot))
