class UnlockedCollectionView(discord.ui.View):

  TYPE_FILTERS = [
      ("All", "All Unlocked", "✨"),
      ("Characters", "Characters", "🧙"),
      ("Armaments", "Armaments", "⚔️"),
  ]

  def __init__(
      self,
      cog,
      requester_id: int | str,
      target_user: discord.abc.User,
      entries: list[dict] | None = None,
      unlocked_chars: list[str] | None = None,
      unlocked_arms: list[str] | None = None,
      fragments: dict | None = None,
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.requester_id = str(requester_id)
    self.target_user = target_user
    self.entries: list[dict] = list(entries or [])
    self.unlocked_chars: list[str] = list(unlocked_chars or [])
    self.unlocked_arms: list[str] = list(unlocked_arms or [])
    self.fragments: dict = dict(fragments or {})

    self.type_filter = "All"
    self.game_filter = "All"
    self.page = 0
    self.per_page = 8
    self.cursor = 0
    self.show_detail = True
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if self.requester_id and str(interaction.user.id) != self.requester_id:
      await interaction.response.send_message(
          "❌ Only the command requester can navigate this unlocked list.",
          ephemeral=True,
      )
      return False
    return True

  def _available_games(self) -> list[str]:
    seen = set()
    games = []
    for g in SUPPORTED_GAMES:
      seen.add(g.upper())
      games.append(g)
    for it in self.entries:
      g = str(it.get("game") or "").strip()
      if g and g.upper() not in seen:
        seen.add(g.upper())
        games.append(g)
    return games[:24]

  def _is_armament_entry(self, item: dict) -> bool:
    sec = str(item.get("section") or "").strip().lower()
    return sec in ARMAMENT_SECTIONS or "weapon" in sec or "cone" in sec

  def get_filtered(self) -> list[dict]:
    items = list(self.entries)
    if self.type_filter == "Characters":
      items = [e for e in items if not self._is_armament_entry(e)]
    elif self.type_filter == "Armaments":
      items = [e for e in items if self._is_armament_entry(e)]

    if self.game_filter != "All":
      items = [
          e
          for e in items
          if str(e.get("game") or "").upper() == self.game_filter.upper()
      ]
    return items

  def _resolve_entry_image(self, item: dict) -> tuple[str | None, str | None]:
    loc = item.get("local_image")
    if loc and os.path.isfile(loc):
      return loc, None
    name = str(item.get("name") or "").strip()
    game = str(item.get("game") or "HSR").strip()
    found = _find_image_file_by_stems(name, game)
    if found and os.path.isfile(found):
      return found, None

    url = item.get("image_url")
    if not url and name:
      raw_base = (
          (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
          if self.cog
          else ""
      )
      if not raw_base:
        raw_base = (
            f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
        )
      slug = re.sub(r"[^a-z0-9]", "", name.lower())
      folder = (
          "images/hsr/lightcone"
          if (game.lower() == "hsr" and self._is_armament_entry(item))
          else f"images/{game.lower()}/character"
      )
      url = f"{raw_base}/{folder}/{quote(f'{slug}.png')}"
    return None, url

  def _rebuild_controls(self):
    self.clear_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    # Row 0: Type filter buttons
    for t_key, t_label, t_emoji in self.TYPE_FILTERS:
      btn = discord.ui.Button(
          label=t_label,
          emoji=t_emoji,
          style=(
              discord.ButtonStyle.primary
              if self.type_filter == t_key
              else discord.ButtonStyle.secondary
          ),
          row=0,
      )

      async def _on_type(interaction: discord.Interaction, tk: str = t_key):
        if not await self._check_owner(interaction):
          return
        if not interaction.response.is_done():
          await interaction.response.defer()
        self.type_filter = tk
        self.page = 0
        self.cursor = 0
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      btn.callback = _on_type
      self.add_item(btn)

    # Row 1: Game filter select
    games = self._available_games()
    game_options = [
        discord.SelectOption(
            label="Game: All",
            value="All",
            emoji="🌐",
            default=(self.game_filter == "All"),
        )
    ]
    for g in games:
      game_options.append(
          discord.SelectOption(
              label=f"Game: {g}"[:100],
              value=g[:100],
              emoji="🎮",
              default=(self.game_filter.upper() == g.upper()),
          )
      )
    game_select = discord.ui.Select(
        placeholder="Filter unlocked by Game...",
        options=game_options[:25],
        row=1,
    )

    async def _on_game(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    game_select.callback = _on_game
    self.add_item(game_select)

    # Row 2: Entry selector on current page
    if chunk:
      entry_options = []
      for idx, entry in enumerate(chunk):
        r = entry.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        g = entry.get("game", "HSR")
        entry_options.append(
            discord.SelectOption(
                label=entry.get("name", f"Item {idx + 1}")[:100],
                value=str(idx),
                emoji=em,
                description=f"[{g}] {r}"[:100],
                default=(idx == self.cursor),
            )
        )
      entry_select = discord.ui.Select(
          placeholder="Select unlocked item to view image & detail...",
          options=entry_options,
          row=2,
      )

      async def _on_entry(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        if not interaction.response.is_done():
          await interaction.response.defer()
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      entry_select.callback = _on_entry
      self.add_item(entry_select)

    # Row 3: Navigation & Detail controls
    prev_btn = discord.ui.Button(
        label="Prev",
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=3,
    )
    next_btn = discord.ui.Button(
        label="Next",
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=3,
    )
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=3,
    )
    reset_btn = discord.ui.Button(
        label="Reset",
        emoji="♻️",
        style=discord.ButtonStyle.danger,
        row=3,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_reset(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      if not interaction.response.is_done():
        await interaction.response.defer()
      self.type_filter = "All"
      self.game_filter = "All"
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    detail_btn.callback = _on_detail
    reset_btn.callback = _on_reset

    for b in (prev_btn, next_btn, detail_btn, reset_btn):
      self.add_item(b)

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    meta = [
        f"🧙 Characters: **{len(self.unlocked_chars)}**",
        f"⚔️ Armaments: **{len(self.unlocked_arms)}**",
    ]
    if self.type_filter != "All":
      meta.append(f"Type: **{self.type_filter}**")
    if self.game_filter != "All":
      meta.append(f"Game: **{self.game_filter}**")
    meta.append(f"Page **`{self.page + 1}/{total_pages}`**")

    embed = discord.Embed(
        title=f"🔓 {self.target_user.display_name}'s Unlocked Collection",
        description=" • ".join(meta),
        color=discord.Color.blurple(),
    )

    if chunk:
      lines = []
      for i, item in enumerate(chunk):
        r = item.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        mark = "👉 " if (self.show_detail and i == self.cursor) else ""
        lines.append(
            f"{mark}{em} **{item.get('name')}** `[{item.get('game', 'HSR')}]` •"
            f" *{r}*"
        )
      safe_add_fields(embed, "Unlocked Entries", lines)
    else:
      embed.add_field(
          name="Unlocked Entries",
          value=(
              "*No unlocked entries match this filter yet.* Use `a pull` or `a"
              " geode` to unlock more!"
          ),
          inline=False,
      )

    files: list[discord.File] = []
    if self.show_detail and chunk:
      cur = chunk[self.cursor]
      c_name = str(cur.get("name") or "Unknown")
      frag_cnt = int(self.fragments.get(c_name, 0) or 0)
      frag_txt = f" • **Shards:** `{frag_cnt}`" if frag_cnt > 0 else ""
      embed.add_field(
          name=f"🔎 Detail: {c_name}",
          value=(
              f"**Game:** `{cur.get('game', 'HSR')}` • **Rarity:**"
              f" **{cur.get('rarity', 'Common')}** • **Section:**"
              f" `{cur.get('section', 'Characters')}`{frag_txt}"
          ),
          inline=False,
      )
      loc_img, remote_url = self._resolve_entry_image(cur)
      if loc_img and os.path.isfile(loc_img):
        safe_f = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(loc_img))
        files.append(discord.File(loc_img, filename=safe_f))
        embed.set_image(url=f"attachment://{safe_f}")
      elif remote_url:
        embed.set_image(url=remote_url)

    return embed, files
