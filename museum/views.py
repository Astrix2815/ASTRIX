import os
import re
import discord
from museum.config import (
    ACHIEVEMENTS,
    GEODE_STONES,
    SHOP_ITEMS,
    TIER_CONFIG,
)


def safe_add_fields(
    embed: discord.Embed,
    title: str,
    lines: list[str],
    inline: bool = False,
):
  if not lines:
    embed.add_field(name=title, value="*None*", inline=inline)
    return

  chunks = []
  cur = ""
  for line in lines:
    line_str = str(line)
    if len(line_str) > 1000:
      line_str = line_str[:997] + "..."
    candidate = f"{cur}\n{line_str}" if cur else line_str
    if len(candidate) > 1020:
      chunks.append(cur)
      cur = line_str
    else:
      cur = candidate
  if cur:
    chunks.append(cur)

  for idx, chunk in enumerate(chunks):
    field_name = title if idx == 0 else f"{title} (cont. {idx + 1})"
    embed.add_field(name=field_name, value=chunk, inline=inline)


class MuseumShopView(discord.ui.View):

  def __init__(self, cog, user_id: int, player: dict):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.selected_id = next(iter(SHOP_ITEMS.keys()), "afk_radar")
    self._rebuild_controls()

  def _rebuild_controls(self):
    self.clear_items()

    options = []
    for item_id, cfg in SHOP_ITEMS.items():
      owned = item_id in self.player.get("owned_items", [])
      cons_cnt = self.player.get("consumables", {}).get(item_id, 0)
      status = (
          f" (x{cons_cnt})"
          if cfg.get("consumable")
          else (" [Owned]" if owned else "")
      )
      label = f"{cfg['name']}{status}"[:100]
      desc = f"{cfg['cost']:,} Coins • {cfg['category']}"[:100]
      options.append(
          discord.SelectOption(
              label=label,
              value=item_id,
              description=desc,
              emoji=cfg.get("emoji"),
              default=(item_id == self.selected_id),
          )
      )

    select = discord.ui.Select(
        placeholder="Choose a Pass, Buff, or Item...",
        options=options[:25],
        row=0,
    )
    select.callback = self._on_select
    self.add_item(select)

    cfg = SHOP_ITEMS.get(self.selected_id, {})
    owned = self.selected_id in self.player.get("owned_items", [])
    cons_cnt = self.player.get("consumables", {}).get(self.selected_id, 0)

    buy_btn = discord.ui.Button(
        label=f"Buy ({cfg.get('cost', 0):,} Coins)",
        style=discord.ButtonStyle.success,
        emoji="🛍️",
        disabled=(
            not cfg.get("consumable") and owned
        ) or (self.player.get("coins", 0) < cfg.get("cost", 0)),
        row=1,
    )
    buy_btn.callback = self._on_buy
    self.add_item(buy_btn)

    if cfg.get("toggleable"):
      enabled = bool(
          self.player.get("item_toggles", {}).get(self.selected_id, True)
      )
      toggle_btn = discord.ui.Button(
          label=f"Toggle: {'ON' if enabled else 'OFF'}",
          style=(
              discord.ButtonStyle.primary if enabled else discord.ButtonStyle.secondary
          ),
          emoji="🔁",
          disabled=not owned,
          row=1,
      )
      toggle_btn.callback = self._on_toggle
      self.add_item(toggle_btn)

    if cfg.get("consumable"):
      use_btn = discord.ui.Button(
          label=f"Use Item ({cons_cnt})",
          style=discord.ButtonStyle.danger,
          emoji="🏮",
          disabled=cons_cnt <= 0,
          row=1,
      )
      use_btn.callback = self._on_use
      self.add_item(use_btn)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a shop` or `/shop` yourself to use this shop menu.",
          ephemeral=True,
      )
      return False
    return True

  def _refresh_player(self):
    data = self.cog._load_saves()
    self.player = self.cog._get_player(self.uid, data)

  def build_embed(self) -> discord.Embed:
    self._refresh_player()
    cfg = SHOP_ITEMS.get(self.selected_id, {})
    owned = self.selected_id in self.player.get("owned_items", [])
    cons_cnt = self.player.get("consumables", {}).get(self.selected_id, 0)
    toggled = bool(
        self.player.get("item_toggles", {}).get(self.selected_id, True)
    )

    if cfg.get("consumable"):
      own_status = f"Consumable Stock: **{cons_cnt}**"
    elif owned:
      own_status = (
          f"Owned (`{'ON' if toggled else 'OFF'}`)"
          if cfg.get("toggleable")
          else "Owned"
      )
    else:
      own_status = "Not Owned"

    embed = discord.Embed(
        title="🛒 ASTRIX — Multiverse Museum Shop",
        description=(
            f"💰 Balance: **{self.player.get('coins', 0):,} Coins**\n"
            "Quick CLI: `a shop buy <id>` • `a shop toggle <id>` • `a shop"
            " use fissure_beacon`"
        ),
        color=discord.Color.gold(),
    )
    embed.add_field(
        name=(
            f"{cfg.get('emoji', '📦')} {cfg.get('name', self.selected_id)}"
            f" (`{self.selected_id}`)"
        ),
        value=(
            f"**Category:** `{cfg.get('category', 'Item')}` • **Price:**"
            f" **{cfg.get('cost', 0):,} Coins** • **Status:** {own_status}\n"
            f"{cfg.get('desc', '')}"
        ),
        inline=False,
    )
    return embed

  async def _on_select(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.selected_id = interaction.data["values"][0]
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )

  async def _on_buy(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    msg = await self.cog.process_shop_buy(
        self.uid, self.selected_id, channel=interaction.channel
    )
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )
    await interaction.followup.send(msg, ephemeral=True)

  async def _on_toggle(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    if self.selected_id not in player.get("owned_items", []):
      return await interaction.response.send_message(
          "❌ You don't own this item yet.", ephemeral=True
      )
    cur = bool(player.get("item_toggles", {}).get(self.selected_id, True))
    player.setdefault("item_toggles", {})[self.selected_id] = not cur
    if self.selected_id == "auto_curate" and not cur:
      self.cog._auto_curate_displays(player)
    await self.cog._save_data(data)
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )

  async def _on_use(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    if self.selected_id != "fissure_beacon":
      return await interaction.response.send_message(
          "❌ Cannot use this item directly.", ephemeral=True
      )
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cnt = player.get("consumables", {}).get("fissure_beacon", 0)
    if cnt <= 0:
      return await interaction.response.send_message(
          "❌ Out of **Fissure Beacon**.", ephemeral=True
      )
    player["consumables"]["fissure_beacon"] = cnt - 1
    await self.cog._save_data(data)
    ev_msg = await self.cog.set_global_event(
        multiplier=2.0,
        hours=2.0,
        name=f"{interaction.user.display_name}'s Geode Fissure",
    )
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )
    await interaction.followup.send(
        f"🏮 Ignited **Fissure Beacon**! ({cnt - 1} left)\n{ev_msg}",
        ephemeral=True,
    )


