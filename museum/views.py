from urllib.parse import quote
import discord
from museum.config import (
    ACHIEVEMENTS,
    GEODE_STONES,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
)

GITHUB_OWNER_REPO = "chillchill1825-png/ASTRIX"
GITHUB_BRANCH = "main"


class MuseumIndexView(discord.ui.View):

  CATEGORY_TABS = [
      ("characters", "Characters", "🧙"),
      ("light_cones", "Light Cones", "⚔️"),
      ("relics", "Relics", "🏺"),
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
    super().__init__(timeout=600)
    self.cog = cog
    self.uid = str(user_id)
    self.cat_key = "characters"
    self.tier_filter = "All"
    self.page = 0
    self.per_page = 8
    self.cursor = 0
    self.show_detail = True
    self._rebuild_controls()

  def _resolve_image_url(self, item: dict) -> str | None:
    if item.get("image_url"):
      return item["image_url"]

    raw_base = (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
    if not raw_base:
      raw_base = (
          f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
      )

    name = (item.get("name") or "").strip()
    if not name:
      return None

    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    game = (item.get("game") or "hsr").strip().lower()
    sec = (item.get("section") or "").strip().lower()

    if game == "hsr":
      if "cone" in sec or "weapon" in sec or self.cat_key == "light_cones":
        folder = "images/hsr/lightcone"
      else:
        folder = "images/hsr/character"
    else:
      folder = f"images/{game}/character"

    for ext in (".png", ".webp", ".jpg", ".jpeg"):
      fname = quote(f"{slug}{ext}")
      return f"{raw_base}/{folder}/{fname}"
    return None

  def get_filtered(self) -> list[dict]:
    if self.cat_key == "geodes":
      base_items = [
          {
              "name": st["name"],
              "game": "EVENT" if st["event_only"] else "CORE",
              "section": "Geodes",
              "rarity": (
                  "Mythic"
                  if st["min_tier"] == "Legendary"
                  else ("Legendary" if st["min_tier"] == "Epic" else "Rare")
              ),
              "subtitle": f"Cost: {st['cost']:,} Coins • Min: {st['min_tier']}",
              "lore": st["desc"],
          }
          for st in GEODE_STONES.values()
      ]
    else:
      entries = getattr(self.cog, "index_entries", None)
      if entries:
        if self.cat_key == "characters":
          sec_filter = {"characters", "character", ""}
        elif self.cat_key == "light_cones":
          sec_filter = {"light cones", "light cone", "weapons", "weapon"}
        else:
          sec_filter = {"relics", "relic", "artifacts", "artifact"}

        matched = [
            e
            for e in entries
            if e.get("section", "Characters").strip().lower() in sec_filter
        ]
        base_items = matched if matched else list(entries)
      else:
        pool = getattr(self.cog, "artifact_pool", {})
        base_items = [
            {
                "name": name,
                "game": info.get("game", "HSR"),
                "section": info.get("section", "Characters"),
                "rarity": info.get("rarity", "Common"),
                "subtitle": info.get("section", "Relic"),
                "lore": f"Restorable {info.get('game', 'HSR')} entry.",
                "local_image": info.get("local_image"),
            }
            for name, info in pool.items()
        ]

    if self.tier_filter != "All":
      base_items = [
          e
          for e in base_items
          if e.get("rarity", "Common").lower() == self.tier_filter.lower()
      ]

    return base_items

  def _rebuild_controls(self):
    self.clear_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    # Row 0: Category tabs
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
        self.cat_key = tk
        self.page = 0
        self.cursor = 0
        self._rebuild_controls()
        emb, fls = self.build_payload()
        await interaction.response.edit_message(
            embed=emb, attachments=fls, view=self
        )

      btn.callback = _switch_tab
      self.add_item(btn)

    # Row 1: Tier filter select (Mythic -> Legendary -> Epic -> Rare -> Common)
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
        row=1,
    )

    async def _on_tier_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.tier_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = self.build_payload()
      await interaction.response.edit_message(
          embed=emb, attachments=fls, view=self
      )

    tier_select.callback = _on_tier_select
    self.add_item(tier_select)

    # Row 2: Entry selector on current page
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
          row=2,
      )

      async def _on_entry_select(interaction: discord.Interaction):
        if not await self._check_owner(interaction):
          return
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        self._rebuild_controls()
        emb, fls = self.build_payload()
        await interaction.response.edit_message(
            embed=emb, attachments=fls, view=self
        )

      entry_select.callback = _on_entry_select
      self.add_item(entry_select)

    # Row 3: Pagination + Detail toggle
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
        label="Hide Detail" if self.show_detail else "Show Detail",
        emoji="🔎",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=3,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.page = max(0, self.page - 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = self.build_payload()
      await interaction.response.edit_message(
          embed=emb, attachments=fls, view=self
      )

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      self._rebuild_controls()
      emb, fls = self.build_payload()
      await interaction.response.edit_message(
          embed=emb, attachments=fls, view=self
      )

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.show_detail = not self.show_detail
      self._rebuild_controls()
      emb, fls = self.build_payload()
      await interaction.response.edit_message(
          embed=emb, attachments=fls, view=self
      )

    prev_btn.callback = _on_prev
    next_btn.callback = _on_next
    detail_btn.callback = _on_detail
    self.add_item(prev_btn)
    self.add_item(next_btn)
    self.add_item(detail_btn)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a index` or `/index` yourself to browse.", ephemeral=True
      )
      return False
    return True

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    tier_badge = f" • Tier: **{self.tier_filter}**" if self.tier_filter != "All" else ""
    embed = discord.Embed(
        title=(
            f"📚 ASTRIX Museum Index — {self.cat_key.replace('_', ' ').title()}"
            f"{tier_badge}"
        ),
        description=(
            f"Showing **{len(chunk)}** of **{len(items)}** entries • Page"
            f" **`{self.page + 1}/{total_pages}`**"
        ),
        color=discord.Color.blurple(),
    )

    lines = []
    for i, item in enumerate(chunk):
      r = item.get("rarity", "Common")
      em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
      mark = "👉 " if i == self.cursor else ""
      lines.append(
          f"{mark}{em} **{item.get('name')}** `[{item.get('game', 'HSR')}]` —"
          f" {item.get('subtitle', '')}"
      )
    safe_add_fields(embed, "Entries", lines)

    files: list[discord.File] = []
    if self.show_detail and chunk:
      cur_item = chunk[self.cursor]
      embed.add_field(
          name=f"🔎 Detail: {cur_item.get('name')}",
          value=(
              f"**Rarity:** {cur_item.get('rarity', 'Common')} •"
              f" **Section:** {cur_item.get('section', 'Characters')}\n"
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
