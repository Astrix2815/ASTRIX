import io
import os
import re
from urllib.request import Request, urlopen
import discord
from museum.config import (
    ACHIEVEMENTS,
    GEODE_STONES,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
)
from PIL import Image, ImageDraw, ImageFont, ImageOps

try:
  from museum.abilities import (
      compute_team_loadout_buffs as _compute_team_loadout_buffs,
      evaluate_slot_loadout as _evaluate_slot_loadout,
      format_character_display_name as _format_character_display_name,
      get_character_ability as _get_character_ability,
  )
except Exception:
  _compute_team_loadout_buffs = None
  _evaluate_slot_loadout = None
  _format_character_display_name = None
  _get_character_ability = None

DEFAULT_FALLBACK_CHARACTERS = [
    "Sunday",
    "Robin",
    "Saber",
    "Firefly",
    "Silver Wolf",
    "Jing Yuan",
    "Hu Tao",
    "The Herta",
]

ARMAMENT_SECTIONS = frozenset({
    "armaments",
    "weapons",
    "light cones",
    "lightcones",
    "w-engines",
    "wengines",
    "signature",
    "signatures",
})

_REMOTE_IMG_BYTES_CACHE: dict[str, bytes] = {}
_REMOTE_IMG_FAIL_CACHE: set[str] = set()


def _load_pil_font(size: int, bold: bool = False):
  candidates = []
  if bold:
    candidates.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
    ])
  else:
    candidates.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
    ])
  for path in candidates:
    if os.path.isfile(path):
      try:
        return ImageFont.truetype(path, size=size)
      except Exception:
        pass
  return ImageFont.load_default()


def _wrap_text_to_width(
    draw, text: str, font, max_w: int, max_lines: int = 4
) -> list[str]:
  txt = " ".join((text or "").split()).strip()
  if not txt or max_lines <= 0:
    return []

  words = txt.split(" ")
  lines: list[str] = []
  cur = ""
  truncated = False

  for w in words:
    trial = f"{cur} {w}".strip() if cur else w
    box = draw.textbbox((0, 0), trial, font=font)
    if (box[2] - box[0]) <= max_w:
      cur = trial
    else:
      if cur:
        lines.append(cur)
        if len(lines) >= max_lines:
          truncated = True
          break
        cur = w
      else:
        clipped = w
        while clipped:
          c_box = draw.textbbox((0, 0), clipped + "…", font=font)
          if (c_box[2] - c_box[0]) <= max_w or len(clipped) <= 1:
            break
          clipped = clipped[:-1]
        lines.append(clipped + ("…" if len(w) > 1 else ""))
        if len(lines) >= max_lines:
          truncated = True
          cur = ""
          break
        cur = ""

  if not truncated and cur:
    lines.append(cur)

  if len(lines) > max_lines:
    lines = lines[:max_lines]
    truncated = True

  if truncated and lines:
    last = lines[-1].rstrip("…")
    while last:
      t_box = draw.textbbox((0, 0), last + "…", font=font)
      if (t_box[2] - t_box[0]) <= max_w or len(last) <= 1:
        break
      last = last[:-1]
    lines[-1] = (last + "…") if last else "…"

  return lines


def _fetch_remote_bytes(url: str) -> bytes | None:
  if not url or not url.startswith(("http://", "https://")):
    return None
  if url in _REMOTE_IMG_BYTES_CACHE:
    return _REMOTE_IMG_BYTES_CACHE[url]
  if url in _REMOTE_IMG_FAIL_CACHE:
    return None
  try:
    req = Request(url, headers={"User-Agent": "ASTRIX-Bot/1.0"})
    with urlopen(req, timeout=1.5) as resp:
      if resp.status == 200:
        data = resp.read()
        if data:
          if len(_REMOTE_IMG_BYTES_CACHE) >= 64:
            _REMOTE_IMG_BYTES_CACHE.clear()
          _REMOTE_IMG_BYTES_CACHE[url] = data
          return data
  except Exception:
    _REMOTE_IMG_FAIL_CACHE.add(url)
  return None


def _open_entry_art(entry: dict) -> Image.Image | None:
  img_path = entry.get("image_path")
  if img_path and os.path.isfile(img_path):
    try:
      with Image.open(img_path) as src:
        return src.convert("RGB")
    except Exception:
      pass

  img_url = entry.get("image_url")
  if isinstance(img_url, str) and img_url.startswith(("http://", "https://")):
    raw = _fetch_remote_bytes(img_url)
    if raw:
      try:
        with Image.open(io.BytesIO(raw)) as src:
          return src.convert("RGB")
      except Exception:
        pass
  return None