class MuseumIndexView(discord.ui.View):

  CATEGORY_TABS = [
      ("characters", "Characters", "🧙"),
      ("light_cones", "Light Cones", "⚔️"),
      ("relics", "Relics", "🏺"),
      ("geodes", "Geodes", "💎"),
  ]

  def __init__(self, cog, user_id: int):
    super().__init__(timeout=600)
    self.cog = cog
    self.uid = str(user_id)
    self.cat_key = "characters"
    self.page = 0
    self.per_page = 8
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()

  def get_filtered(self) -> list[dict]:
    if self.cat_key == "geodes":
      return [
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
      if matched:
        return matched

    pool = getattr(self.cog, "artifact_pool", {})
    return [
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

  def _rebuild_controls(self):
    self.clear_items()
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    for idx, (tab_key, label, emoji) in enumerate(self.CATEGORY_TABS):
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
        self.show_detail = False
        self._rebuild_controls()
        emb, fls = self.build_payload()
        await interaction.response.edit_message(
            embed=emb, attachments=fls, view=self
        )

      btn.callback = _switch_tab
      self.add_item(btn)

    prev_btn = discord.ui.Button(
        label="Prev",
        emoji="◀️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page <= 0),
        row=1,
    )
    next_btn = discord.ui.Button(
        label="Next",
        emoji="▶️",
        style=discord.ButtonStyle.secondary,
        disabled=(self.page >= total_pages - 1),
        row=1,
    )
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Detail",
        emoji="🔎",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=1,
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

    embed = discord.Embed(
        title=f"📚 ASTRIX Museum Index — {self.cat_key.replace('_', ' ').title()}",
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

    return embed, files


class AchievementsView(discord.ui.View):

  def __init__(
      self,
      user_id: int,
      unlocked_ids: list[str],
      equipped_title: str | None,
  ):
    super().__init__(timeout=300)
    self.uid = str(user_id)
    self.unlocked = set(unlocked_ids or [])
    self.equipped_title = equipped_title

  def build_embed(self) -> discord.Embed:
    embed = discord.Embed(
        title="🏅 Museum Achievements & Titles",
        description=(
            f"Unlocked: **{len(self.unlocked)}/{len(ACHIEVEMENTS)}** •"
            f" Equipped Title: `{self.equipped_title or 'None'}`\nEquip a"
            " title with `a title <name>`."
        ),
        color=discord.Color.gold(),
    )
    lines = []
    for ach in ACHIEVEMENTS:
      done = ach["id"] in self.unlocked
      status = "✅" if done else "🔒"
      lines.append(
          f"{status} **{ach['name']}** (`{ach['title']}`) — *{ach['buff_text']}*"
          f"\n└ {ach['desc']}"
      )
    safe_add_fields(embed, "Milestones", lines)
    return embed
