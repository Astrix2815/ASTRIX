import os
import re
from typing import TYPE_CHECKING
import discord
from museum.config import ACHIEVEMENTS, SHOP_ITEMS, TIER_CONFIG

if TYPE_CHECKING:
  from museum.cog import MuseumGame


def safe_add_fields(
    embed: discord.Embed, title: str, lines: list[str], inline: bool = False
):
  if not lines:
    embed.add_field(name=title, value="*None*", inline=inline)
    return
  chunks, buf = [], ""
  for line in lines:
    if len(buf) + len(line) + 1 > 980:
      chunks.append(buf)
      buf = line
    else:
      buf = f"{buf}\n{line}" if buf else line
  if buf:
    chunks.append(buf)
  for i, chunk in enumerate(chunks):
    embed.add_field(
        name=title if i == 0 else f"{title} ({i + 1})",
        value=chunk,
        inline=inline,
    )


class IndexSearchModal(discord.ui.Modal, title="Search Museum Index"):
  query = discord.ui.TextInput(
      label="Search by Name or Character",
      placeholder="e.g. A Grounded Ascent, Sunday, Firefly...",
      required=True,
      max_length=60,
  )

  def __init__(self, view: "MuseumIndexView"):
    super().__init__()
    self.index_view = view

  async def on_submit(self, interaction: discord.Interaction):
    q = self.query.value.strip().lower()
    entries = self.index_view.get_filtered()
    idx = next(
        (
            i
            for i, e in enumerate(entries)
            if q in e["name"].lower() or q in e.get("subtitle", "").lower()
        ),
        None,
    )
    if idx is None:
      return await interaction.response.send_message(
          f"🔍 No entry matching **`{self.query.value}`** found in current"
          " filter.",
          ephemeral=True,
      )
    self.index_view.page = idx // self.index_view.per_page
    self.index_view.cursor = idx % self.index_view.per_page
    self.index_view.show_detail = False
    self.index_view._rebuild_controls()
    embed, files = self.index_view.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self.index_view
    )


class TierSelect(discord.ui.Select):

  def __init__(self, parent_view: "MuseumIndexView"):
    self.parent_view = parent_view
    tier_defs = [
        ("ALL", "🌈", "Show all rarities"),
        ("Mythic", "🔴", "Mythic tier entries"),
        ("Legendary", "🟡", "Legendary tier entries"),
        ("Epic", "🟣", "Epic tier entries"),
        ("Rare", "🔵", "Rare tier entries"),
        ("Uncommon", "🟢", "Uncommon tier entries"),
        ("Common", "⚪", "Common tier entries"),
    ]
    options = [
        discord.SelectOption(
            label=f"Tier: {t_code}",
            value=t_code,
            description=desc,
            emoji=emo,
            default=(parent_view.tier_filter == t_code),
        )
        for t_code, emo, desc in tier_defs
    ]
    super().__init__(
        placeholder=f"🏷️ Filter by Tier (Current: {parent_view.tier_filter})",
        min_values=1,
        max_values=1,
        options=options,
        row=0,
    )

  async def callback(self, interaction: discord.Interaction):
    if interaction.user.id != self.parent_view.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    self.parent_view.tier_filter = self.values[0]
    self.parent_view.page = 0
    self.parent_view.cursor = 0
    self.parent_view.show_detail = False
    self.parent_view._rebuild_controls()
    embed, files = self.parent_view.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self.parent_view
    )


class EntrySelect(discord.ui.Select):

  def __init__(self, parent_view: "MuseumIndexView"):
    self.parent_view = parent_view
    entries = parent_view.get_filtered()
    start = parent_view.page * parent_view.per_page
    slice_items = entries[start : start + parent_view.per_page]

    if not slice_items:
      options = [
          discord.SelectOption(
              label="No entries in this filter", value="NONE", default=True
          )
      ]
      disabled = True
    else:
      options = []
      for i, item in enumerate(slice_items):
        cfg = TIER_CONFIG.get(item["rarity"], TIER_CONFIG["Common"])
        options.append(
            discord.SelectOption(
                label=f"{item['name']} [{item['game']}]"[:100],
                value=str(i),
                description=(item.get("subtitle") or item["rarity"])[:100],
                emoji=cfg["emoji"],
                default=(i == parent_view.cursor),
            )
        )
      disabled = False

    super().__init__(
        placeholder="🃏 Select an entry to inspect...",
        min_values=1,
        max_values=1,
        options=options[:25],
        disabled=disabled,
        row=1,
    )

  async def callback(self, interaction: discord.Interaction):
    if interaction.user.id != self.parent_view.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    if self.values[0] == "NONE":
      return await interaction.response.defer()
    self.parent_view.cursor = int(self.values[0])
    self.parent_view.show_detail = False
    self.parent_view._rebuild_controls()
    embed, files = self.parent_view.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self.parent_view
    )