def _render_clean_team_banner(banner_entries: list[dict]) -> bytes:
  card_w, card_h = 340, 430
  gap = 20
  pad_x, pad_y = 24, 24
  total_w = pad_x * 2 + card_w * 4 + gap * 3
  total_h = pad_y * 2 + card_h

  bg_color = (17, 16, 24, 255)
  panel_color = (28, 25, 37, 255)
  empty_panel_color = (22, 20, 30, 255)
  accent_selected = (113, 104, 232, 255)
  text_primary = (217, 214, 229, 255)
  text_secondary = (176, 173, 196, 255)
  text_muted = (128, 126, 148, 255)

  canvas = Image.new("RGBA", (total_w, total_h), bg_color)
  draw = ImageDraw.Draw(canvas)

  f_badge = _load_pil_font(16, bold=True)
  f_title = _load_pil_font(24, bold=True)
  f_sub = _load_pil_font(17, bold=True)
  f_body = _load_pil_font(17, bold=False)
  f_plus = _load_pil_font(34, bold=True)

  rarity_colors = {
      "Mythic": (255, 196, 61, 255),
      "Legendary": (113, 104, 232, 255),
      "Epic": (122, 184, 255, 255),
      "Rare": (94, 226, 178, 255),
      "Uncommon": (110, 214, 128, 255),
      "Common": (156, 166, 188, 255),
  }

  for idx in range(4):
    entry = banner_entries[idx] if idx < len(banner_entries) else {"empty": True}
    x0 = pad_x + idx * (card_w + gap)
    y0 = pad_y
    x1 = x0 + card_w
    y1 = y0 + card_h

    is_empty = bool(entry.get("empty"))
    is_selected = bool(entry.get("selected"))
    rarity = entry.get("rarity", "Common")
    border_color = (
        accent_selected
        if is_selected
        else rarity_colors.get(rarity, rarity_colors["Common"])
    )

    if is_empty:
      empty_h = 230
      ey1 = y0 + empty_h
      draw.rounded_rectangle(
          [x0, y0, x1, ey1],
          radius=16,
          fill=empty_panel_color,
          outline=accent_selected if is_selected else (48, 46, 66, 255),
          width=3 if is_selected else 2,
      )
      plus_txt = "+"
      slot_txt = (
          f"Slot {idx + 1} · Selected" if is_selected else f"Slot {idx + 1} · Empty"
      )
      p_box = draw.textbbox((0, 0), plus_txt, font=f_plus)
      s_box = draw.textbbox((0, 0), slot_txt, font=f_sub)
      draw.text(
          (x0 + (card_w - (p_box[2] - p_box[0])) // 2, y0 + empty_h // 2 - 38),
          plus_txt,
          fill=accent_selected if is_selected else text_muted,
          font=f_plus,
      )
      draw.text(
          (x0 + (card_w - (s_box[2] - s_box[0])) // 2, y0 + empty_h // 2 + 8),
          slot_txt,
          fill=text_primary if is_selected else text_muted,
          font=f_sub,
      )
      continue

    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=16,
        fill=panel_color,
        outline=border_color,
        width=3 if is_selected else 2,
    )

    art_pad = 12
    art_x0 = x0 + art_pad
    art_y0 = y0 + art_pad
    art_w = card_w - art_pad * 2
    art_h = 264

    art_placed = False
    rgb_src = _open_entry_art(entry)
    if rgb_src is not None:
      try:
        fitted = ImageOps.fit(
            rgb_src,
            (art_w, art_h),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.2),
        )
        mask = Image.new("L", (art_w, art_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, art_w, art_h], radius=12, fill=255
        )
        canvas.paste(fitted, (art_x0, art_y0), mask)
        art_placed = True
      except Exception:
        art_placed = False
      finally:
        rgb_src.close()

    if not art_placed:
      draw.rounded_rectangle(
          [art_x0, art_y0, art_x0 + art_w, art_y0 + art_h],
          radius=12,
          fill=(38, 36, 52, 255),
      )

    badge_txt = (
        f"SELECTED • SLOT {idx + 1}"
        if is_selected
        else f"SLOT {idx + 1} • {entry.get('game', 'HSR')}"
    )
    b_box = draw.textbbox((0, 0), badge_txt, font=f_badge)
    bw = b_box[2] - b_box[0] + 16
    bh = b_box[3] - b_box[1] + 10
    draw.rounded_rectangle(
        [art_x0 + 8, art_y0 + 8, art_x0 + 8 + bw, art_y0 + 8 + bh],
        radius=7,
        fill=bg_color,
    )
    draw.text(
        (art_x0 + 16, art_y0 + 12),
        badge_txt,
        fill=border_color,
        font=f_badge,
    )

    cur_y = art_y0 + art_h + 12
    max_txt_w = card_w - 28

    for nl in _wrap_text_to_width(
        draw, entry.get("name", ""), f_title, max_txt_w, max_lines=1
    ):
      draw.text((x0 + 14, cur_y), nl, fill=text_primary, font=f_title)
      cur_y += 30

    arm_name = (entry.get("armament") or "").strip()
    if arm_name:
      for al in _wrap_text_to_width(
          draw, f"⚔ {arm_name}", f_sub, max_txt_w, max_lines=1
      ):
        draw.text((x0 + 14, cur_y), al, fill=accent_selected, font=f_sub)
        cur_y += 23

    ab_desc = (entry.get("ability_desc") or "").strip()
    if ab_desc:
      rem_h = max(0, (y1 - 12) - cur_y)
      max_desc_lines = max(1, min(3, rem_h // 22))
      for dl in _wrap_text_to_width(
          draw, ab_desc, f_body, max_txt_w, max_lines=max_desc_lines
      ):
        draw.text((x0 + 14, cur_y), dl, fill=text_secondary, font=f_body)
        cur_y += 22

  out = io.BytesIO()
  canvas.convert("RGB").save(out, format="PNG", optimize=True)
  return out.getvalue()


if "safe_add_fields" not in globals():

  def safe_add_fields(
      embed: discord.Embed, name: str, lines: list[str], inline: bool = False
  ):
    if not lines:
      embed.add_field(name=name, value="*None*", inline=inline)
      return
    chunks: list[str] = []
    cur = ""
    for line in lines:
      candidate = f"{cur}\n{line}" if cur else line
      if len(candidate) > 1000:
        if cur:
          chunks.append(cur)
        cur = line[:1000]
      else:
        cur = candidate
    if cur:
      chunks.append(cur)
    for idx, chunk in enumerate(chunks):
      title = name if idx == 0 else f"{name} (cont.)"
      embed.add_field(name=title, value=chunk, inline=inline)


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


if "format_character_display_name" not in globals():

  def format_character_display_name(name: str) -> str:
    if callable(_format_character_display_name):
      try:
        return _format_character_display_name(name)
      except Exception:
        pass
    return (name or "").strip()


if "get_character_ability" not in globals():

  def get_character_ability(name: str) -> dict:
    if callable(_get_character_ability):
      try:
        res = _get_character_ability(name)
        if isinstance(res, dict):
          return res
      except Exception:
        pass
    return {"name": "Field Buff", "desc": "Boosts expedition output."}


if "evaluate_slot_loadout" not in globals():

  def evaluate_slot_loadout(member_name: str, wep_name: str | None) -> dict:
    if callable(_evaluate_slot_loadout):
      try:
        res = _evaluate_slot_loadout(member_name, wep_name)
        if isinstance(res, dict):
          return res
      except Exception:
        pass
    return {"label": "Equipped" if wep_name else "None"}


if "compute_team_loadout_buffs" not in globals():

  def compute_team_loadout_buffs(team: list[str], eq_map: dict) -> dict:
    if callable(_compute_team_loadout_buffs):
      try:
        res = _compute_team_loadout_buffs(team, eq_map)
        if isinstance(res, dict):
          return res
      except Exception:
        pass
    return {
        "coin_mult": 0.0,
        "luck_mult": 0.0,
        "synergy_flat": 0.0,
        "extra_drop": 0,
    }


if "_find_image_file_by_stems" not in globals():

  def _find_image_file_by_stems(name: str, game: str = "HSR") -> str | None:
    slug = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    g_slug = re.sub(r"[^a-z0-9]", "", (game or "").lower())
    search_dirs = [
        f"assets/{g_slug}",
        f"images/{g_slug}",
        "assets/characters",
        "images/characters",
        "assets",
        "images",
    ]
    exts = (".png", ".jpg", ".jpeg", ".webp")
    for folder in search_dirs:
      if not os.path.isdir(folder):
        continue
      for root, _, files in os.walk(folder):
        for fn in files:
          low = fn.lower()
          if low.endswith(exts):
            stem = re.sub(r"[^a-z0-9]", "", os.path.splitext(low)[0])
            if stem == slug or (slug and slug in stem):
              return os.path.join(root, fn)
    return None


if "find_local_character_art" not in globals():

  def find_local_character_art(name: str, info: dict | None = None) -> str | None:
    local_img = (info or {}).get("local_image")
    if local_img and os.path.isfile(local_img):
      return local_img
    return _find_image_file_by_stems(name, (info or {}).get("game", "HSR"))


if "find_character_art" not in globals():

  def find_character_art(name: str, info: dict | None = None) -> str | None:
    return find_local_character_art(name, info)


if "resolve_character_art_url" not in globals():

  def resolve_character_art_url(
      name: str, info: dict | None = None, cog=None
  ) -> str | None:
    url = (info or {}).get("image_url") or (info or {}).get("art_url")
    if isinstance(url, str) and url.startswith(("http://", "https://")):
      return url
    return None


if "render_team_banner" not in globals():

  def render_team_banner(banner_entries: list[dict], max_slots: int = 4) -> bytes:
    return _render_clean_team_banner((banner_entries or [])[:max_slots])


class MuseumView(discord.ui.View):

  def __init__(
      self, cog, user_id: int, player: dict, display_name: str = "Curator"
  ):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.display_name = display_name

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a museum` yourself to manage your own museum.",
          ephemeral=True,
      )
      return False
    return True

  def build_payload(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    p = player or self.player
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    displayed = [x for x in (p.get("displayed") or []) if isinstance(x, str)]
    max_slots = int(p.get("museum_lv", 1)) + 2
    synergy = (
        self.cog._compute_synergy(p)
        if hasattr(self.cog, "_compute_synergy")
        else 1.0
    )

    embed = discord.Embed(
        title=f"🏛️ {self.display_name}'s Multiverse Museum",
        description=(
            f"Level: **Lv.{p.get('museum_lv', 1)}** • Slots:"
            f" **{len(displayed)}/{max_slots}** • Synergy:"
            f" **x{synergy:.2f}** • Coins: **{int(p.get('coins', 0)):,}**"
        ),
        color=discord.Color.blurple(),
    )
    if displayed:
      lines = []
      for idx, name in enumerate(displayed[:max_slots], start=1):
        info = pool.get(name, {})
        r = info.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        lines.append(
            f"`#{idx}` {em} **{name}** `[{info.get('game', 'HSR')} • {r}]`"
        )
      safe_add_fields(embed, "🏺 Displayed Relics", lines)
    else:
      embed.add_field(
          name="🏺 Displayed Relics",
          value=(
              "*No relics displayed yet.* Use `a museum auto` or `a pull` to"
              " collect relics."
          ),
          inline=False,
      )
    return embed, []

  @discord.ui.button(
      label="Auto Curate", style=discord.ButtonStyle.primary, emoji="✨"
  )
  async def btn_auto(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    data = self.cog._load_saves()
    p = self.cog._get_player(self.uid, data)
    if hasattr(self.cog, "_auto_curate_displays"):
      self.cog._auto_curate_displays(p)
    self.player = p
    await self.cog._save_data(data)
    emb, fls = self.build_payload(player=p)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  @discord.ui.button(
      label="Upgrade (+1 Lv)", style=discord.ButtonStyle.success, emoji="⬆️"
  )
  async def btn_upgrade(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    data = self.cog._load_saves()
    p = self.cog._get_player(self.uid, data)
    cost = int(p.get("museum_lv", 1)) * 1000
    if int(p.get("coins", 0)) < cost:
      return await interaction.response.send_message(
          f"❌ Need **{cost:,} Coins** to upgrade Museum (Balance:"
          f" **{int(p.get('coins', 0)):,}**).",
          ephemeral=True,
      )
    await interaction.response.defer()
    p["coins"] = int(p.get("coins", 0)) - cost
    p["museum_lv"] = int(p.get("museum_lv", 1)) + 1
    if hasattr(self.cog, "_auto_curate_displays"):
      self.cog._auto_curate_displays(p)
    self.player = p
    await self.cog._save_data(data)
    emb, fls = self.build_payload(player=p)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  @discord.ui.button(
      label="Refresh", style=discord.ButtonStyle.secondary, emoji="🔄"
  )
  async def btn_refresh(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    data = self.cog._load_saves()
    p = self.cog._get_player(self.uid, data)
    self.player = p
    emb, fls = self.build_payload(player=p)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)


class MuseumShopView(discord.ui.View):

  def __init__(self, cog, user_id: int, player: dict):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player

  def build_embed(self) -> discord.Embed:
    coins = int(self.player.get("coins", 0))
    owned = set(self.player.get("owned_items") or [])
    cons = self.player.get("consumables") or {}
    embed = discord.Embed(
        title="🛒 Multiverse Museum Shop",
        description=(
            f"Balance: **{coins:,} Coins**\nBuy with `a shop buy <id> [qty]`"
            " • Toggle with `a shop toggle <id>` • Use with `a shop use"
            " fissure_beacon`."
        ),
        color=discord.Color.teal(),
    )
    lines = []
    for k, it in SHOP_ITEMS.items():
      if it.get("consumable"):
        status = f"Owned: **{int(cons.get(k, 0))}**"
      else:
        status = "✅ Owned" if k in owned else "Available"
      lines.append(
          f"{it.get('emoji', '🔹')} **{it.get('name', k)}** (`{k}`) —"
          f" **{int(it.get('cost', 0)):,} Coins** • {status}\n└"
          f" {it.get('desc', '')}"
      )
    safe_add_fields(embed, "Passes, Buffs & Items", lines)
    return embed


class PullBannerView(discord.ui.View):
  SINGLE_COST = 250
  PITY_CAP = 30

  def __init__(
      self,
      cog,
      user_id: int,
      player: dict,
      last_summary: str | None = None,
  ):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.last_summary = last_summary

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a pull` yourself to open Supply Crates.",
          ephemeral=True,
      )
      return False
    return True

  def build_embed(self) -> discord.Embed:
    coins = int(self.player.get("coins", 0))
    pity = int(self.player.get("pity", 0))
    embed = discord.Embed(
        title="📦 Astral Supply Crate Banner",
        description=(
            f"Cost: **{self.SINGLE_COST} Coins / pull** • Pity:"
            f" **{pity}/{self.PITY_CAP}** • Balance: **{coins:,} Coins**"
        ),
        color=discord.Color.purple(),
    )
    if self.last_summary:
      safe_add_fields(
          embed, "🎲 Latest Pull Summary", self.last_summary.splitlines()
      )
    return embed

  async def _do_pull(self, interaction: discord.Interaction, count: int):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    res = await self.cog.run_supply_pull(self.uid, count=count)
    if res.get("error"):
      self.player = res.get("player") or self.player
      await interaction.followup.send(res["error"], ephemeral=True)
      return
    self.player = res.get("player") or self.player
    self.last_summary = res.get("summary")
    await interaction.message.edit(embed=res["embed"], view=self)

  @discord.ui.button(label="Pull x1", style=discord.ButtonStyle.secondary)
  async def pull_1(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self._do_pull(interaction, 1)

  @discord.ui.button(label="Pull x10", style=discord.ButtonStyle.primary)
  async def pull_10(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self._do_pull(interaction, 10)

  @discord.ui.button(label="Pull x50", style=discord.ButtonStyle.success)
  async def pull_50(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self._do_pull(interaction, 50)


class _IndexNameSearchModal(discord.ui.Modal, title="Search Museum Index by Name"):
  query_input = discord.ui.TextInput(
      label="Name / Keyword",
      placeholder="e.g. Black Swan, Excalibur, Geode...",
      required=True,
      max_length=80,
  )

  def __init__(self, index_view: "MuseumIndexView"):
    super().__init__()
    self.index_view = index_view
    if index_view.search_query:
      self.query_input.default = index_view.search_query

  async def on_submit(self, interaction: discord.Interaction):
    await interaction.response.defer()
    self.index_view.search_query = self.query_input.value.strip()
    self.index_view.page = 0
    self.index_view.cursor = 0
    emb, fls = self.index_view.build_payload()
    await interaction.message.edit(embed=emb, attachments=fls, view=self.index_view)


class MuseumIndexView(discord.ui.View):
  CATEGORY_TABS = [
      ("characters", "Characters", "👤"),
      ("armaments", "Armaments", "⚔️"),
      ("relics", "Relics", "🏺"),
      ("geodes", "Geodes", "💎"),
  ]

  def __init__(self, cog, user_id: int):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.cat_key = "characters"
    self.game_filter = "ALL"
    self.tier_filter = "ALL"
    self.search_query = ""
    self.page = 0
    self.cursor = 0
    self.per_page = 8
    self.show_detail = False
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a index` yourself.", ephemeral=True
      )
      return False
    return True

  def _all_entries_for_category(self) -> list[dict]:
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    entries = getattr(self.cog, "index_entries", []) or []

    if self.cat_key == "geodes":
      return [
          {
              "name": st.get("name", k),
              "game": "EVENT" if st.get("event_only") else "ALL",
              "section": "Geodes",
              "rarity": "Legendary" if st.get("event_only") else "Epic",
              "subtitle": f"Cost: {int(st.get('cost', 0)):,} Coins",
              "lore": st.get("desc", ""),
          }
          for k, st in (GEODE_STONES or {}).items()
      ]

    sec_map = {
        "characters": {"characters"},
        "armaments": ARMAMENT_SECTIONS,
        "relics": {"relics", "curios", "artifacts"},
    }
    allowed = sec_map.get(self.cat_key, {"characters"})

    matched = [
        dict(e)
        for e in entries
        if str(e.get("section") or "Characters").lower() in allowed
    ]
    if matched:
      return matched

    return [
        {
            "name": name,
            "game": info.get("game", "HSR"),
            "section": info.get("section", "Characters"),
            "rarity": info.get("rarity", "Common"),
            "subtitle": info.get("game", "HSR"),
            "lore": f"{name} ({info.get('game', 'HSR')})",
            "local_image": info.get("local_image"),
            "image_url": info.get("image_url"),
        }
        for name, info in pool.items()
        if str(info.get("section") or "Characters").lower() in allowed
    ]

  def _available_games(self, base_items: list[dict]) -> list[str]:
    found = []
    for it in base_items:
      g = str(it.get("game") or "").strip()
      if g and g.upper() not in {x.upper() for x in found}:
        found.append(g)
    return found[:20]

  def _available_tiers(self, base_items: list[dict]) -> list[str]:
    present = {
        str(it.get("rarity") or "Common").strip() for it in base_items
    }
    ordered = [t for t in (TIER_ORDER or []) if t in present]
    extras = sorted(t for t in present if t not in set(ordered))
    return (ordered + extras)[:20]

  def get_filtered(self) -> list[dict]:
    items = self._all_entries_for_category()

    if self.game_filter != "ALL":
      items = [
          it
          for it in items
          if str(it.get("game") or "").upper() == self.game_filter.upper()
      ]

    if self.tier_filter != "ALL":
      items = [
          it
          for it in items
          if str(it.get("rarity") or "Common").lower()
          == self.tier_filter.lower()
      ]

    q = (self.search_query or "").strip().lower()
    if q:
      items = [
          it
          for it in items
          if q in str(it.get("name") or "").lower()
          or q in str(it.get("lore") or "").lower()
          or q in str(it.get("subtitle") or "").lower()
      ]

    return items

  def _rebuild_controls(self):
    self.clear_items()
    base_items = self._all_entries_for_category()

    # Row 0: Category (Character / Armament / Relics / Geode)
    cat_opts = []
    for key, lbl, em in self.CATEGORY_TABS:
      cat_opts.append(
          discord.SelectOption(
              label=f"{em} {lbl}"[:100],
              value=key,
              default=(self.cat_key == key),
          )
      )
    cat_select = discord.ui.Select(
        placeholder="Category: Character / Armament / Relics / Geode...",
        options=cat_opts,
        row=0,
    )

    async def _on_cat_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.cat_key = interaction.data["values"][0]
      self.game_filter = "ALL"
      self.tier_filter = "ALL"
      self.page = 0
      self.cursor = 0
      emb, fls = self.build_payload()
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    cat_select.callback = _on_cat_select
    self.add_item(cat_select)

    # Row 1: Game Filter
    games = self._available_games(base_items)
    game_opts = [
        discord.SelectOption(
            label="🌐 All Games",
            value="ALL",
            default=(self.game_filter == "ALL"),
        )
    ]
    for g in games[:24]:
      game_opts.append(
          discord.SelectOption(
              label=f"🎮 {g}"[:100],
              value=g[:100],
              default=(self.game_filter.upper() == g.upper()),
          )
      )
    game_select = discord.ui.Select(
        placeholder="Filter by Game...",
        options=game_opts,
        row=1,
    )

    async def _on_game_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      emb, fls = self.build_payload()
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    game_select.callback = _on_game_select
    self.add_item(game_select)

    # Row 2: Tier Filter
    tiers = self._available_tiers(base_items)
    tier_opts = [
        discord.SelectOption(
            label="⭐ All Tiers",
            value="ALL",
            default=(self.tier_filter == "ALL"),
        )
    ]
    for t in tiers[:24]:
      em = TIER_CONFIG.get(t, TIER_CONFIG["Common"])["emoji"]
      tier_opts.append(
          discord.SelectOption(
              label=f"{em} {t}"[:100],
              value=t[:100],
              default=(self.tier_filter.lower() == t.lower()),
          )
      )
    tier_select = discord.ui.Select(
        placeholder="Filter by Tier...",
        options=tier_opts,
        row=2,
    )

    async def _on_tier_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      await interaction.response.defer()
      self.tier_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      emb, fls = self.build_payload()
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    tier_select.callback = _on_tier_select
    self.add_item(tier_select)

    # Row 3: Action Buttons + Name Search Modal
    prev_btn = discord.ui.Button(
        label="Prev Page", style=discord.ButtonStyle.secondary, emoji="◀️", row=3
    )
    next_btn = discord.ui.Button(
        label="Next Page", style=discord.ButtonStyle.secondary, emoji="▶️", row=3
    )
    search_btn = discord.ui.Button(
        label="Search Name", style=discord.ButtonStyle.primary, emoji="🔎", row=3
    )
    detail_btn = discord.ui.Button(
        label="Detail", style=discord.ButtonStyle.secondary, emoji="🖼️", row=3
    )
    reset_btn = discord.ui.Button(
        label="Reset", style=discord.ButtonStyle.danger, emoji="♻️", row=3
    )

    prev_btn.callback = self.btn_prev
    next_btn.callback = self.btn_next
    search_btn.callback = self.btn_search
    detail_btn.callback = self.btn_detail
    reset_btn.callback = self.btn_reset

    for b in (prev_btn, next_btn, search_btn, detail_btn, reset_btn):
      self.add_item(b)

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total = len(items)
    max_page = max(0, (total - 1) // self.per_page)
    self.page = max(0, min(self.page, max_page))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    tab_label = next(
        (lbl for key, lbl, _ in self.CATEGORY_TABS if key == self.cat_key),
        self.cat_key.title(),
    )
    filters_desc = [
        f"Game: `{self.game_filter}`",
        f"Tier: `{self.tier_filter}`",
    ]
    if self.search_query:
      filters_desc.append(f"Name: `{self.search_query}`")

    embed = discord.Embed(
        title=f"📖 Museum Index — {tab_label}",
        description=(
            f"{' • '.join(filters_desc)}\n"
            f"Showing **{len(chunk)}/{total}** entries • Page"
            f" **{self.page + 1}/{max_page + 1}**"
        ),
        color=discord.Color.blue(),
    )

    if not chunk:
      embed.add_field(
          name="Entries",
          value="*No matching entries found. Click Reset to clear filters.*",
          inline=False,
      )
      self._rebuild_controls()
      return embed, []

    lines = []
    for idx, it in enumerate(chunk):
      mark = "👉 " if idx == self.cursor else ""
      r = it.get("rarity", "Common")
      em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
      lines.append(
          f"{mark}{em} **{it.get('name', 'Unknown')}**"
          f" `[{it.get('game', 'HSR')} • {r}]`"
      )
    safe_add_fields(embed, "Catalog", lines)

    files: list[discord.File] = []
    cur_item = chunk[self.cursor]
    if self.show_detail:
      embed.add_field(
          name=f"🔎 {cur_item.get('name', 'Detail')}",
          value=(
              f"**Game:** `{cur_item.get('game', 'HSR')}` • **Tier:**"
              f" `{cur_item.get('rarity', 'Common')}`\n"
              f"{cur_item.get('lore') or cur_item.get('subtitle') or ''}"
          ),
          inline=False,
      )
      rgb_src = _open_entry_art(cur_item)
      if rgb_src is not None:
        try:
          buf = io.BytesIO()
          rgb_src.convert("RGB").save(buf, format="PNG")
          buf.seek(0)
          files.append(discord.File(buf, filename="index_preview.png"))
          embed.set_image(url="attachment://index_preview.png")
        except Exception:
          pass
        finally:
          rgb_src.close()

    self._rebuild_controls()
    return embed, files

  async def btn_prev(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    self.page = max(0, self.page - 1)
    emb, fls = self.build_payload()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def btn_next(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    self.page += 1
    emb, fls = self.build_payload()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def btn_search(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_modal(_IndexNameSearchModal(self))

  async def btn_detail(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    self.show_detail = not self.show_detail
    emb, fls = self.build_payload()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def btn_reset(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.defer()
    self.game_filter = "ALL"
    self.tier_filter = "ALL"
    self.search_query = ""
    self.page = 0
    self.cursor = 0
    emb, fls = self.build_payload()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)


class TeamView(discord.ui.View):

  def __init__(
      self,
      cog,
      user_id: int,
      player: dict,
      display_name: str = "Curator",
  ):
    super().__init__(timeout=300)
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
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  def _refresh_player(self) -> dict:
    if hasattr(self.cog, "_load_saves") and hasattr(self.cog, "_get_player"):
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
    return self.player

  def _resolve_character_image(self, name: str, info: dict) -> str | None:
    game = (info or {}).get("game", "HSR")
    cache_key = f"{name}::{game}"
    if cache_key in self._art_cache:
      return self._art_cache[cache_key]

    found = _find_image_file_by_stems(name, game)
    if found and os.path.exists(found):
      self._art_cache[cache_key] = found
      return found

    for fn in (find_local_character_art, find_character_art):
      try:
        p = fn(name, info)
      except Exception:
        p = None
      if p and os.path.exists(p):
        self._art_cache[cache_key] = p
        return p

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

    try:
      raw = _render_clean_team_banner(banner_entries)
    except Exception:
      buf = render_team_banner(banner_entries, max_slots=4)
      raw = buf.getvalue() if hasattr(buf, "getvalue") else bytes(buf)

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
      emb, fls = self.build_payload(player=self.player)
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
      await self._safe_defer(interaction)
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

      if chosen == "__EMPTY__":
        cur_team[self.selected_slot] = ""
      else:
        cur_team[self.selected_slot] = chosen

      player["team"] = [x for x in cur_team if x][:4]
      self.player = player
      await self.cog._save_data(data)
      emb, fls = self.build_payload(player=player)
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
      emb, fls = self.build_payload(player=player)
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
    guide_btn.callback = self.btn_guide
    clear_btn.callback = self.btn_clear
    refresh_btn.callback = self.btn_refresh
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
            f"Editing **Slot {self.selected_slot + 1}**\n"
            f"Synergy: **×{total_synergy:.2f}**"
        ),
        color=discord.Color.from_rgb(113, 104, 232),
    )

    lineup_lines = []
    armament_lines = []
    banner_entries = []

    for idx in range(4):
      is_selected = idx == self.selected_slot
      prefix = "▸ " if is_selected else ""
      if idx < len(team):
        member_name = team[idx]
        info = pool.get(member_name, {})
        ab = get_character_ability(member_name)
        wep_name = self._get_equipped_for_member(player, member_name)
        eval_info = evaluate_slot_loadout(member_name, wep_name)

        state_tag = "Selected" if is_selected else "Active"
        lineup_lines.append(
            f"{prefix}**Slot {idx + 1} · {member_name}** `[{state_tag}]`\n"
            f"└ {ab.get('name', 'Passive')}: {ab.get('desc', '')}"
        )

        if wep_name:
          armament_lines.append(
              f"{prefix}**{member_name} · {wep_name}**"
              f" `[{eval_info.get('label', 'Equipped')}]`"
          )
        else:
          armament_lines.append(f"{prefix}**{member_name}** · No Armament")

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
            "ability_desc": ab.get("desc", ""),
            "armament": wep_name or "",
            "selected": is_selected,
        })
      else:
        empty_tag = "Selected" if is_selected else "Empty"
        lineup_lines.append(f"{prefix}**Slot {idx + 1} · Empty** `[{empty_tag}]`")
        banner_entries.append({"empty": True, "selected": is_selected})

    safe_add_fields(embed, "01 — TEAM LINEUP", lineup_lines)
    safe_add_fields(embed, "02 — TEAM ARMAMENTS", armament_lines)

    if team_buffs:
      syn_bonus = float(team_buffs.get("synergy_flat", 0.0))
      syn_bonus_txt = f"+{syn_bonus:.2f}x" if syn_bonus > 0 else "0.00x"
      buff_cards = [
          f"**COIN**\n`+{team_buffs.get('coin_mult', 0.0) * 100:.1f}%`",
          f"**LUCK**\n`+{team_buffs.get('luck_mult', 0.0) * 100:.1f}%`",
          f"**SYNERGY**\n`{syn_bonus_txt}`",
          f"**EXTRA DROP**\n`+{team_buffs.get('extra_drop', 0)}`",
      ]
      safe_add_fields(embed, "03 — TOTAL TEAM BUFFS", ["  |  ".join(buff_cards)])

    files: list[discord.File] = []
    if team:
      try:
        raw_png = self._render_cached_banner(banner_entries)
        files.append(
            discord.File(io.BytesIO(raw_png), filename="team_banner.png")
        )
        embed.set_image(url="attachment://team_banner.png")
      except Exception:
        pass
      thumb_url = resolve_character_art_url(
          team[0], pool.get(team[0], {}), self.cog
      )
      if thumb_url:
        embed.set_thumbnail(url=thumb_url)

    self._rebuild_controls()
    return embed, files

  async def btn_guide(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await interaction.response.send_message(
        "**Team Quick Guide**\n"
        "• Use dropdown 1 to pick **Slot 1–4**, dropdown 2 to equip a"
        " character, dropdown 3 to equip an armament.\n"
        "• CLI shortcuts: `a team set <slot> <character>` • `a team clear`.",
        ephemeral=True,
    )

  async def btn_clear(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await self._safe_defer(interaction)
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    player["team"] = []
    self.player = player
    await self.cog._save_data(data)
    emb, fls = self.build_payload(player=player)
    await self._apply_message_update(interaction, emb, fls)

  async def btn_refresh(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await self._safe_defer(interaction)
    player = self._refresh_player()
    emb, fls = self.build_payload(player=player)
    await self._apply_message_update(interaction, emb, fls)
