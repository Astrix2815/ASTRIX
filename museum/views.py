class MuseumIndexView(discord.ui.View):

  CATEGORY_TABS = [
      ("characters", "Characters", "🧙"),
      ("light_cones", "Armaments", "⚔️"),
      ("relics", "Relics & Curios", "🏺"),
      ("geodes", "Geodes", "💎"),
  ]

  TIER_FILTERS = [
      "All",
      "Mythic",
      "Legendary",
      "Epic",
      "Rare",
      "Common",
  ]

  def __init__(self, cog, user_id: int):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.cat_key = "characters"
    self.game_filter = "All"
    self.tier_filter = "All"
    self.search_query = ""
    self.page = 0
    self.per_page = 4
    self.cursor = 0
    self.show_detail = True
    self._url_cache: dict[tuple, str | None] = {}
    self._rebuild_controls()

  def _resolve_image_url(self, item: dict) -> str | None:
    if item.get("image_url"):
      return item["image_url"]

    name = (item.get("name") or "").strip()
    if not name:
      return None

    game = (item.get("game") or "hsr").strip().lower()
    sec = (item.get("section") or "").strip().lower()
    key = (name.lower(), game, sec, self.cat_key)
    if key in self._url_cache:
      return self._url_cache[key]

    raw_base = (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
    if not raw_base:
      raw_base = (
          f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
      )

    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if game == "hsr":
      if (
          "cone" in sec
          or "weapon" in sec
          or "armament" in sec
          or self.cat_key == "light_cones"
      ):
        folder = "images/hsr/lightcone"
      else:
        folder = "images/hsr/character"
    else:
      folder = f"images/{game}/character"

    fname = quote(f"{slug}.png")
    url = f"{raw_base}/{folder}/{fname}"
    self._url_cache[key] = url
    return url

  def _format_section_label(self, raw_section: str | None) -> str:
    sec_low = (raw_section or "").strip().lower()
    if sec_low in {"curios", "curio"}:
      return "Curios (Relics)"
    if sec_low in {"relics", "relic", "artifacts", "artifact"}:
      return "Relics & Curios"
    if self.cat_key == "relics":
      return "Relics & Curios"
    return (raw_section or "Relics & Curios").strip()

  def _merge_auto_characters(
      self, base_items: list[dict], game_filter: str | None = None
  ) -> list[dict]:
    merged: list[dict] = []
    seen: set[tuple[str, str]] = set()

    for item in base_items:
      g = str(item.get("game") or "HSR").strip()
      n = str(item.get("name") or "").strip()
      norm_n = re.sub(r"[^a-z0-9]", "", n.lower())
      canonical_tier = get_canonical_character_rarity(n)
      tier = canonical_tier or assign_auto_tier(
          f"{g.lower()}_{norm_n}",
          existing_rarity=item.get("rarity"),
      )
      updated = {**item, "game": g, "rarity": tier}
      if not updated.get("subtitle"):
        updated["subtitle"] = f"{g} Character"
      merged.append(updated)
      if norm_n:
        seen.add((g.upper(), norm_n))

    for scanned in _scan_local_image_entries(game_filter=game_filter):
      g = str(scanned.get("game") or "HSR").strip()
      n = str(scanned.get("name") or "").strip()
      norm_n = re.sub(r"[^a-z0-9]", "", n.lower())
      if norm_n and (g.upper(), norm_n) not in seen:
        seen.add((g.upper(), norm_n))
        merged.append(scanned)

    return merged

  def _category_items(self) -> list[dict]:
    if self.cat_key == "geodes":
      return [
          {
              "name": st["name"],
              "game": "EVENT" if st.get("event_only") else "CORE",
              "section": "Geodes",
              "rarity": (
                  "Mythic"
                  if st.get("min_tier") == "Legendary"
                  else ("Legendary" if st.get("min_tier") == "Epic" else "Rare")
              ),
              "subtitle": (
                  f"Cost: {st.get('cost', 0):,} Coins • Min:"
                  f" {st.get('min_tier', 'Common')}"
              ),
              "lore": st.get("desc", ""),
          }
          for st in GEODE_STONES.values()
      ]

    entries = getattr(self.cog, "index_entries", None)
    if entries:
      if self.cat_key == "characters":
        sec_filter = {"characters", "character", ""}
        matched = [
            e
            for e in entries
            if e.get("section", "Characters").strip().lower() in sec_filter
        ]
        base = matched if matched else list(entries)
        return self._merge_auto_characters(base)
      elif self.cat_key == "light_cones":
        sec_filter = {"light cones", "light cone", "weapons", "weapon"} | set(
            ARMAMENT_SECTIONS
        )
      else:
        sec_filter = set(RELIC_CURIO_SECTIONS)

      matched = [
          e
          for e in entries
          if e.get("section", "Characters").strip().lower() in sec_filter
      ]
      return matched if matched else list(entries)

    pool = getattr(self.cog, "artifact_pool", {}) or {}
    base = [
        {
            "name": name,
            "game": info.get("game", "HSR"),
            "section": info.get("section", "Relics & Curios"),
            "rarity": info.get("rarity", "Common"),
            "subtitle": info.get("section", "Relics & Curios"),
            "lore": f"Restorable {info.get('game', 'HSR')} entry.",
            "local_image": info.get("local_image"),
            "image_url": info.get("image_url"),
        }
        for name, info in pool.items()
    ]
    if self.cat_key == "characters":
      return self._merge_auto_characters(base)
    return base

  def _available_games(self, base_items: list[dict]) -> list[str]:
    seen = set()
    games = []
    if self.cat_key == "characters":
      for g in SUPPORTED_GAMES:
        seen.add(g.upper())
        games.append(g)
    for it in base_items:
      g = str(it.get("game") or "").strip()
      if g and g.upper() not in seen:
        seen.add(g.upper())
        games.append(g)
    return games[:20]

  def get_filtered(self) -> list[dict]:
    base_items = self._category_items()

    if self.game_filter != "All":
      base_items = [
          e
          for e in base_items
          if str(e.get("game") or "").upper() == self.game_filter.upper()
      ]

    if self.tier_filter != "All":
      base_items = [
          e
          for e in base_items
          if str(e.get("rarity", "Common")).lower()
          == self.tier_filter.lower()
      ]

    q = (self.search_query or "").strip().lower()
    if q:
      base_items = [
          e
          for e in base_items
          if q in str(e.get("name") or "").lower()
          or q in str(e.get("lore") or "").lower()
          or q in str(e.get("subtitle") or "").lower()
          or q in str(e.get("section") or "").lower()
      ]

    return base_items

  def _rebuild_controls(self):
    self.clear_items()
    cat_base = self._category_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    for tab_key, label, emoji in self.CATEGORY_TABS:
      btn = discord.ui.Button(
          label=label,
          emoji=emoji,
          style=(
              discord.ButtonStyle.primary
              if self.cat_key == tab_key
              else discord.ButtonStyle.secondary
          ),
          row=0,
      )

      async def _switch_tab(
          interaction: discord.Interaction, tk: str = tab_key
      ):
        if not await self._check_owner(interaction):
          return
        await interaction.response.defer()
        self.cat_key = tk
        self.game_filter = "All"
        self.tier_filter = "All"
        self.page = 0
        self.cursor = 0
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      btn.callback = _switch_tab
      self.add_item(btn)

    games = self._available_games(cat_base)
    game_options = [
        discord.SelectOption(
            label="Game: All",
            value="All",
            emoji="🌐",
            description="Show all games",
            default=(self.game_filter == "All"),
        )
    ]
    for g in games[:24]:
      game_options.append(
          discord.SelectOption(
              label=f"Game: {g}"[:100],
              value=g[:100],
              emoji="🎮",
              description=f"Filter {g} entries"[:100],
              default=(self.game_filter.upper() == g.upper()),
          )
      )
    game_select = discord.ui.Select(
        placeholder="Filter by Game...",
        options=game_options,
        row=1,
    )

    async def _on_game_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    game_select.callback = _on_game_select
    self.add_item(game_select)

    tier_options = []
    for t_name in self.TIER_FILTERS:
      em = "🌈" if t_name == "All" else TIER_CONFIG[t_name]["emoji"]
      tier_options.append(
          discord.SelectOption(
              label=f"Tier: {t_name}",
              value=t_name,
              emoji=em,
              description=(
                  "Show all rarities"
                  if t_name == "All"
                  else f"Filter {t_name} entries"
              ),
              default=(self.tier_filter == t_name),
          )
      )
    tier_select = discord.ui.Select(
        placeholder="Select Rarity Tier (Mythic -> Common)...",
        options=tier_options,
        row=2,
    )

    async def _on_tier_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.tier_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    tier_select.callback = _on_tier_select
    self.add_item(tier_select)

    if chunk:
      entry_options = []
      for idx, entry in enumerate(chunk):
        r = entry.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        sub = (entry.get("subtitle") or entry.get("game") or "")[:65]
        entry_options.append(
            discord.SelectOption(
                label=entry.get("name", f"Item {idx + 1}")[:100],
                value=str(idx),
                emoji=em,
                description=f"[{r}] {sub}"[:100],
                default=(idx == self.cursor),
            )
        )
      entry_select = discord.ui.Select(
          placeholder="Select an entry on this page to inspect...",
          options=entry_options,
          row=3,
      )

      async def _on_entry_select(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        await interaction.response.defer()
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = await asyncio.to_thread(self.build_payload)
        await interaction.message.edit(embed=emb, attachments=fls, view=self)

      entry_select.callback = _on_entry_select
      self.add_item(entry_select)

    prev_btn = discord.ui.Button(
        label="Prev",
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=4,
    )
    next_btn = discord.ui.Button(
        label="Next",
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=4,
    )
    search_btn = discord.ui.Button(
        label="Name",
        emoji="🔎",
        style=discord.ButtonStyle.primary,
        row=4,
    )
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=4,
    )
    reset_btn = discord.ui.Button(
        label="Clear Filters",
        emoji="↺",
        style=discord.ButtonStyle.secondary,
        row=0,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_IndexNameSearchModal(self))

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    async def _on_reset(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.game_filter = "All"
      self.tier_filter = "All"
      self.search_query = ""
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    search_btn.callback = _on_search
    detail_btn.callback = _on_detail
    reset_btn.callback = _on_reset

    for b in (prev_btn, next_btn, search_btn, detail_btn, reset_btn):
      self.add_item(b)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a index` or `/index` yourself to browse.", ephemeral=True
      )
      return False
    return True

  def _build_index_grid(self, chunk: list[dict]) -> discord.File | None:
    items = self.get_filtered()
    tab_label = next((label for key, label, _ in self.CATEGORY_TABS if key == self.cat_key), self.cat_key.title())
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    panel = render_panel_image(
        "index", f"{tab_label.upper()}  /  ARCHIVE PAGE {self.page + 1} OF {total_pages}",
        "MULTIVERSE CODEX  •  ARTWORK FIRST  •  DETAILS IN THE PANEL BELOW",
        [f"CATALOG  {len(self._category_items())}", f"RESULTS  {len(items)}",
         f"GAME  {self.game_filter}", f"RARITY  {self.tier_filter}"],
        width=1200,
    )
    tile_w, tile_h, cols = 600, 390, 2
    rows = max(1, (len(chunk) + cols - 1) // cols) if chunk else 0
    header_h = panel.height
    canvas = Image.new("RGB", (1200, header_h + rows * tile_h), (12, 15, 29))
    canvas.paste(panel, (0, 0))
    draw = ImageDraw.Draw(canvas)
    title_font = _load_pil_font(30, True)
    meta_font = _load_pil_font(22, True)
    small_font = _load_pil_font(19, False)
    rarity_colors = {"Common": (145,151,166), "Rare": (70,145,230), "Epic": (164,105,245), "Legendary": (242,157,72), "Mythic": (247,205,82)}
    for idx, item in enumerate(chunk):
      x, y = (idx % cols) * tile_w, header_h + (idx // cols) * tile_h
      rarity = str(item.get("rarity") or "Common")
      border = rarity_colors.get(rarity, rarity_colors["Common"])
      draw.rounded_rectangle((x+14,y+12,x+tile_w-14,y+tile_h-12), radius=22, fill=(25,30,49), outline=border, width=4)
      art_box = (x+28,y+28,x+252,y+362)
      draw.rounded_rectangle(art_box, radius=14, fill=(39,45,68))
      image_path = item.get("local_image")
      if not (image_path and os.path.isfile(image_path)):
        image_path = _find_image_file_by_stems(str(item.get("name") or ""), str(item.get("game") or "HSR"))
      if image_path and os.path.isfile(image_path):
        try:
          with Image.open(image_path) as source:
            thumb = ImageOps.fit(source.convert("RGB"), (216,326), method=Image.Resampling.LANCZOS, centering=(0.5,0.16))
          canvas.paste(thumb, (x+32,y+32))
        except Exception:
          image_path = None
      text_x = x + 278
      if not image_path:
        draw.text((text_x,y+100), "ARTWORK UNAVAILABLE", fill=(174,181,205), font=small_font)
      name = str(item.get("name") or "Unknown")
      for line_no, line in enumerate(_wrap_text_to_width(draw, name, title_font, 286, max_lines=2)):
        draw.text((text_x,y+48+line_no*39), line, fill=(248,247,255), font=title_font)
      game = str(item.get("game") or "HSR")
      draw.text((text_x,y+145), f"{game}  /  {rarity.upper()}", fill=border, font=meta_font)
      section = str(item.get("section") or item.get("subtitle") or "Museum Entry")
      for line_no, line in enumerate(_wrap_text_to_width(draw, section, small_font, 286, max_lines=2)):
        draw.text((text_x,y+190+line_no*26), line, fill=(190,198,220), font=small_font)
      draw.rounded_rectangle((text_x,y+292,text_x+250,y+338), radius=12, fill=(12,18,34), outline=border, width=2)
      draw.text((text_x+14,y+302), f"ARCHIVE ENTRY  {self.page*self.per_page+idx+1:02d}", fill=(225,229,245), font=small_font)
    buffer = io.BytesIO()
    canvas.save(buffer, format="JPEG", quality=92, optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_index_codex.jpg")

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    tab_label = next(
        (lbl for key, lbl, _ in self.CATEGORY_TABS if key == self.cat_key),
        self.cat_key.replace("_", " ").title(),
    )
    meta_parts = []
    if self.game_filter != "All":
      meta_parts.append(f"Game: **{self.game_filter}**")
    if self.tier_filter != "All":
      meta_parts.append(f"Tier: **{self.tier_filter}**")
    if self.search_query:
      meta_parts.append(f"Search: **`{self.search_query}`**")
    extra_meta = f" • {' • '.join(meta_parts)}" if meta_parts else ""

    embed = discord.Embed(
        title=f"📚 ASTRIX Museum Index — {tab_label}{extra_meta}",
        description=(
            f"Catalog: **{len(self._category_items())}** entries • Showing "
            f"**{len(chunk)}** of **{len(items)}** filtered • Page "
            f"**`{self.page + 1}/{total_pages}`**"
        ),
        color=discord.Color.blurple(),
    )

    if chunk:
      page_lines = []
      for offset, item in enumerate(chunk, start=start + 1):
        page_lines.append(
            f"`{offset:02d}` **{item.get('name', 'Unknown')}**  •  "
            f"{item.get('game', 'HSR')} / {item.get('rarity', 'Common')}"
        )
      embed.add_field(name="This Page", value="\n".join(page_lines), inline=False)
    else:
      embed.add_field(name="No entries found", value="Try clearing a filter or changing your search.", inline=False)

    files: list[discord.File] = []
    grid_file = self._build_index_grid(chunk)
    if grid_file:
      files.append(grid_file)
      embed.set_image(url="attachment://astrix_index_codex.jpg")
    if self.show_detail and chunk:
      cur_item = chunk[self.cursor]
      sec_display = self._format_section_label(cur_item.get("section"))
      embed.add_field(
          name=f"🔎 Detail: {cur_item.get('name')}",
          value=(
              f"**Rarity:** {cur_item.get('rarity', 'Common')} •"
              f" **Section:** {sec_display}\n"
              f"{cur_item.get('lore', 'No additional details.')}"
          ),
          inline=False,
      )
      loc_img = cur_item.get("local_image")
      if loc_img and os.path.exists(loc_img):
        safe_f = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(loc_img))
        files.append(discord.File(loc_img, filename=safe_f))
        embed.set_thumbnail(url=f"attachment://{safe_f}")
      else:
        gh_url = self._resolve_image_url(cur_item)
        if gh_url:
          embed.set_thumbnail(url=gh_url)

    return embed, files


class AchievementsView(discord.ui.View):

  PER_PAGE = 5

  def __init__(
      self,
      user_id: int,
      unlocked_ids: list[str],
      equipped_title: str | None,
  ):
    super().__init__(timeout=900)
    self.uid = str(user_id)
    self.unlocked = set(unlocked_ids or [])
    self.equipped_title = equipped_title
    self.page = 0
    self.total_pages = max(1, (len(ACHIEVEMENTS) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.prev_button = discord.ui.Button(
        label="Previous", emoji="◀", style=discord.ButtonStyle.secondary,
        row=1, disabled=True,
    )
    self.next_button = discord.ui.Button(
        label="Next", emoji="▶", style=discord.ButtonStyle.primary,
        row=1, disabled=self.total_pages <= 1,
    )
    self.prev_button.callback = self._on_prev
    self.next_button.callback = self._on_next
    self.add_item(self.prev_button)
    self.add_item(self.next_button)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "Only the curator who opened this achievement page can navigate it.",
          ephemeral=True,
      )
      return False
    return True

  def _sync_pagination(self):
    self.total_pages = max(1, (len(ACHIEVEMENTS) + self.PER_PAGE - 1) // self.PER_PAGE)
    self.page = max(0, min(self.page, self.total_pages - 1))
    self.prev_button.disabled = self.page <= 0
    self.next_button.disabled = self.page >= self.total_pages - 1

  async def _on_prev(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.page = max(0, self.page - 1)
    self._sync_pagination()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  async def _on_next(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.page = min(self.total_pages - 1, self.page + 1)
    self._sync_pagination()
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  def build_embed(self) -> discord.Embed:
    self._sync_pagination()
    start = self.page * self.PER_PAGE
    chunk = ACHIEVEMENTS[start:start + self.PER_PAGE]
    progress = len(self.unlocked)
    percent = progress / max(1, len(ACHIEVEMENTS)) * 100
    embed = discord.Embed(
        title="✦ ASTRIX  /  ACHIEVEMENT ARCHIVE",
        description=(
            f"**{progress} / {len(ACHIEVEMENTS)}** milestones completed  ·  "
            f"**{percent:.1f}%**\n"
            f"Equipped title: **{self.equipped_title or 'Unassigned'}**\n"
            "Earn milestones to unlock titles and permanent bonuses."
        ),
        color=discord.Color.from_rgb(155, 123, 255),
    )
    for ach in chunk:
      done = ach["id"] in self.unlocked
      status = "UNLOCKED" if done else "LOCKED"
      icon = "✦" if done else "◇"
      embed.add_field(
          name=f"{icon}  {ach['name']}  ·  {status}",
          value=(
              f"Title: **{ach['title']}**  ·  Bonus: *{ach['buff_text']}*\n"
              f"{ach['desc']}"
          ),
          inline=False,
      )
    embed.set_footer(
        text=f"ASTRIX ARCHIVE  •  PAGE {self.page + 1}/{self.total_pages}  •  Equip with a title <name>"
    )
    return embed


class TeamView(discord.ui.View):

  def __init__(
      self,
      cog,
      user_id: int,
      player: dict,
      display_name: str = "Curator",
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name
    self.selected_slot = 0
    self._art_cache: dict[str, str | None] = {}
    self._banner_cache: dict[tuple, bytes] = {}
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a team` or `/team` yourself to manage your own team.",
          ephemeral=True,
      )
      return False
    return True

  async def _safe_defer(self, interaction: discord.Interaction):
    if not interaction.response.is_done():
      await interaction.response.defer()

  async def _apply_message_update(
      self,
      interaction: discord.Interaction,
      emb: discord.Embed,
      fls: list[discord.File],
  ):
    self._rebuild_controls()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def build_payload_async(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    return await asyncio.to_thread(self.build_payload, player)

  def _refresh_player(self) -> dict:
    if hasattr(self.cog, "_load_saves") and hasattr(self.cog, "_get_player"):
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
    return self.player

  @staticmethod
  def _norm_char_key(name: str) -> str:
    return re.sub(
        r"[^a-z0-9]", "", format_character_display_name(name).lower()
    )

  def _find_duplicate_slot(
      self, team: list[str], candidate: str, exclude_slot: int
  ) -> int | None:
    cand_key = self._norm_char_key(candidate)
    if not cand_key:
      return None
    for idx, member in enumerate(team):
      if idx == exclude_slot:
        continue
      if isinstance(member, str) and member.strip():
        if self._norm_char_key(member) == cand_key:
          return idx
    return None

  def _resolve_character_image(self, name: str, info: dict) -> str | None:
    game = (info or {}).get("game", "HSR")
    local_img = (info or {}).get("local_image")
    cache_key = f"{name}::{game}::{local_img or ''}"
    if cache_key in self._art_cache:
      return self._art_cache[cache_key]

    if local_img and os.path.isfile(local_img):
      self._art_cache[cache_key] = local_img
      return local_img

    for fn in (find_local_character_art, find_character_art):
      try:
        p = fn(name, info)
      except Exception:
        p = None
      if p and os.path.isfile(p):
        self._art_cache[cache_key] = p
        return p

    found = _find_image_file_by_stems(name, game)
    if found and os.path.isfile(found):
      self._art_cache[cache_key] = found
      return found

    url = resolve_character_art_url(name, info, self.cog)
    self._art_cache[cache_key] = url
    return url

  def _render_cached_banner(self, banner_entries: list[dict]) -> bytes:
    sig = tuple(
        (
            entry.get("name", ""),
            entry.get("game", ""),
            entry.get("rarity", ""),
            entry.get("image_path") or "",
            entry.get("image_url") or "",
            entry.get("armament", ""),
            bool(entry.get("empty")),
            bool(entry.get("selected")),
        )
        for entry in banner_entries
    )
    cached = self._banner_cache.get(sig)
    if cached is not None:
      return cached

    raw = _render_clean_team_banner(banner_entries)
    if len(self._banner_cache) >= 24:
      self._banner_cache.clear()
    self._banner_cache[sig] = raw
    return raw

  def _get_character_choices(self) -> list[str]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    completed = [
        x for x in (self.player.get("completed") or []) if isinstance(x, str)
    ]
    out: list[str] = []

    for name in completed:
      sec = str((pool.get(name) or {}).get("section") or "").lower()
      disp = format_character_display_name(name)
      if sec == "characters" and disp and disp not in out:
        out.append(disp)

    for m in self.player.get("team") or []:
      if isinstance(m, str) and m.strip():
        disp = format_character_display_name(m.strip())
        if disp and disp not in out:
          out.append(disp)

    if not out:
      for name, info in pool.items():
        if str((info or {}).get("section") or "").lower() == "characters":
          disp = format_character_display_name(name)
          if disp and disp not in out:
            out.append(disp)
        if len(out) >= 24:
          break

    if not out:
      out = list(DEFAULT_FALLBACK_CHARACTERS)

    return out[:24]

  def _get_unlocked_by_sections(self, sections: set[str]) -> list[str]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    completed = [
        x for x in (self.player.get("completed") or []) if isinstance(x, str)
    ]
    out = []
    for name in completed:
      sec = str((pool.get(name) or {}).get("section") or "").lower()
      if sec in sections and name not in out:
        out.append(name)
    return out[:24]

  def _get_slot_member(self, team: list[str], idx: int) -> str | None:
    if 0 <= idx < len(team):
      val = team[idx]
      if isinstance(val, str) and val.strip():
        return format_character_display_name(val.strip())
    return None

  def _get_equipped_for_member(
      self, player: dict, member_name: str
  ) -> str | None:
    eq = player.get("equipped_armaments") or {}
    if member_name in eq and eq[member_name]:
      return str(eq[member_name])
    norm_m = re.sub(r"[^a-z0-9]", "", member_name.lower())
    for k, v in eq.items():
      if v and re.sub(r"[^a-z0-9]", "", str(k).lower()) == norm_m:
        return str(v)
    return None

  def _rebuild_controls(self):
    self.clear_items()
    team = [
        format_character_display_name(x)
        for x in (self.player.get("team") or [])
        if isinstance(x, str) and x
    ][:4]
    self.selected_slot = max(0, min(3, int(self.selected_slot)))
    active_member = self._get_slot_member(team, self.selected_slot)

    slot_opts = []
    for i in range(4):
      m = self._get_slot_member(team, i)
      slot_opts.append(
          discord.SelectOption(
              label=f"Slot {i + 1}: {m or 'Empty'}"[:100],
              value=str(i),
              description="Select slot to edit character & armament",
              default=(i == self.selected_slot),
          )
      )
    slot_select = discord.ui.Select(
        placeholder="1) Choose Team Slot (1-4)...",
        options=slot_opts,
        row=0,
    )

    async def _on_slot_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      self.selected_slot = int(interaction.data["values"][0])
      emb, fls = await self.build_payload_async(player=self.player)
      await self._apply_message_update(interaction, emb, fls)

    slot_select.callback = _on_slot_select
    self.add_item(slot_select)

    char_choices = self._get_character_choices()
    char_opts = [
        discord.SelectOption(
            label="[Empty Slot]",
            value="__EMPTY__",
            description="Clear this team slot",
            default=(active_member is None),
        )
    ]
    for cname in char_choices[:24]:
      char_opts.append(
          discord.SelectOption(
              label=cname[:100],
              value=cname[:100],
              description="Equip character to selected slot",
              default=(
                  bool(active_member)
                  and active_member.lower() == cname.lower()
              ),
          )
      )
    char_select = discord.ui.Select(
        placeholder=(
            f"2) Equip Character -> Slot {self.selected_slot + 1}..."
        ),
        options=char_opts,
        row=1,
    )

    async def _on_char_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      chosen = interaction.data["values"][0]
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      cur_team = [
          format_character_display_name(x)
          for x in (player.get("team") or [])
          if isinstance(x, str) and x
      ][:4]
      while len(cur_team) < 4:
        cur_team.append("")

      if chosen != "__EMPTY__":
        chosen_disp = format_character_display_name(chosen)
        dup_slot = self._find_duplicate_slot(
            cur_team, chosen_disp, self.selected_slot
        )
        if dup_slot is not None:
          return await interaction.response.send_message(
              f"❌ **{chosen_disp}** is already in **Slot {dup_slot + 1}**! A"
              " team cannot have duplicate characters.",
              ephemeral=True,
          )
        chosen = chosen_disp

      await self._safe_defer(interaction)
      cur_team[self.selected_slot] = "" if chosen == "__EMPTY__" else chosen
      player["team"] = [x for x in cur_team if x][:4]
      self.player = player
      await self.cog._save_data(data)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    char_select.callback = _on_char_select
    self.add_item(char_select)

    unlocked_arms = self._get_unlocked_by_sections(set(ARMAMENT_SECTIONS))
    cur_wep = (
        self._get_equipped_for_member(self.player, active_member)
        if active_member
        else None
    )

    arm_opts = [
        discord.SelectOption(
            label="[Unequip Armament]",
            value="__NONE__",
            description="Remove armament from slot character",
            default=(cur_wep is None),
        )
    ]
    for wname in unlocked_arms[:24]:
      arm_opts.append(
          discord.SelectOption(
              label=wname[:100],
              value=wname[:100],
              description="Equip armament to slot character",
              default=(bool(cur_wep) and cur_wep.lower() == wname.lower()),
          )
      )
    arm_select = discord.ui.Select(
        placeholder=(
            "3) Equip Armament ->"
            f" {active_member or f'Slot {self.selected_slot + 1}'}..."
        ),
        options=arm_opts,
        disabled=(active_member is None),
        row=2,
    )

    async def _on_arm_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      cur_team = [
          format_character_display_name(x)
          for x in (player.get("team") or [])
          if isinstance(x, str) and x
      ][:4]
      member = self._get_slot_member(cur_team, self.selected_slot)
      if not member:
        return await interaction.response.send_message(
            "❌ Equip a character to this slot first.", ephemeral=True
        )
      await self._safe_defer(interaction)
      chosen_w = interaction.data["values"][0]
      eq_map = player.setdefault("equipped_armaments", {})
      if chosen_w == "__NONE__":
        eq_map.pop(member, None)
      else:
        eq_map[member] = chosen_w
      self.player = player
      await self.cog._save_data(data)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    arm_select.callback = _on_arm_select
    self.add_item(arm_select)

    guide_btn = discord.ui.Button(
        label="Guide",
        style=discord.ButtonStyle.secondary,
        emoji="❓",
        row=3,
    )
    clear_btn = discord.ui.Button(
        label="Clear Team",
        style=discord.ButtonStyle.danger,
        emoji="🗑️",
        row=3,
    )
    refresh_btn = discord.ui.Button(
        label="Refresh",
        style=discord.ButtonStyle.secondary,
        emoji="🔄",
        row=3,
    )

    async def _on_guide(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      msg = (
          "**Team Quick Guide**\n"
          "• Use dropdown 1 to pick **Slot 1–4**, dropdown 2 to equip a"
          " character, dropdown 3 to equip an armament.\n"
          "• **Clear Team**: clear all slots & armaments.\n"
          "• CLI shortcuts: `a team set <slot> <character>` • `a team clear`."
      )
      if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
      else:
        await interaction.response.send_message(msg, ephemeral=True)

    async def _on_clear(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      data = self.cog._load_saves()
      player = self.cog._get_player(self.uid, data)
      player["team"] = []
      player["equipped_armaments"] = {}
      self.player = player
      await self.cog._save_data(data)
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    async def _on_refresh(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await self._safe_defer(interaction)
      player = self._refresh_player()
      emb, fls = await self.build_payload_async(player=player)
      await self._apply_message_update(interaction, emb, fls)

    guide_btn.callback = _on_guide
    clear_btn.callback = _on_clear
    refresh_btn.callback = _on_refresh
    self.add_item(guide_btn)
    self.add_item(clear_btn)
    self.add_item(refresh_btn)

  def build_payload(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    player = player if player is not None else self._refresh_player()
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    team = [
        format_character_display_name(x)
        for x in (player.get("team") or [])
        if isinstance(x, str) and x
    ][:4]
    eq_map = (
        player.get("equipped_armaments")
        if isinstance(player.get("equipped_armaments"), dict)
        else {}
    )
    team_buffs = compute_team_loadout_buffs(team, eq_map)
    total_synergy = (
        self.cog._compute_synergy(player)
        if hasattr(self.cog, "_compute_synergy")
        else 1.0
    )

    embed = discord.Embed(
        title=f"👥 {self.display_name}'s Active Team",
        description=(
            f"Editing Slot {self.selected_slot + 1} • "
            f"Synergy: **×{total_synergy:.2f}**"
        ),
        color=discord.Color.from_rgb(138, 104, 232),
    )

    lineup_lines = []
    armament_lines = []
    banner_entries = []

    for idx in range(4):
      is_selected = idx == self.selected_slot
      prefix = "▸ " if is_selected else " "
      if idx < len(team):
        member_name = team[idx]
        info = pool.get(member_name) or next(
            (
                v
                for k, v in pool.items()
                if format_character_display_name(k).lower()
                == member_name.lower()
            ),
            {},
        )
        ab = get_character_ability(member_name)
        wep_name = self._get_equipped_for_member(player, member_name)
        eval_info = evaluate_slot_loadout(member_name, wep_name)

        status_badge = (
            "`[ACTIVE · SELECTED]`" if is_selected else "`[ACTIVE]`"
        )
        ab_short = (ab.get("desc") or "Boosts expedition output.").strip()
        lineup_lines.append(
            f"{prefix}**Slot {idx + 1} · {member_name}** {status_badge}"
        )
        if wep_name:
          lineup_lines.append(f" └ {wep_name}")
        armament_lines.append(
            f"{prefix}**{member_name}** · {wep_name or 'None'}"
            f" `[{eval_info.get('label', 'Equipped' if wep_name else 'None')}]`"
        )
        lineup_lines.append(f" {ab_short}")

        img_ref = self._resolve_character_image(member_name, info)
        banner_entries.append({
            "name": member_name,
            "game": info.get("game", "HSR"),
            "rarity": info.get("rarity", "Common"),
            "image_path": (
                img_ref if (img_ref and os.path.exists(img_ref)) else None
            ),
            "image_url": (
                img_ref
                if (img_ref and str(img_ref).startswith(("http://", "https://")))
                else None
            ),
            "ability_name": ab.get("name", "Passive"),
            "ability_desc": ab_short,
            "armament": wep_name or "",
            "selected": is_selected,
        })
      else:
        empty_badge = "`[SELECTED]`" if is_selected else "`[EMPTY]`"
        lineup_lines.append(f"{prefix}**Slot {idx + 1} · Empty** {empty_badge}")
        banner_entries.append({"empty": True, "selected": is_selected})

    safe_add_fields(embed, "01 — TEAM LINEUP", lineup_lines)
    safe_add_fields(embed, "02 — TEAM ARMAMENTS", armament_lines)

    if team_buffs:
      syn_bonus = float(team_buffs.get("synergy_flat", 0.0))
      syn_bonus_txt = f"+{syn_bonus:.2f}x" if syn_bonus > 0 else "0.00x"
      embed.add_field(
          name="03 — TOTAL TEAM BUFFS",
          value="\u200b",
          inline=False,
      )
      embed.add_field(
          name="🪙 COIN",
          value=f"`+{team_buffs.get('coin_mult', 0.0) * 100:.1f}%`",
          inline=True,
      )
      embed.add_field(
          name="🍀 LUCK",
          value=f"`+{team_buffs.get('luck_mult', 0.0) * 100:.1f}%`",
          inline=True,
      )
      embed.add_field(
          name="✨ SYNERGY",
          value=f"`{syn_bonus_txt}`",
          inline=True,
      )
      embed.add_field(
          name="📦 EXTRA DROP",
          value=f"`+{team_buffs.get('extra_drop', 0)}`",
          inline=True,
      )

    files: list[discord.File] = []
    if banner_entries:
      try:
        raw_png = self._render_cached_banner(banner_entries)
        files.append(
            discord.File(io.BytesIO(raw_png), filename="team_banner.png")
        )
        embed.set_image(url="attachment://team_banner.png")
      except Exception:
        pass

    return embed, files


class _UnlockNameSearchModal(discord.ui.Modal, title="Search Collection"):
  query_input = discord.ui.TextInput(label="Name / Keyword", placeholder="Search characters or armaments...", required=False, max_length=80)

  def __init__(self, collection_view: "UnlockedCollectionView"):
    super().__init__()
    self.collection_view = collection_view
    if collection_view.search_query:
      self.query_input.default = collection_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    if str(interaction.user.id) != self.collection_view.requester_id:
      return await interaction.response.send_message("❌ Only the command requester can search this collection.", ephemeral=True)
    self.collection_view.search_query = self.query_input.value.strip()
    self.collection_view.page = 0
    self.collection_view.cursor = 0
    self.collection_view._rebuild_controls()
    embed, files = await asyncio.to_thread(self.collection_view.build_payload)
    await interaction.response.edit_message(embed=embed, attachments=files, view=self.collection_view)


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
    self.owned_names = {
        re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower())
        for e in self.entries if e.get("is_unlocked")
    }
    if not self.owned_names:
      self.owned_names = {
          re.sub(r"[^a-z0-9]", "", str(n).lower())
          for n in (self.unlocked_chars + self.unlocked_arms)
      }

    self.type_filter = "All"
    self.status_filter = "Unlocked"
    self.game_filter = "All"
    self.search_query = ""
    self.page = 0
    self.per_page = 4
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

    if self.status_filter == "Unlocked":
      items = [e for e in items if e.get("is_unlocked") or re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower()) in self.owned_names]
    elif self.status_filter == "Missing":
      items = [e for e in items if not (e.get("is_unlocked") or re.sub(r"[^a-z0-9]", "", str(e.get("name") or "").lower()) in self.owned_names)]

    if self.game_filter != "All":
      items = [e for e in items if str(e.get("game") or "").upper() == self.game_filter.upper()]
    query = self.search_query.strip().lower()
    if query:
      items = [e for e in items if query in str(e.get("name") or "").lower() or query in str(e.get("subtitle") or "").lower()]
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

    status_options = [
        discord.SelectOption(label="All Entries", value="All", emoji="🌌", default=self.status_filter == "All"),
        discord.SelectOption(label="Unlocked", value="Unlocked", emoji="✅", default=self.status_filter == "Unlocked"),
        discord.SelectOption(label="Missing", value="Missing", emoji="🔒", default=self.status_filter == "Missing"),
    ]
    status_select = discord.ui.Select(placeholder="Collection status...", options=status_options, row=1)

    async def _on_status(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.status_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    status_select.callback = _on_status
    self.add_item(status_select)

    # Row 2: Game filter select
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
        row=2,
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
          row=4,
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
    search_btn = discord.ui.Button(label="Search", emoji="🔎", style=discord.ButtonStyle.primary, row=3)
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🖼️",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=3,
    )
    reset_btn = discord.ui.Button(
        label="Clear Filters",
        emoji="↺",
        style=discord.ButtonStyle.secondary,
        row=0,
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

    async def _on_search(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.send_modal(_UnlockNameSearchModal(self))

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
      self.status_filter = "Unlocked"
      self.game_filter = "All"
      self.search_query = ""
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = await asyncio.to_thread(self.build_payload)
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    search_btn.callback = _on_search
    detail_btn.callback = _on_detail
    reset_btn.callback = _on_reset

    for b in (prev_btn, next_btn, search_btn, detail_btn, reset_btn):
      self.add_item(b)

  def _build_grid_file(self, chunk: list[dict]) -> discord.File | None:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    owned = len(self.unlocked_chars) + len(self.unlocked_arms)
    pct = owned / max(1, len(self.entries)) * 100
    panel = render_panel_image(
        "unlock", f"{self.target_user.display_name.upper()}  /  COLLECTION",
        "YOUR RESTORED ENTRIES  •  OWNED AND MISSING, CLEARLY MARKED",
        [f"OWNED  {owned}", f"CATALOG  {len(self.entries)}",
         f"COMPLETION  {pct:.1f}%", f"PAGE  {self.page + 1}/{total_pages}"],
        width=1200,
    )
    tile_w, tile_h, cols = 600, 390, 2
    rows = max(1, (len(chunk) + cols - 1) // cols) if chunk else 0
    header_h = panel.height
    canvas = Image.new("RGB", (1200, header_h + rows * tile_h), (12, 15, 29))
    canvas.paste(panel, (0, 0))
    draw = ImageDraw.Draw(canvas)
    title_font = _load_pil_font(30, True)
    meta_font = _load_pil_font(22, True)
    small_font = _load_pil_font(19, True)
    rarity_colors = {"Common": (145,151,166), "Rare": (70,145,230), "Epic": (164,105,245), "Legendary": (242,157,72), "Mythic": (247,205,82)}
    for idx, item in enumerate(chunk):
      x, y = (idx % cols) * tile_w, header_h + (idx // cols) * tile_h
      rarity = str(item.get("rarity") or "Common")
      border = rarity_colors.get(rarity, rarity_colors["Common"])
      unlocked = bool(item.get("is_unlocked")) or re.sub(r"[^a-z0-9]", "", str(item.get("name") or "").lower()) in self.owned_names
      draw.rounded_rectangle((x+14,y+12,x+tile_w-14,y+tile_h-12), radius=22, fill=(25,30,49), outline=border, width=4)
      art_box = (x+28,y+28,x+252,y+362)
      draw.rounded_rectangle(art_box, radius=14, fill=(39,45,68))
      image_path, _ = self._resolve_entry_image(item)
      if image_path and os.path.isfile(image_path):
        try:
          with Image.open(image_path) as source:
            thumb = ImageOps.fit(source.convert("RGB"), (216,326), method=Image.Resampling.LANCZOS, centering=(0.5,0.16))
          canvas.paste(thumb, (x+32,y+32))
        except Exception:
          image_path = None
      text_x = x + 278
      if not image_path:
        draw.text((text_x,y+100), "ARTWORK UNAVAILABLE", fill=(174,181,205), font=small_font)
      name = str(item.get("name") or "Unknown")
      for line_no, line in enumerate(_wrap_text_to_width(draw, name, title_font, 286, max_lines=2)):
        draw.text((text_x,y+48+line_no*39), line, fill=(248,247,255), font=title_font)
      game = str(item.get("game") or "HSR")
      draw.text((text_x,y+145), f"{game}  /  {rarity.upper()}", fill=border, font=meta_font)
      status = "OWNED  ✓" if unlocked else "NOT YET FOUND  ·  LOCKED"
      status_color = (105,224,170) if unlocked else (190,198,220)
      draw.rounded_rectangle((text_x,y+292,text_x+286,y+340), radius=12, fill=(12,18,34), outline=status_color, width=2)
      draw.text((text_x+12,y+303), status, fill=status_color, font=small_font)
    buffer = io.BytesIO()
    canvas.save(buffer, format="JPEG", quality=92, optimize=True)
    buffer.seek(0)
    return discord.File(buffer, filename="astrix_personal_collection.jpg")

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    total_chars = sum(1 for e in self.entries if not self._is_armament_entry(e))
    total_arms = sum(1 for e in self.entries if self._is_armament_entry(e))
    meta = [
        f"🧙 Characters: **{len(self.unlocked_chars)}/{total_chars}**",
        f"⚔️ Armaments: **{len(self.unlocked_arms)}/{total_arms}**",
    ]
    if self.type_filter != "All":
      meta.append(f"Type: **{self.type_filter}**")
    if self.game_filter != "All":
      meta.append(f"Game: **{self.game_filter}**")
    meta.append(f"Status: **{self.status_filter}**")
    if self.search_query:
      meta.append(f"Search: **`{self.search_query}`**")
    meta.append(f"Page **`{self.page + 1}/{total_pages}`**")

    embed = discord.Embed(
        title=f"🔓 {self.target_user.display_name}'s Unlocked Collection",
        description=" • ".join(meta),
        color=discord.Color.blurple(),
    )

    if chunk:
      page_lines = []
      for offset, item in enumerate(chunk, start=start + 1):
        is_owned = bool(item.get("is_unlocked")) or re.sub(r"[^a-z0-9]", "", str(item.get("name") or "").lower()) in self.owned_names
        state = "Owned" if is_owned else "Missing"
        page_lines.append(
            f"`{offset:02d}` **{item.get('name', 'Unknown')}**  •  "
            f"{item.get('game', 'HSR')} / {item.get('rarity', 'Common')}  —  {state}"
        )
      embed.add_field(name="Collection Entries", value="\n".join(page_lines), inline=False)
    else:
      embed.add_field(name="No matching entries", value="Try another status, game, or search filter.", inline=False)

    files: list[discord.File] = []
    grid_file = self._build_grid_file(chunk)
    if grid_file:
      files.append(grid_file)
      embed.set_image(url="attachment://astrix_personal_collection.jpg")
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
        embed.set_thumbnail(url=f"attachment://{safe_f}")
      elif remote_url:
        embed.set_thumbnail(url=remote_url)

    return embed, files


class CuratorProfileView(discord.ui.View):

  def __init__(
      self, cog, requester_id: int | str, target_user,
      overview_embed: discord.Embed, entries: list[dict], player: dict,
      overview_image: bytes | None = None,
  ):
    super().__init__(timeout=900)
    self.cog = cog
    self.requester_id = str(requester_id)
    self.target_user = target_user
    self.overview_embed = overview_embed
    self.overview_image = overview_image
    self.entries = list(entries or [])
    self.player = dict(player or {})
    self.active_tab = "overview"
    self._rebuild_controls()

  def _is_owner(self, interaction: discord.Interaction) -> bool:
    return str(interaction.user.id) == self.requester_id

  def _render_profile_dashboard(self) -> bytes:
    """Render a balanced profile card: centered avatar, side stats, team below."""
    width, height = 1200, 960
    canvas = Image.new("RGB", (width, height), (12, 14, 27))
    draw = ImageDraw.Draw(canvas)
    accent = (157, 126, 255)
    panel = (25, 29, 49)
    panel_alt = (20, 24, 42)
    primary = (245, 244, 255)
    secondary = (174, 184, 211)
    muted = (119, 134, 168)
    f_brand = _load_pil_font(22, True)
    f_name = _load_pil_font(46, True)
    f_title = _load_pil_font(24, True)
    f_label = _load_pil_font(21, True)
    f_value = _load_pil_font(27, True)
    f_small = _load_pil_font(18, False)

    draw.rounded_rectangle((22, 22, 1178, 938), radius=28, fill=(16, 19, 35),
                           outline=(83, 76, 133), width=2)
    draw.text((58, 48), "A S T R I X   /   MULTIVERSE ARCHIVE", fill=accent, font=f_brand)
    draw.text((58, 82), "CURATOR PROFILE", fill=primary, font=f_name)
    draw.text((60, 128), "YOUR IDENTITY  •  YOUR TEAM  •  YOUR JOURNEY", fill=secondary, font=f_small)

    # Side panels frame the centered identity instead of competing with it.
    left_box, right_box = (48, 190, 380, 610), (820, 190, 1152, 610)
    for box in (left_box, right_box):
      draw.rounded_rectangle(box, radius=22, fill=panel, outline=(76, 78, 116), width=2)
    draw.text((76, 218), "RESOURCES", fill=accent, font=f_title)
    draw.text((848, 218), "PROGRESSION", fill=accent, font=f_title)

    p = self.player
    stones = p.get("stones") or {}
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "astral_shards"
    shards = int(p.get(shard_key, p.get("astral_shards", p.get("shards", 0))) or 0)
    left_stats = [
        ("COINS", f"{int(p.get('coins', 0)):,}"),
        ("ASTRAL SHARDS", f"{shards:,}"),
        ("ROUGH GEODES", str(int(stones.get("rough", 0) or 0))),
        ("ASTRAL GEODES", str(int(stones.get("astral", 0) or 0))),
        ("PRIMORDIAL CORES", str(int(stones.get("primordial", 0) or 0))),
    ]
    total = max(1, len(getattr(self.cog, "artifact_pool", {}) or {}))
    restored = len(p.get("completed", []) or [])
    streak = max(int(p.get("streak", 0) or 0), int(p.get("daily_streak", 0) or 0))
    right_stats = [
        ("RESTORED", f"{restored:,} / {total:,}"),
        ("COLLECTION RATE", f"{restored / total * 100:.1f}%"),
        ("ACHIEVEMENTS", f"{len(p.get('achievements', []) or [])} / {len(ACHIEVEMENTS)}"),
        ("MUSEUM LEVEL", f"Lv. {int(p.get('museum_lv', 1) or 1)}"),
        ("EXCAVATION LEVEL", f"Lv. {int(p.get('dig_lv', 1) or 1)}"),
        ("DAILY STREAK", f"{streak} days"),
    ]
    def draw_stats(items, x, y):
      for label, value in items:
        draw.text((x, y), label, fill=muted, font=f_label)
        draw.text((x, y+23), value, fill=primary, font=f_value)
        y += 55
    draw_stats(left_stats, 76, 270)
    draw_stats(right_stats, 848, 270)

    # Center avatar and player title.
    avatar_size = 220
    avatar_x, avatar_y = (width-avatar_size)//2, 190
    draw.ellipse((avatar_x-8, avatar_y-8, avatar_x+avatar_size+8, avatar_y+avatar_size+8),
                 fill=(31, 29, 57), outline=accent, width=5)
    avatar_bytes = _fetch_remote_bytes(str(getattr(self.target_user.display_avatar, "url", "")))
    if avatar_bytes:
      try:
        with Image.open(io.BytesIO(avatar_bytes)) as avatar_src:
          avatar = ImageOps.fit(avatar_src.convert("RGB"), (avatar_size, avatar_size),
                                method=Image.Resampling.LANCZOS)
        mask = Image.new("L", (avatar_size, avatar_size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, avatar_size-1, avatar_size-1), fill=255)
        canvas.paste(avatar, (avatar_x, avatar_y), mask)
      except Exception:
        avatar_bytes = None
    if not avatar_bytes:
      draw.ellipse((avatar_x, avatar_y, avatar_x+avatar_size, avatar_y+avatar_size),
                   fill=(39, 42, 68))
      draw.text((avatar_x+66, avatar_y+90), "ASTRIX", fill=primary, font=f_title)

    display_name = str(getattr(self.target_user, "display_name", "Curator"))
    name_box = draw.textbbox((0, 0), display_name[:24], font=f_name)
    draw.text(((width-(name_box[2]-name_box[0]))//2, 426), display_name[:24],
              fill=primary, font=f_name)
    equipped = str(p.get("equipped_title") or "Unassigned")
    title_text = f"✦  {equipped.upper()[:24]}  ✦"
    title_box = draw.textbbox((0, 0), title_text, font=f_title)
    draw.text(((width-(title_box[2]-title_box[0]))//2, 474), title_text,
              fill=(207, 183, 255), font=f_title)

    # Team is the visual anchor below the avatar.
    draw.text((58, 630), "ACTIVE TEAM", fill=accent, font=f_title)
    team = [str(x) for x in (p.get("team") or []) if isinstance(x, str) and x][:4]
    card_w, card_h, gap = 264, 210, 18
    start_x = (width - (card_w*4 + gap*3)) // 2
    for index in range(4):
      x, y = start_x + index*(card_w+gap), 665
      draw.rounded_rectangle((x, y, x+card_w, y+card_h), radius=16,
                             fill=panel_alt, outline=(86, 82, 132), width=2)
      if index < len(team):
        char_name = team[index]
        info = (getattr(self.cog, "artifact_pool", {}) or {}).get(char_name, {})
        image_path = info.get("local_image") or _find_image_file_by_stems(
            char_name, str(info.get("game") or "HSR"))
        if image_path and os.path.isfile(image_path):
          try:
            with Image.open(image_path) as source:
              thumb = ImageOps.fit(source.convert("RGB"), (card_w-20, 142),
                                   method=Image.Resampling.LANCZOS, centering=(0.5, 0.12))
            canvas.paste(thumb, (x+10, y+10))
          except Exception:
            image_path = None
        if not image_path:
          draw.text((x+76, y+64), "NO ARTWORK", fill=muted, font=f_small)
        draw.text((x+14, y+164), char_name[:27], fill=primary, font=f_label)
        draw.text((x+14, y+187), str(info.get("game") or "MULTIVERSE").upper(),
                  fill=secondary, font=f_small)
      else:
        draw.text((x+104, y+64), "+", fill=(102, 104, 145), font=_load_pil_font(54, True))
        draw.text((x+72, y+142), f"EMPTY SLOT {index+1}", fill=muted, font=f_label)

    draw.text((58, 914), "ASTRIX  •  EVERY WORLD HAS A STORY", fill=muted, font=f_small)
    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=True)
    return output.getvalue()

  def add_accessible_summary(self, embed: discord.Embed) -> discord.Embed:
    """Mirror key dashboard information in native Discord text for mobile and accessibility."""
    p = self.player
    stones = p.get("stones") or {}
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "astral_shards"
    shards = int(p.get(shard_key, p.get("astral_shards", p.get("shards", 0))) or 0)
    total = max(1, len(getattr(self.cog, "artifact_pool", {}) or {}))
    restored = len(p.get("completed", []) or [])
    embed.add_field(
        name="Resources",
        value=(
            f"🪙 **{int(p.get('coins', 0)):,}** Coins\n"
            f"💠 **{shards:,}** Astral Shards\n"
            f"🪨 Rough **{int(stones.get('rough', 0) or 0)}**  •  "
            f"✨ Astral **{int(stones.get('astral', 0) or 0)}**\n"
            f"🌟 Primordial **{int(stones.get('primordial', 0) or 0)}**"
        ),
        inline=True,
    )
    embed.add_field(
        name="Progression",
        value=(
            f"🏺 **{restored:,}/{total:,}** restored ({restored / total * 100:.1f}%)\n"
            f"🏛️ Museum Lv. **{int(p.get('museum_lv', 1) or 1)}**  •  "
            f"⛏️ Excavation Lv. **{int(p.get('dig_lv', 1) or 1)}**\n"
            f"🏆 Achievements **{len(p.get('achievements', []) or [])}/{len(ACHIEVEMENTS)}**\n"
            f"🔥 Daily streak **{max(int(p.get('streak', 0) or 0), int(p.get('daily_streak', 0) or 0))} days**"
        ),
        inline=True,
    )
    team = [str(name) for name in (p.get("team") or []) if isinstance(name, str) and name][:4]
    embed.add_field(
        name="Active Team",
        value="  •  ".join(f"**{index}.** {name}" for index, name in enumerate(team, 1)) if team else "No characters assigned yet.",
        inline=False,
    )
    return embed

  def _rebuild_controls(self):
    self.clear_items()
    overview_btn = discord.ui.Button(
        label="Overview", emoji="🪪",
        style=discord.ButtonStyle.primary if self.active_tab == "overview" else discord.ButtonStyle.secondary,
        row=0,
    )
    showcase_btn = discord.ui.Button(
        label="Showcase", emoji="🖼️",
        style=discord.ButtonStyle.primary if self.active_tab == "showcase" else discord.ButtonStyle.secondary,
        row=0,
    )

    async def _overview(interaction: discord.Interaction):
      if not self._is_owner(interaction):
        return await interaction.response.send_message("❌ Open your own profile to navigate this panel.", ephemeral=True)
      self.active_tab = "overview"
      self._rebuild_controls()
      self.overview_image = self._render_profile_dashboard()
      self.overview_embed.set_image(url="attachment://astrix_profile_dashboard.png")
      files = [discord.File(io.BytesIO(self.overview_image), filename="astrix_profile_dashboard.png")]
      await interaction.response.edit_message(embed=self.overview_embed, attachments=files, view=self)

    async def _showcase(interaction: discord.Interaction):
      if not self._is_owner(interaction):
        return await interaction.response.send_message("❌ Open your own profile to navigate this panel.", ephemeral=True)
      self.active_tab = "showcase"
      self._rebuild_controls()
      embed, files = self._build_showcase()
      await interaction.response.edit_message(embed=embed, attachments=files, view=self)

    overview_btn.callback = _overview
    showcase_btn.callback = _showcase
    self.add_item(overview_btn)
    self.add_item(showcase_btn)

    if self.active_tab == "showcase" and self.requester_id == str(self.target_user.id):
      options = []
      featured = set(self.player.get("profile_showcase", []))
      ordered_entries = sorted(
          self.entries,
          key=lambda entry: str(entry.get("name") or "") not in featured,
      )
      for entry in ordered_entries[:25]:
        name = str(entry.get("name") or "")
        if not name:
          continue
        rarity = str(entry.get("rarity") or "Common")
        options.append(discord.SelectOption(
            label=name[:100], value=name,
            description=f"{entry.get('game', 'HSR')} • {rarity}"[:100],
            default=name in featured,
        ))
      if options:
        select = discord.ui.Select(
            placeholder="Choose up to 3 owned items for your Showcase...",
            options=options, min_values=0, max_values=min(3, len(options)), row=1,
        )

        async def _save_showcase(interaction: discord.Interaction):
          if not self._is_owner(interaction):
            return await interaction.response.send_message("❌ Only the account owner can edit this Showcase.", ephemeral=True)
          selected = interaction.data.get("values", [])[:3]
          data = self.cog._load_saves()
          player = self.cog._get_player(self.requester_id, data)
          owned = set(player.get("completed", []))
          player["profile_showcase"] = [name for name in selected if name in owned][:3]
          await self.cog._save_data(data)
          self.player = player
          self._rebuild_controls()
          embed, files = self._build_showcase()
          await interaction.response.edit_message(embed=embed, attachments=files, view=self)
          await interaction.followup.send("✨ Showcase updated.", ephemeral=True)

        select.callback = _save_showcase
        self.add_item(select)

  def _build_showcase(self) -> tuple[discord.Embed, list[discord.File]]:
    data = self.cog._load_saves()
    target_id = str(self.target_user.id)
    player = self.cog._get_player(target_id, data)
    self.player = player
    featured = list(player.get("profile_showcase", []))[:3]
    embed = discord.Embed(
        title=f"🖼️ {self.target_user.display_name}'s Showcase",
        description="A curated display of owned entries from the Multiverse Museum.",
        color=discord.Color.from_rgb(115, 91, 190),
    )
    embed.set_thumbnail(url=self.target_user.display_avatar.url)
    files: list[discord.File] = []
    panel_file, _ = _panel_discord_file(
        "profile", f"{self.target_user.display_name.upper()}  /  SHOWCASE",
        "A curated display of your most treasured discoveries",
        [f"FEATURED  {len(featured)}/3", "PERSONAL COLLECTION"],
        width=960, filename="astrix_showcase.png",
    )
    files.append(panel_file)
    embed.set_image(url="attachment://astrix_showcase.png")
    if not featured:
      embed.add_field(name="No Featured Items",
                      value="This curator has not selected any showcase entries yet.",
                      inline=False)
      return embed, files

    by_name = {str(e.get("name")): e for e in self.entries}
    for index, name in enumerate(featured, start=1):
      entry = by_name.get(name, {})
      embed.add_field(
          name=f"{index}. {name}",
          value=f"**Game:** {entry.get('game', 'Unknown')} • **Rarity:** {entry.get('rarity', 'Unknown')} • **Type:** {entry.get('section', 'Entry')}",
          inline=False,
      )
    selected_entry = by_name.get(featured[0], {})
    image_path = selected_entry.get("local_image")
    if image_path and os.path.isfile(image_path):
      try:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(image_path))
        files.append(discord.File(image_path, filename=safe_name))
        embed.set_image(url=f"attachment://{safe_name}")
      except Exception:
        pass
    elif selected_entry.get("image_url"):
      embed.set_image(url=selected_entry["image_url"])
    return embed, files


class MuseumHubView(discord.ui.View):
  """Unified entry point for ASTRIX's existing interactive game screens."""

  MENU_OPTIONS = [
      ("profile", "Curator Profile", "🪪", "Your collection, stats and showcase"),
      ("index", "Multiverse Index", "📚", "Browse characters, armaments and relics"),
      ("collection", "My Collection", "🔓", "Owned entries and missing discoveries"),
      ("pull", "Summon", "🎲", "View rates, pity and summon options"),
      ("museum", "Museum", "🏛️", "Manage your exhibition and upgrades"),
      ("shop", "Astral Shop", "🛒", "Browse and manage shop items"),
      ("team", "Team Builder", "👥", "Arrange your active lineup and equipment"),
      ("achievements", "Achievements", "🏅", "Milestones and curator titles"),
  ]

  def __init__(self, cog, user_id: int | str, display_name: str = "Curator"):
    super().__init__(timeout=900)
    self.cog = cog
    self.uid = str(user_id)
    self.display_name = display_name
    self._rebuild_controls()

  def _rebuild_controls(self):
    self.clear_items()
    options = [
        discord.SelectOption(label=label, value=key, emoji=emoji, description=desc)
        for key, label, emoji, desc in self.MENU_OPTIONS
    ]
    select = discord.ui.Select(
        placeholder="Choose an ASTRIX destination...",
        min_values=1, max_values=1, options=options, row=0,
    )

    async def _open_destination(interaction: discord.Interaction):
      if str(interaction.user.id) != self.uid:
        return await interaction.response.send_message(
            "Only the curator who opened this menu can use its navigation.",
            ephemeral=True,
        )
      await interaction.response.defer()
      try:
        data = self.cog._load_saves()
        player = self.cog._get_player(self.uid, data)
        destination = interaction.data.get("values", [""])[0]
        target_view, embed, files = None, None, []

        if destination == "profile":
          total = max(1, len(getattr(self.cog, "artifact_pool", {})))
          completed = list(player.get("completed", []))
          embed = discord.Embed(
              title=f"✦ {interaction.user.display_name}  /  Curator Profile",
              description=(
                  f"**{player.get('equipped_title') or 'Unassigned'}**  •  "
                  f"Level {player.get('museum_lv', 1)} Curator\n"
                  "Your identity, active team and multiverse progress."
              ),
              color=discord.Color.from_rgb(115, 91, 190),
          )
          pool = getattr(self.cog, "artifact_pool", {}) or {}
          entries = []
          for name in completed:
            info = pool.get(name) or {}
            entries.append({
                "name": name, "game": info.get("game", "Unknown"),
                "rarity": info.get("rarity", "Common"),
                "section": info.get("section", "Entry"),
                "local_image": info.get("local_image"),
                "image_url": info.get("image_url"),
            })
          target_view = CuratorProfileView(
              self.cog, self.uid, interaction.user, embed, entries, player
          )
          target_view.add_accessible_summary(embed)
          dashboard = target_view._render_profile_dashboard()
          target_view.overview_image = dashboard
          embed.set_image(url="attachment://astrix_profile_dashboard.png")
          files = [discord.File(io.BytesIO(dashboard), filename="astrix_profile_dashboard.png")]

        elif destination == "index":
          target_view = MuseumIndexView(self.cog, int(self.uid))
          embed, files = target_view.build_payload()

        elif destination == "collection":
          unlocked_chars = self.cog.get_unlocked_characters(player)
          unlocked_arms = self.cog.get_unlocked_armaments(player)
          owned = {
              re.sub(r"[^a-z0-9]", "", str(name).lower())
              for name in unlocked_chars + unlocked_arms
          }
          pool = getattr(self.cog, "artifact_pool", {}) or {}
          entries = []
          for item in getattr(self.cog, "index_entries", []):
            if not isinstance(item, dict) or not item.get("name"):
              continue
            name = str(item["name"]).strip()
            info = pool.get(name) or {}
            section = str(info.get("section") or item.get("section") or "Characters")
            entries.append({
                "name": name, "game": info.get("game") or item.get("game") or "HSR",
                "section": section,
                "rarity": info.get("rarity") or item.get("rarity") or "Common",
                "subtitle": item.get("subtitle") or f"{section} • {name}",
                "lore": item.get("lore") or "",
                "local_image": info.get("local_image") or item.get("local_image"),
                "image_url": info.get("image_url") or item.get("image_url"),
                "is_unlocked": re.sub(r"[^a-z0-9]", "", name.lower()) in owned,
            })
          target_view = UnlockedCollectionView(
              self.cog, requester_id=self.uid, target_user=interaction.user,
              entries=entries, unlocked_chars=unlocked_chars,
              unlocked_arms=unlocked_arms, fragments=player.get("fragments") or {},
          )
          embed, files = target_view.build_payload()

        elif destination == "pull":
          target_view = PullBannerView(self.cog, user_id=int(self.uid))
          embed, files = target_view.build_payload()

        elif destination == "museum":
          target_view = MuseumView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
          )
          embed, files = target_view.build_payload(player=player)

        elif destination == "shop":
          target_view = MuseumShopView(self.cog, int(self.uid), player)
          embed = target_view.build_embed()

        elif destination == "team":
          target_view = TeamView(
              self.cog, int(self.uid), player,
              display_name=interaction.user.display_name,
          )
          embed, files = target_view.build_payload(player=player)

        elif destination == "achievements":
          target_view = AchievementsView(
              int(self.uid), player.get("achievements", []),
              player.get("equipped_title"),
          )
          embed = target_view.build_embed()

        if target_view is None or embed is None:
          raise ValueError("Unknown ASTRIX destination")
        await interaction.message.edit(
            content=None, embed=embed, attachments=files, view=target_view
        )
      except Exception as exc:
        await interaction.followup.send(
            f"Could not open that ASTRIX screen ({type(exc).__name__}). "
            "Run a menu again and choose another section.",
            ephemeral=True,
        )

    select.callback = _open_destination
    self.add_item(select)

  def build_home_embed(self, player: dict) -> discord.Embed:
    total = max(1, len(getattr(self.cog, "artifact_pool", {})))
    completed = len(player.get("completed", []))
    shard_key = self.cog._shard_key() if hasattr(self.cog, "_shard_key") else "shards"
    embed = discord.Embed(
        title="✦ ASTRIX • MULTIVERSE CONTROL CENTER",
        description=(
            f"Welcome back, **{self.display_name}**.\n"
            "Choose a destination from the menu below to open its interactive panel."
        ),
        color=discord.Color.from_rgb(88, 104, 190),
    )
    embed.add_field(
        name="💠 Your Resources",
        value=f"**{int(player.get('coins', 0)):,}** Coins\n**{int(player.get(shard_key, 0)):,}** Astral Shards",
        inline=True,
    )
    embed.add_field(
        name="📚 Collection Progress",
        value=f"**{completed}/{total}** restored • **{completed / total * 100:.1f}%**",
        inline=True,
    )
    embed.add_field(
        name="🏛️ Progression",
        value=f"Museum **Lv.{player.get('museum_lv', 1)}**\nAchievements **{len(player.get('achievements', []))}**",
        inline=True,
    )
    embed.set_footer(text="ASTRIX • One menu for your entire Multiverse journey")
    return embed