class MuseumIndexView(discord.ui.View):
  CATEGORY_TABS = [
      ("characters", "Characters", "👤"),
      ("lightcones", "Light Cones", "🌟"),
      ("relics", "Relics", "🛡️"),
  ]
  GAMES = ["ALL", "HSR", "GI", "WUWA", "ZZZ", "AE"]

  def __init__(self, cog: "MuseumGame", user_id: int):
    super().__init__(timeout=180)
    self.cog = cog
    self.user_id = user_id
    self.cat_key = "characters"
    self.game_idx = 0
    self.tier_filter = "ALL"
    self.page = 0
    self.cursor = 0
    self.per_page = 12
    self.show_detail = False
    self._rebuild_controls()

  def _current_tab(self) -> tuple[str, str, str]:
    for tab in self.CATEGORY_TABS:
      if tab[0] == self.cat_key:
        return tab
    return self.CATEGORY_TABS[0]

  def _matching_sections(self) -> set[str]:
    if self.cat_key == "characters":
      return {"Characters"}
    if self.cat_key == "lightcones":
      return {"Light Cones", "Weapons", "Weapons & Light Cones"}
    return {"Relics", "Artifacts", "Artifacts & Relics"}

  def _rebuild_controls(self):
    self.clear_items()
    self.add_item(TierSelect(self))
    self.add_item(EntrySelect(self))

    for tab_key, tab_label, tab_emoji in self.CATEGORY_TABS:
      is_active = self.cat_key == tab_key
      btn = discord.ui.Button(
          label=tab_label,
          emoji=tab_emoji,
          style=(
              discord.ButtonStyle.primary
              if is_active
              else discord.ButtonStyle.secondary
          ),
          row=2,
      )
      btn.callback = self._make_cat_callback(tab_key)
      self.add_item(btn)

    b_search = discord.ui.Button(
        label="Search", emoji="🔍", style=discord.ButtonStyle.success, row=3
    )
    b_search.callback = self.on_search
    self.add_item(b_search)

    b_game = discord.ui.Button(
        label=f"Game: {self.GAMES[self.game_idx]}",
        emoji="🌐",
        style=discord.ButtonStyle.secondary,
        row=3,
    )
    b_game.callback = self.on_game
    self.add_item(b_game)

    b_prev = discord.ui.Button(
        label="Prev", emoji="◀️", style=discord.ButtonStyle.secondary, row=4
    )
    b_prev.callback = self.on_prev
    self.add_item(b_prev)

    b_next = discord.ui.Button(
        label="Next", emoji="▶️", style=discord.ButtonStyle.secondary, row=4
    )
    b_next.callback = self.on_next
    self.add_item(b_next)

    b_view = discord.ui.Button(
        label="Back" if self.show_detail else "View",
        emoji="🖼️",
        style=discord.ButtonStyle.primary,
        row=4,
    )
    b_view.callback = self.on_view
    self.add_item(b_view)

  def _make_cat_callback(self, target_cat: str):
    async def _callback(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.cat_key = target_cat
      self.page = 0
      self.cursor = 0
      self.show_detail = False
      self._rebuild_controls()
      embed, files = self.build_payload()
      await interaction.response.edit_message(
          embed=embed, attachments=files, view=self
      )

    return _callback

  def get_filtered(self) -> list[dict]:
    allowed_secs = self._matching_sections()
    g_filter = self.GAMES[self.game_idx]
    items = [
        v for v in self.cog.index_entries if v.get("section") in allowed_secs
    ]
    if g_filter != "ALL":
      items = [v for v in items if v.get("game") == g_filter]
    if self.tier_filter != "ALL":
      items = [v for v in items if v.get("rarity") == self.tier_filter]
    items.sort(key=lambda x: x.get("name", ""), reverse=True)
    return items

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    _, sec_name, sec_emoji = self._current_tab()
    g_label = self.GAMES[self.game_idx]
    t_label = self.tier_filter
    entries = self.get_filtered()
    total = len(entries)
    total_pages = max(1, (total + self.per_page - 1) // self.per_page)
    self.page = min(self.page, total_pages - 1)

    if total == 0:
      embed = discord.Embed(
          title=f"{sec_emoji} {sec_name} Index [{g_label} | {t_label}]",
          description="No entries match this filter.",
          color=discord.Color.dark_grey(),
      )
      embed.set_footer(
          text=f"Tab: {sec_name} • Supports .png & .webp in images/<game>/"
      )
      return embed, []

    start = self.page * self.per_page
    slice_items = entries[start : start + self.per_page]
    self.cursor = min(self.cursor, len(slice_items) - 1)

    if self.show_detail:
      item = slice_items[self.cursor]
      cfg = TIER_CONFIG.get(item.get("rarity", "Common"), TIER_CONFIG["Common"])
      embed = discord.Embed(
          title=f"{cfg['emoji']} {item['name']} [{item['game']}]",
          description=(
              f"📖 **Description / Effect:**\n*{item.get('lore') or cfg['lore']}*\n\n"
              f"**Category:** `{sec_name}` (`{item.get('section', sec_name)}`)\n"
              "**Associated Character(s):**"
              f" *{item.get('subtitle', 'Universal')}*"
          ),
          color=cfg["color"],
      )
      embed.add_field(
          name="Tier", value=f"**{item.get('rarity', 'Common')}**", inline=True
      )
      embed.add_field(
          name="Coin Multiplier",
          value=f"**x{cfg['value_bonus']:.2f}**",
          inline=True,
      )

      files: list[discord.File] = []
      local_img = item.get("local_image")
      if local_img and os.path.exists(local_img):
        safe_fname = re.sub(
            r"[^a-zA-Z0-9._-]", "_", os.path.basename(local_img)
        )
        files.append(discord.File(local_img, filename=safe_fname))
        embed.set_image(url=f"attachment://{safe_fname}")
      elif item.get("image_url"):
        embed.set_image(url=item["image_url"])

      embed.set_footer(
          text=f"Tab: {sec_name} • Supports .png & .webp in images/<game>/"
      )
      return embed, files

    lines = []
    for idx, it in enumerate(slice_items):
      cfg = TIER_CONFIG.get(it.get("rarity", "Common"), TIER_CONFIG["Common"])
      ptr = "👉" if idx == self.cursor else "•"
      sub = f" — *{it['subtitle']}*" if it.get("subtitle") else ""
      lines.append(f"{ptr} {cfg['emoji']} **{it['name']}** `[{it['game']}]`{sub}")

    embed = discord.Embed(
        title=f"{sec_emoji} {sec_name} Index [{g_label} | {t_label}]",
        description=(
            f"Total: **{total}** • Game: `{g_label}` • Tier: `{t_label}` •"
            f" Page **{self.page + 1}/{total_pages}**\nUse the **Characters**,"
            " **Light Cones**, and **Relics** buttons below to switch tabs"
            " directly."
        ),
        color=discord.Color.gold(),
    )
    safe_add_fields(
        embed,
        f"📜 Entries ({start + 1}–{start + len(slice_items)} of {total})",
        lines,
    )
    embed.set_footer(
        text=f"Tab: {sec_name} • Supports .png & .webp in images/<game>/"
    )
    return embed, []

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if interaction.user.id != self.user_id:
      await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
      return False
    return True

  async def on_search(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(IndexSearchModal(self))

  async def on_game(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.game_idx = (self.game_idx + 1) % len(self.GAMES)
    self.page = 0
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_prev(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    total_pages = max(
        1, (len(self.get_filtered()) + self.per_page - 1) // self.per_page
    )
    self.page = (self.page - 1) % total_pages
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_next(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    total_pages = max(
        1, (len(self.get_filtered()) + self.per_page - 1) // self.per_page
    )
    self.page = (self.page + 1) % total_pages
    self.cursor = 0
    self.show_detail = False
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )

  async def on_view(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    self.show_detail = not self.show_detail
    self._rebuild_controls()
    embed, files = self.build_payload()
    await interaction.response.edit_message(
        embed=embed, attachments=files, view=self
    )


class ShopBuySelect(discord.ui.Select):

  def __init__(self, parent_view: "MuseumShopView"):
    self.parent_view = parent_view
    items = parent_view.get_category_items()
    options = []
    for item in items[:25]:
      options.append(
          discord.SelectOption(
              label=f"{item['name']} ({item['cost']:,} Coins)"[:100],
              value=item["id"],
              description=f"ID: {item['id']} • {item['category'].upper()}"[:100],
              emoji=item["emoji"],
          )
      )
    super().__init__(
        placeholder="🛒 Select an item to purchase...",
        min_values=1,
        max_values=1,
        options=options,
        row=1,
    )

  async def callback(self, interaction: discord.Interaction):
    if interaction.user.id != self.parent_view.user_id:
      return await interaction.response.send_message(
          "This shop menu belongs to someone else.", ephemeral=True
      )
    result_msg = await self.parent_view.cog.process_shop_buy(
        str(interaction.user.id), self.values[0], channel=interaction.channel
    )
    data = self.parent_view.cog._load_saves()
    self.parent_view.player = self.parent_view.cog._get_player(
        str(interaction.user.id), data
    )
    await interaction.response.send_message(result_msg, ephemeral=True)
    embed = self.parent_view.build_embed()
    await interaction.message.edit(embed=embed, view=self.parent_view)


class MuseumShopView(discord.ui.View):
  TABS = [
      ("pass", "Passes", "🎟️"),
      ("buff", "Buffs", "🍀"),
      ("item", "Items", "🏮"),
  ]

  def __init__(self, cog: "MuseumGame", user_id: int, player: dict):
    super().__init__(timeout=180)
    self.cog = cog
    self.user_id = user_id
    self.player = player
    self.cat_key = "pass"
    self._rebuild_controls()

  def get_category_items(self) -> list[dict]:
    return [v for v in SHOP_ITEMS.values() if v["category"] == self.cat_key]

  def _rebuild_controls(self):
    self.clear_items()
    for key, label, emo in self.TABS:
      btn = discord.ui.Button(
          label=label,
          emoji=emo,
          style=(
              discord.ButtonStyle.primary
              if self.cat_key == key
              else discord.ButtonStyle.secondary
          ),
          row=0,
      )
      btn.callback = self._make_tab_cb(key)
      self.add_item(btn)
    self.add_item(ShopBuySelect(self))

  def _make_tab_cb(self, key: str):
    async def _cb(interaction: discord.Interaction):
      if interaction.user.id != self.user_id:
        return await interaction.response.send_message(
            "This shop menu belongs to someone else.", ephemeral=True
        )
      self.cat_key = key
      data = self.cog._load_saves()
      self.player = self.cog._get_player(str(self.user_id), data)
      self._rebuild_controls()
      await interaction.response.edit_message(
          embed=self.build_embed(), view=self
      )

    return _cb

  def build_embed(self) -> discord.Embed:
    owned_perms = set(self.player.get("owned_items", []))
    toggles = self.player.get("item_toggles", {})
    inv_items = self.player.get("consumables", {})
    items = self.get_category_items()

    tab_title = dict((k, f"{emo} {lbl}") for k, lbl, emo in self.TABS)[
        self.cat_key
    ]
    lines = []
    for it in items:
      iid = it["id"]
      if it.get("consumable"):
        cnt = inv_items.get(iid, 0)
        status = f"Owned: **{cnt}**"
      elif iid in owned_perms:
        if it.get("toggleable"):
          on = toggles.get(iid, True)
          status = "✅ Owned • " + ("`ON`" if on else "`OFF`")
        else:
          status = "✅ Owned (Active)"
      else:
        status = f"💰 **{it['cost']:,} Coins**"

      lines.append(
          f"{it['emoji']} **{it['name']}** (`{iid}`) — {status}\n┗ {it['desc']}"
      )

    embed = discord.Embed(
        title=f"🛒 ASTRIX Museum Shop — {tab_title}",
        description=(
            f"Balance: **{self.player.get('coins', 0):,} Coins**\n"
            "Buy via menu or commands: `a shop buy <id>` • `a shop toggle"
            " <id>` • `a shop use <id>`"
        ),
        color=discord.Color.gold(),
    )
    safe_add_fields(embed, "Available Offerings", lines)
    return embed


class AchievementsView(discord.ui.View):

  def __init__(
      self, user_id: int, unlocked: list[str], equipped_title: str | None
  ):
    super().__init__(timeout=120)
    self.user_id = user_id
    self.unlocked = set(unlocked)
    self.equipped_title = equipped_title
    self.page = 0
    self.per_page = 6
    self.total_pages = (len(ACHIEVEMENTS) + self.per_page - 1) // self.per_page

  def build_embed(self) -> discord.Embed:
    start = self.page * self.per_page
    chunk = ACHIEVEMENTS[start : start + self.per_page]
    lines = []
    for ach in chunk:
      is_done = ach["id"] in self.unlocked
      status = "✅" if is_done else "🔒"
      eq = " **[EQUIPPED]**" if self.equipped_title == ach["title"] else ""
      lines.append(
          f"{status} {ach['icon']} **{ach['name']}** — Title:"
          f" `{ach['title']}`{eq}\n┗ *{ach['desc']}* | Buff:"
          f" **{ach['buff_text']}** (`+{ach['reward_coins']:,}🪙`)"
      )

    embed = discord.Embed(
        title=(
            f"🏆 Museum Achievements & Titles"
            f" ({len(self.unlocked)}/{len(ACHIEVEMENTS)})"
        ),
        description=(
            "Equip any unlocked title with `a title <title_name>` to activate"
            " its passive stat buff!"
        ),
        color=discord.Color.gold(),
    )
    safe_add_fields(embed, f"Page {self.page + 1}/{self.total_pages}", lines)
    return embed

  @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
  async def prev_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    self.page = (self.page - 1) % self.total_pages
    await interaction.response.edit_message(embed=self.build_embed(), view=self)

  @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
  async def next_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if interaction.user.id != self.user_id:
      return await interaction.response.send_message(
          "This menu belongs to someone else.", ephemeral=True
      )
    self.page = (self.page + 1) % self.total_pages
    await interaction.response.edit_message(embed=self.build_embed(), view=self)
