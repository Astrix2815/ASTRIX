import io
import os
import re
import discord
from museum.abilities import (
    compute_team_loadout_buffs,
    evaluate_slot_loadout,
    format_character_display_name,
    get_character_ability,
    render_team_banner,
)
from museum.catalog import (
    SUPPORTED_GAMES,
    filter_catalog_items,
    find_character_art,
    find_local_character_art,
    normalize_section,
    resolve_character_art_url,
    resolve_index_image_url,
)
from museum.config import (
    ACHIEVEMENTS,
    GEODE_STONES,
    SHOP_ITEMS,
    TIER_CONFIG,
    TIER_ORDER,
)

DEFAULT_FALLBACK_CHARACTERS = [
    "Silver Wolf Lv.999",
    "Firefly",
    "Acheron",
    "Sunday",
    "Robin",
    "Saber",
    "Castorice",
    "Phainon",
    "Sparxie",
    "Hyacine",
    "Furina",
    "Shorekeeper",
    "Miyabi",
]

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
_DIR_ENTRIES_CACHE: dict[str, tuple[float, list[str]]] = {}


def _candidate_art_stems(name: str) -> list[str]:
  raw = (name or "").strip()
  if not raw:
    return []
  no_lv = re.sub(r"\s*lv\.?\s*\d+.*$", "", raw, flags=re.IGNORECASE).strip()
  clean_punct = re.sub(r"[•·:]+", " ", raw).strip()
  clean_punct_no_lv = (
      re.sub(r"\s*lv\.?\s*\d+.*$", "", clean_punct, flags=re.IGNORECASE).strip()
  )

  stems: list[str] = []
  for s in (raw, no_lv, clean_punct, clean_punct_no_lv):
    if not s:
      continue
    compact = re.sub(r"[^A-Za-z0-9]", "", s)
    underscored = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")
    spaced = re.sub(r"\s+", " ", s).strip()
    for cand in (s, spaced, compact, underscored):
      if cand and cand not in stems:
        stems.append(cand)
  return stems


def _list_dir_cached(directory: str) -> list[str]:
  try:
    mtime = os.path.getmtime(directory)
  except Exception:
    return []
  cached = _DIR_ENTRIES_CACHE.get(directory)
  if cached and cached[0] == mtime:
    return cached[1]
  try:
    names = os.listdir(directory)
  except Exception:
    names = []
  _DIR_ENTRIES_CACHE[directory] = (mtime, names)
  return names


def _find_image_file_by_stems(name: str, game: str) -> str | None:
  g = (game or "HSR").strip().lower()
  bases = [
      os.path.join("images", g, "character"),
      os.path.join("images", g, "characters"),
      os.path.join("images", "character"),
      os.path.join("images", "characters"),
  ]
  stems = _candidate_art_stems(name)
  norm_targets = {re.sub(r"[^a-z0-9]", "", st.lower()) for st in stems}

  for base in bases:
    if not os.path.isdir(base):
      continue
    for stem in stems:
      for ext in IMAGE_EXTS:
        p = os.path.join(base, f"{stem}{ext}")
        if os.path.isfile(p):
          return p
    for fn in _list_dir_cached(base):
      low = fn.lower()
      if not low.endswith(IMAGE_EXTS):
        continue
      stem_only = os.path.splitext(fn)[0]
      if re.sub(r"[^a-z0-9]", "", stem_only.lower()) in norm_targets:
        candidate = os.path.join(base, fn)
        if os.path.isfile(candidate):
          return candidate
  return None


def _load_pil_font(size: int, bold: bool = False):
  try:
    from PIL import ImageFont
  except Exception:
    return None

  candidates = []
  if bold:
    candidates.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuiB.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ])
  candidates.extend([
      "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
      "C:/Windows/Fonts/segoeui.ttf",
      "C:/Windows/Fonts/arial.ttf",
  ])
  for path in candidates:
    if os.path.isfile(path):
      try:
        return ImageFont.truetype(path, size=size)
      except Exception:
        continue
  return ImageFont.load_default()


def _wrap_text_to_width(draw, text: str, font, max_w: int, max_lines: int) -> list[str]:
  words = (text or "").split()
  if not words:
    return []
  lines: list[str] = []
  cur = ""
  for w in words:
    test = f"{cur} {w}".strip()
    box = draw.textbbox((0, 0), test, font=font)
    if (box[2] - box[0]) <= max_w or not cur:
      cur = test
    else:
      lines.append(cur)
      cur = w
      if len(lines) >= max_lines:
        break
  if cur and len(lines) < max_lines:
    lines.append(cur)
  if len(lines) == max_lines and words:
    last = lines[-1]
    while last and (draw.textbbox((0, 0), f"{last}…", font=font)[2] - draw.textbbox((0, 0), f"{last}…", font=font)[0]) > max_w:
      last = last[:-1].rstrip()
    if last != lines[-1]:
      lines[-1] = f"{last}…"
  return lines


def _render_clean_team_banner(banner_entries: list[dict]) -> bytes:
  from PIL import Image, ImageDraw, ImageOps

  card_w, card_h = 330, 470
  gap = 18
  pad_x, pad_y = 22, 22
  total_w = pad_x * 2 + card_w * 4 + gap * 3
  total_h = pad_y * 2 + card_h

  canvas = Image.new("RGBA", (total_w, total_h), (16, 19, 28, 255))
  draw = ImageDraw.Draw(canvas)

  f_badge = _load_pil_font(17, bold=True)
  f_title = _load_pil_font(22, bold=True)
  f_sub = _load_pil_font(16, bold=True)
  f_body = _load_pil_font(15, bold=False)

  rarity_colors = {
      "Mythic": (255, 196, 61, 255),
      "Legendary": (236, 122, 255, 255),
      "Epic": (122, 184, 255, 255),
      "Rare": (94, 226, 178, 255),
      "Common": (156, 166, 188, 255),
  }

  for idx in range(4):
    entry = banner_entries[idx] if idx < len(banner_entries) else {"empty": True}
    x0 = pad_x + idx * (card_w + gap)
    y0 = pad_y
    x1 = x0 + card_w
    y1 = y0 + card_h

    is_empty = bool(entry.get("empty"))
    rarity = entry.get("rarity", "Common")
    accent = rarity_colors.get(rarity, rarity_colors["Common"])

    bg_card = (26, 30, 42, 255) if not is_empty else (22, 25, 34, 255)
    border_col = accent if not is_empty else (52, 58, 76, 255)
    draw.rounded_rectangle(
        [x0, y0, x1, y1], radius=18, fill=bg_card, outline=border_col, width=2
    )

    if is_empty:
      empty_label = f"EMPTY SLOT {idx + 1}"
      box = draw.textbbox((0, 0), empty_label, font=f_sub)
      tw = box[2] - box[0]
      th = box[3] - box[1]
      draw.text(
          (x0 + (card_w - tw) // 2, y0 + (card_h - th) // 2),
          empty_label,
          fill=(115, 124, 146, 255),
          font=f_sub,
      )
      continue

    art_pad = 14
    art_x0 = x0 + art_pad
    art_y0 = y0 + art_pad
    art_w = card_w - art_pad * 2
    art_h = 235

    art_placed = False
    img_path = entry.get("image_path")
    if img_path and os.path.isfile(img_path):
      try:
        with Image.open(img_path) as src:
          rgb_src = src.convert("RGB")
          fitted = ImageOps.fit(
              rgb_src,
              (art_w, art_h),
              method=Image.Resampling.LANCZOS,
              centering=(0.5, 0.22),
          )
          mask = Image.new("L", (art_w, art_h), 0)
          ImageDraw.Draw(mask).rounded_rectangle(
              [0, 0, art_w, art_h], radius=14, fill=255
          )
          canvas.paste(fitted, (art_x0, art_y0), mask)
          art_placed = True
      except Exception:
        art_placed = False

    if not art_placed:
      draw.rounded_rectangle(
          [art_x0, art_y0, art_x0 + art_w, art_y0 + art_h],
          radius=14,
          fill=(36, 42, 58, 255),
      )

    # Badge SLOT + GAME ở góc trên trái ảnh
    badge_txt = f"SLOT {idx + 1} • {entry.get('game', 'HSR')}"
    b_box = draw.textbbox((0, 0), badge_txt, font=f_badge)
    bw = b_box[2] - b_box[0] + 18
    bh = b_box[3] - b_box[1] + 10
    draw.rounded_rectangle(
        [art_x0 + 8, art_y0 + 8, art_x0 + 8 + bw, art_y0 + 8 + bh],
        radius=8,
        fill=(14, 17, 26, 225),
    )
    draw.text(
        (art_x0 + 17, art_y0 + 12),
        badge_txt,
        fill=accent,
        font=f_badge,
    )

    cur_y = art_y0 + art_h + 14
    max_txt_w = card_w - 28

    name_lines = _wrap_text_to_width(
        draw, entry.get("name", ""), f_title, max_txt_w, max_lines=1
    )
    for nl in name_lines:
      draw.text((x0 + 14, cur_y), nl, fill=(246, 248, 255, 255), font=f_title)
      cur_y += 28

    arm_name = (entry.get("armament") or "").strip()
    if arm_name:
      arm_lines = _wrap_text_to_width(
          draw, f"⚔ {arm_name}", f_sub, max_txt_w, max_lines=1
      )
      for al in arm_lines:
        draw.text((x0 + 14, cur_y), al, fill=(134, 214, 255, 255), font=f_sub)
        cur_y += 22

    ab_name = (entry.get("ability_name") or "").strip()
    if ab_name:
      ab_lines = _wrap_text_to_width(
          draw, f"✦ {ab_name}", f_sub, max_txt_w, max_lines=1
      )
      for abl in ab_lines:
        draw.text((x0 + 14, cur_y), abl, fill=accent, font=f_sub)
        cur_y += 22

    ab_desc = (entry.get("ability_desc") or "").strip()
    if ab_desc:
      rem_h = max(0, (y1 - 12) - cur_y)
      max_desc_lines = max(1, min(4, rem_h // 20))
      desc_lines = _wrap_text_to_width(
          draw, ab_desc, f_body, max_txt_w, max_lines=max_desc_lines
      )
      for dl in desc_lines:
        draw.text(
            (x0 + 14, cur_y), dl, fill=(198, 206, 224, 255), font=f_body
        )
        cur_y += 20

  out = io.BytesIO()
  canvas.convert("RGB").save(out, format="PNG", optimize=True)
  return out.getvalue()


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


class MuseumView(discord.ui.View):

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
    self._art_cache: dict[str, str | None] = {}
    self._rebuild_controls()

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a museum` or `/museum` yourself to manage your own museum.",
          ephemeral=True,
      )
      return False
    return True

  async def _safe_defer(self, interaction: discord.Interaction):
    if not interaction.response.is_done():
      await interaction.response.defer()

  def _refresh_player(self) -> dict:
    if hasattr(self.cog, "_load_saves") and hasattr(self.cog, "_get_player"):
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)
    return self.player

  def _get_upgrade_cost(self, player: dict) -> int:
    return int(player.get("museum_lv", 1)) * 1000

  def _rebuild_controls(self):
    self.clear_items()
    museum_lv = int(self.player.get("museum_lv", 1))
    coins = int(self.player.get("coins", 0))
    upgrade_cost = self._get_upgrade_cost(self.player)

    upgrade_btn = discord.ui.Button(
        label=(
            "Max Level"
            if museum_lv >= 100
            else f"Upgrade Museum ({upgrade_cost:,} Coins)"
        ),
        style=discord.ButtonStyle.success,
        emoji="⬆️",
        disabled=(museum_lv >= 100 or coins < upgrade_cost),
        row=0,
    )
    optimize_btn = discord.ui.Button(
        label="Auto-Optimize",
        style=discord.ButtonStyle.primary,
        emoji="✨",
        row=0,
    )
    refresh_btn = discord.ui.Button(
        label="Refresh",
        style=discord.ButtonStyle.secondary,
        emoji="🔄",
        row=0,
    )

    upgrade_btn.callback = self.btn_upgrade
    optimize_btn.callback = self.btn_optimize
    refresh_btn.callback = self.btn_refresh

    self.add_item(upgrade_btn)
    self.add_item(optimize_btn)
    self.add_item(refresh_btn)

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

  def build_payload(
      self, player: dict | None = None
  ) -> tuple[discord.Embed, list[discord.File]]:
    player = player if player is not None else self._refresh_player()
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    museum_lv = int(player.get("museum_lv", 1))
    dig_lv = int(player.get("dig_lv", 1))
    coins = int(player.get("coins", 0))
    max_slots = museum_lv + 2
    upgrade_cost = self._get_upgrade_cost(player)

    displayed = [
        x for x in (player.get("displayed") or []) if isinstance(x, str)
    ][:max_slots]
    team = [
        format_character_display_name(x)
        for x in (player.get("team") or [])
        if isinstance(x, str) and x
    ][:4]

    synergy = (
        self.cog._compute_synergy(player)
        if hasattr(self.cog, "_compute_synergy")
        else 1.0
    )
    team_buffs = (
        self.cog._get_team_buffs(player)
        if hasattr(self.cog, "_get_team_buffs")
        else {}
    )

    upgrade_info = (
        "MAX"
        if museum_lv >= 100
        else f"**{upgrade_cost:,} Coins** (Lv.{museum_lv} -> Lv.{museum_lv + 1})"
    )

    embed = discord.Embed(
        title=f"🏛️ {self.display_name}'s Multiverse Museum",
        description=(
            f"🏛️ Museum **Lv.{museum_lv}** (Slots: **{len(displayed)}/{max_slots}**)"
            f" • ⛏️ Excavation **Lv.{dig_lv}** • 💰 **{coins:,} Coins**\n"
            f"✨ Synergy: **x{synergy:.2f}** • Title:"
            f" `{player.get('equipped_title') or 'None'}`\n"
            f"⬆️ **Upgrade Cost:** {upgrade_info}"
        ),
        color=discord.Color.gold(),
    )

    disp_lines = []
    for i in range(max_slots):
      if i < len(displayed):
        rel_name = displayed[i]
        info = pool.get(rel_name, {})
        r = info.get("rarity", "Common")
        em = TIER_CONFIG.get(r, TIER_CONFIG["Common"])["emoji"]
        disp_lines.append(
            f"`#{i + 1}` {em} **{rel_name}** `[{info.get('game', 'HSR')}]`"
        )
      else:
        disp_lines.append(f"`#{i + 1}` *Empty Pedestal*")
    safe_add_fields(embed, "🖼️ Displayed Relics", disp_lines)

    team_lines = []
    banner_entries = []
    for idx in range(4):
      if idx < len(team):
        member_name = team[idx]
        info = pool.get(member_name, {})
        ab = get_character_ability(member_name)
        img_ref = self._resolve_character_image(member_name, info)
        team_lines.append(
            f"**Slot {idx + 1}:** **{member_name}** — *{ab.get('name', 'Passive')}*"
            f" ({ab.get('desc', '')})"
        )
        banner_entries.append({
            "name": member_name,
            "game": info.get("game", "HSR"),
            "rarity": info.get("rarity", "Common"),
            "image_path": (
                img_ref if (img_ref and os.path.exists(img_ref)) else None
            ),
            "image_url": (
                img_ref
                if (img_ref and str(img_ref).startswith("http"))
                else None
            ),
            "ability_name": ab.get("name", "Passive"),
            "ability_desc": ab.get("desc", ""),
        })
      else:
        team_lines.append(f"**Slot {idx + 1}:** *Empty*")
        banner_entries.append({"empty": True})

    if team_buffs:
      syn_val = float(team_buffs.get("synergy_flat", 0.0))
      syn_str = f"+{syn_val:.2f}x" if syn_val > 0 else "0.00x (Base)"
      team_lines.append(
          "📊 **Total Team Buffs:** Coin"
          f" `+{team_buffs.get('coin_mult', 0.0) * 100:.1f}%` • Luck"
          f" `+{team_buffs.get('luck_mult', 0.0) * 100:.1f}%` • Synergy"
          f" `{syn_str}` • Extra Drop `+{team_buffs.get('extra_drop', 0)}`"
      )
    safe_add_fields(embed, "👥 Active Team (4 Slots)", team_lines)

    files: list[discord.File] = []
    if team:
      try:
        buf = render_team_banner(banner_entries, max_slots=4)
        files.append(discord.File(buf, filename="museum_team.png"))
        embed.set_image(url="attachment://museum_team.png")
      except Exception:
        pass
      thumb_url = resolve_character_art_url(
          team[0], pool.get(team[0], {}), self.cog
      )
      if thumb_url:
        embed.set_thumbnail(url=thumb_url)

    self._rebuild_controls()
    return embed, files

  async def btn_upgrade(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    cost = self._get_upgrade_cost(player)
    if player["coins"] < cost:
      return await interaction.response.send_message(
          f"❌ Need **{cost:,} Coins** (Balance: **{player['coins']:,}**).",
          ephemeral=True,
      )
    await self._safe_defer(interaction)
    player["coins"] -= cost
    player["museum_lv"] += 1
    if hasattr(self.cog, "_auto_curate_displays"):
      self.cog._auto_curate_displays(player)
    self.player = player
    await self.cog._save_data(data)
    emb, fls = self.build_payload(player=player)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def btn_optimize(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await self._safe_defer(interaction)
    data = self.cog._load_saves()
    player = self.cog._get_player(self.uid, data)
    max_slots = player["museum_lv"] + 2
    pool = getattr(self.cog, "artifact_pool", {}) or {}
    best = sorted(
        player.get("completed", []),
        key=lambda n: (
            TIER_ORDER.index(pool.get(n, {}).get("rarity", "Common"))
            if pool.get(n, {}).get("rarity", "Common") in TIER_ORDER
            else 0
        ),
        reverse=True,
    )
    player["displayed"] = best[:max_slots]
    self.player = player
    await self.cog._save_data(data)
    emb, fls = self.build_payload(player=player)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def btn_refresh(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    await self._safe_defer(interaction)
    player = self._refresh_player()
    emb, fls = self.build_payload(player=player)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)


class PullBannerView(discord.ui.View):

  SINGLE_COST = 250
  TEN_COST = 2500
  PITY_CAP = 15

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
    self._busy = False
    self._rebuild_controls()

  def _refresh_player(self):
    if hasattr(self.cog, "_load_saves") and hasattr(self.cog, "_get_player"):
      data = self.cog._load_saves()
      self.player = self.cog._get_player(self.uid, data)

  def _rebuild_controls(self):
    self.clear_items()
    coins = int(self.player.get("coins", 0))

    pull_1_btn = discord.ui.Button(
        label=f"Pull x1 ({self.SINGLE_COST:,} Coins)",
        style=discord.ButtonStyle.primary,
        emoji="📦",
        disabled=self._busy or coins < self.SINGLE_COST,
        row=0,
    )
    pull_10_btn = discord.ui.Button(
        label=f"Pull x10 ({self.TEN_COST:,} Coins)",
        style=discord.ButtonStyle.success,
        emoji="🎁",
        disabled=self._busy or coins < self.TEN_COST,
        row=0,
    )

    pull_1_btn.callback = self._on_pull_1
    pull_10_btn.callback = self._on_pull_10
    self.add_item(pull_1_btn)
    self.add_item(pull_10_btn)

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ Run `a pull` or `/pull` yourself to use these buttons.",
          ephemeral=True,
      )
      return False
    return True

  def _format_pity_bar(self, pity: int) -> str:
    clamped = max(0, min(self.PITY_CAP, int(pity)))
    filled = round((clamped / self.PITY_CAP) * 10)
    bar = "▓" * filled + "░" * (10 - filled)
    return f"`[{bar}]` **{clamped}/{self.PITY_CAP}**"

  def _format_rates_line(self) -> str:
    total_w = sum(
        float(TIER_CONFIG[t].get("weight", 0))
        for t in TIER_ORDER
        if t in TIER_CONFIG
    )
    if total_w <= 0:
      return "Standard supply crate rates active."
    parts = []
    for t in reversed(TIER_ORDER):
      if t in TIER_CONFIG:
        cfg = TIER_CONFIG[t]
        pct = (float(cfg.get("weight", 0)) / total_w) * 100
        parts.append(f"{cfg.get('emoji', '')} {t} `{pct:.1f}%`")
    return " • ".join(parts)

  def build_embed(self) -> discord.Embed:
    self._refresh_player()
    coins = int(self.player.get("coins", 0))
    pity = int(self.player.get("pity", 0))

    embed = discord.Embed(
        title="📦 ASTRIX — Astral Supply Crate Banner",
        description=(
            "Choose **Pull x1** or **Pull x10** below, or use `a pull [1|10]`"
            " / `/pull`.\n"
            "🏛️ **Museum Loop:** Excavate via `a dig` & `a claim`, restore"
            " 3/3 fragments into relics, display them in `a museum` for"
            " passive Coins & game synergy, and upgrade slots/dig levels."
        ),
        color=discord.Color.purple(),
    )
    embed.add_field(
        name="🎯 Pity & Wallet",
        value=(
            f"• **Pity:** {self._format_pity_bar(pity)} (Epic+ guaranteed at"
            f" **{self.PITY_CAP}**)\n"
            f"• **Balance:** **{coins:,} Coins**\n"
            "• **Pull Limit:** None (bounded by your Coins)"
        ),
        inline=False,
    )
    embed.add_field(
        name="💰 Cost per Pull",
        value=(
            f"• **x1:** **{self.SINGLE_COST:,} Coins** • **x10:**"
            f" **{self.TEN_COST:,} Coins**"
        ),
        inline=False,
    )
    embed.add_field(
        name="📊 Base Tier Weights",
        value=self._format_rates_line(),
        inline=False,
    )
    if self.last_summary:
      safe_add_fields(
          embed, "🎲 Latest Pull Summary", self.last_summary.splitlines()
      )
    return embed

  async def _handle_pull(self, interaction: discord.Interaction, count: int):
    if not await self._check_owner(interaction):
      return
    if self._busy:
      return await interaction.response.send_message(
          "⏳ Processing your previous pull...", ephemeral=True
      )

    self._busy = True
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )

    try:
      if hasattr(self.cog, "run_supply_pull"):
        res = await self.cog.run_supply_pull(self.uid, count=count)
        if isinstance(res, dict):
          if res.get("error"):
            await interaction.followup.send(res["error"], ephemeral=True)
          else:
            self.last_summary = res.get("summary")
        elif isinstance(res, str):
          self.last_summary = res
      else:
        await interaction.followup.send(
            "⚠️ Pull handler is not wired in `MuseumGame` yet.",
            ephemeral=True,
        )
    finally:
      self._busy = False
      self._refresh_player()
      self._rebuild_controls()
      await interaction.edit_original_response(
          embed=self.build_embed(), view=self
      )

  async def _on_pull_1(self, interaction: discord.Interaction):
    await self._handle_pull(interaction, 1)

  async def _on_pull_10(self, interaction: discord.Interaction):
    await self._handle_pull(interaction, 10)


class MuseumShopView(discord.ui.View):

  QTY_CYCLE = [1, 5, 10]

  def __init__(self, cog, user_id: int, player: dict):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.player = player
    self.selected_id = next(iter(SHOP_ITEMS.keys()), "afk_radar")
    self.qty = 1
    self._rebuild_controls()

  def _effective_qty(self, cfg: dict) -> int:
    if not cfg.get("consumable"):
      return 1
    return self.qty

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
    qty = self._effective_qty(cfg)
    total_cost = int(cfg.get("cost", 0)) * qty

    buy_label = (
        f"Buy x{qty} ({total_cost:,} Coins)"
        if cfg.get("consumable")
        else f"Buy ({total_cost:,} Coins)"
    )
    buy_btn = discord.ui.Button(
        label=buy_label,
        style=discord.ButtonStyle.success,
        emoji="🛍️",
        disabled=(
            (not cfg.get("consumable") and owned)
            or (int(self.player.get("coins", 0)) < total_cost)
        ),
        row=1,
    )
    buy_btn.callback = self._on_buy
    self.add_item(buy_btn)

    if cfg.get("consumable"):
      qty_btn = discord.ui.Button(
          label=f"Amount: x{self.qty}",
          style=discord.ButtonStyle.secondary,
          emoji="🔢",
          row=1,
      )
      qty_btn.callback = self._on_cycle_qty
      self.add_item(qty_btn)

    if cfg.get("toggleable"):
      enabled = bool(
          self.player.get("item_toggles", {}).get(self.selected_id, True)
      )
      toggle_btn = discord.ui.Button(
          label=f"Toggle: {'ON' if enabled else 'OFF'}",
          style=(
              discord.ButtonStyle.primary
              if enabled
              else discord.ButtonStyle.secondary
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
    qty = self._effective_qty(cfg)
    unit_cost = int(cfg.get("cost", 0))
    total_cost = unit_cost * qty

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

    price_line = (
        f"**{unit_cost:,} Coins** each (**{total_cost:,}** for `x{qty}`)"
        if cfg.get("consumable")
        else f"**{unit_cost:,} Coins**"
    )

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
            f" {price_line} • **Status:** {own_status}\n"
            f"{cfg.get('desc', '')}"
        ),
        inline=False,
    )
    return embed

  async def _on_cycle_qty(self, interaction: discord.Interaction):
    if not await self._check_owner(interaction):
      return
    idx = (
        (self.QTY_CYCLE.index(self.qty) + 1) % len(self.QTY_CYCLE)
        if self.qty in self.QTY_CYCLE
        else 0
    )
    self.qty = self.QTY_CYCLE[idx]
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )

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
    cfg = SHOP_ITEMS.get(self.selected_id, {})
    qty = self._effective_qty(cfg)
    messages = []
    for _ in range(qty):
      msg = await self.cog.process_shop_buy(
          self.uid, self.selected_id, channel=interaction.channel
      )
      messages.append(msg)
      if msg.startswith("❌") or msg.startswith("ℹ️"):
        break
    self._rebuild_controls()
    await interaction.response.edit_message(
        embed=self.build_embed(), view=self
    )
    await interaction.followup.send("\n".join(messages), ephemeral=True)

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
    if hasattr(self.cog, "_get_active_event"):
      active_ev = self.cog._get_active_event(data)
      if active_ev:
        return await interaction.response.send_message(
            f"⏳ A Global Event (**{active_ev['name']}**) is already active"
            f" (`{active_ev['time_left']}` left)!",
            ephemeral=True,
        )
    if hasattr(self.cog, "_get_fissure_cooldown_left"):
      cd_left = self.cog._get_fissure_cooldown_left(data)
      if cd_left:
        return await interaction.response.send_message(
            f"⏳ **Fissure Beacon** is on cooldown! Try again in **{cd_left}**.",
            ephemeral=True,
        )
    player["consumables"]["fissure_beacon"] = cnt - 1
    if hasattr(self.cog, "_get_fissure_cooldown_left"):
      from datetime import datetime, timedelta

      data["_fissure_cooldown_until"] = (
          datetime.now() + timedelta(hours=6)
      ).isoformat()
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
      ("armaments", "Armaments", "⚔️"),
      ("curios", "Curios", "🏺"),
      ("geodes", "Geodes", "💎"),
  ]

  GAME_FILTERS = [("All", "All Games", "🌐")] + [
      (g, g, "🎮") for g in SUPPORTED_GAMES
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
    self.game_filter = "All"
    self.tier_filter = "All"
    self.page = 0
    self.per_page = 8
    self.cursor = 0
    self.show_detail = True
    self._filter_cache: dict[tuple[str, str, str], list[dict]] = {}
    self._art_cache: dict[str, str | None] = {}
    self._rebuild_controls()

  def get_filtered(self) -> list[dict]:
    cache_key = (self.cat_key, self.game_filter, self.tier_filter)
    if cache_key in self._filter_cache:
      return self._filter_cache[cache_key]

    filtered = filter_catalog_items(
        cat_key=self.cat_key,
        game_filter=self.game_filter,
        tier_filter=self.tier_filter,
        geode_stones=GEODE_STONES,
        index_entries=getattr(self.cog, "index_entries", None),
        artifact_pool=getattr(self.cog, "artifact_pool", None),
    )
    self._filter_cache[cache_key] = filtered
    return filtered

  async def _apply_and_edit(self, interaction: discord.Interaction):
    if not interaction.response.is_done():
      await interaction.response.defer()
    emb, fls = self.build_payload()
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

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
        await self._apply_and_edit(interaction)

      btn.callback = _switch_tab
      self.add_item(btn)

    # Row 1: Game filter select
    game_options = []
    for g_code, g_label, g_emoji in self.GAME_FILTERS:
      game_options.append(
          discord.SelectOption(
              label=f"Game: {g_code}" if g_code != "All" else "Game: All",
              value=g_code,
              emoji=g_emoji,
              description=g_label[:100],
              default=(self.game_filter == g_code),
          )
      )
    game_select = discord.ui.Select(
        placeholder="Select Game...",
        options=game_options,
        row=1,
    )

    async def _on_game_select(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.game_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      await self._apply_and_edit(interaction)

    game_select.callback = _on_game_select
    self.add_item(game_select)

    # Row 2: Tier filter select (Mythic -> Common)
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
      self.tier_filter = interaction.data["values"][0]
      self.page = 0
      self.cursor = 0
      await self._apply_and_edit(interaction)

    tier_select.callback = _on_tier_select
    self.add_item(tier_select)

    # Row 3: Entry selector on current page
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
        self.cursor = int(interaction.data["values"][0])
        self.show_detail = True
        await self._apply_and_edit(interaction)

      entry_select.callback = _on_entry_select
      self.add_item(entry_select)

    # Row 4: Pagination + Detail toggle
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
    detail_btn = discord.ui.Button(
        label="Hide Detail" if self.show_detail else "Show Detail",
        emoji="🔎",
        style=discord.ButtonStyle.success,
        disabled=(len(chunk) == 0),
        row=4,
    )

    async def _on_prev(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.page = max(0, self.page - 1)
      self.cursor = 0
      await self._apply_and_edit(interaction)

    async def _on_next(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.page = min(total_pages - 1, self.page + 1)
      self.cursor = 0
      await self._apply_and_edit(interaction)

    async def _on_detail(interaction: discord.Interaction):
      if not await self._check_owner(interaction):
        return
      self.show_detail = not self.show_detail
      await self._apply_and_edit(interaction)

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

  def _resolve_index_local_art(self, item: dict) -> str | None:
    name = item.get("name", "")
    game = item.get("game", "HSR")
    cache_key = f"{self.cat_key}::{game}::{name}"
    if cache_key in self._art_cache:
      return self._art_cache[cache_key]

    found = _find_image_file_by_stems(name, game)
    if found and os.path.exists(found):
      self._art_cache[cache_key] = found
      return found

    local_art = find_local_character_art(name, item)
    if local_art and os.path.exists(local_art):
      self._art_cache[cache_key] = local_art
      return local_art

    self._art_cache[cache_key] = None
    return None

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    items = self.get_filtered()
    total_pages = max(1, (len(items) + self.per_page - 1) // self.per_page)
    self.page = max(0, min(self.page, total_pages - 1))
    start = self.page * self.per_page
    chunk = items[start : start + self.per_page]
    self.cursor = max(0, min(self.cursor, max(0, len(chunk) - 1)))

    cat_title = dict((k, lbl) for k, lbl, _ in self.CATEGORY_TABS).get(
        self.cat_key, "Characters"
    )
    game_badge = (
        f" • Game: **{self.game_filter}**" if self.game_filter != "All" else ""
    )
    tier_badge = (
        f" • Tier: **{self.tier_filter}**" if self.tier_filter != "All" else ""
    )
    embed = discord.Embed(
        title=f"📚 ASTRIX Museum Index — {cat_title}{game_badge}{tier_badge}",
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
      sec_display = normalize_section(cur_item.get("section", cat_title))
      embed.add_field(
          name=f"🔎 Detail: {cur_item.get('name')}",
          value=(
              f"**Game:** `{cur_item.get('game', 'HSR')}` • **Rarity:**"
              f" {cur_item.get('rarity', 'Common')} • **Section:**"
              f" {sec_display}\n"
              f"{cur_item.get('lore', 'No additional details.')}"
          ),
          inline=False,
      )
      found_local = self._resolve_index_local_art(cur_item)
      if found_local and os.path.exists(found_local):
        safe_f = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(found_local))
        files.append(discord.File(found_local, filename=safe_f))
        embed.set_image(url=f"attachment://{safe_f}")
      else:
        gh_url = resolve_index_image_url(
            cur_item, cat_key=self.cat_key, cog=self.cog
        )
        if gh_url:
          embed.set_image(url=gh_url)

    self._rebuild_controls()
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
      if sec == "characters" and disp not in out:
        out.append(disp)

    for m in self.player.get("team") or []:
      if isinstance(m, str) and m.strip():
        disp = format_character_display_name(m.strip())
        if disp not in out:
          out.append(disp)

    if not out:
      for name, info in pool.items():
        if str((info or {}).get("section") or "").lower() == "characters":
          disp = format_character_display_name(name)
          if disp not in out:
            out.append(disp)
          if len(out) >= 20:
            break

    if not out:
      out = list(DEFAULT_FALLBACK_CHARACTERS)

    return out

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
    return out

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

    # Row 0: Slot selector 1-4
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
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    slot_select.callback = _on_slot_select
    self.add_item(slot_select)

    # Row 1: Character selector for active slot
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
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    char_select.callback = _on_char_select
    self.add_item(char_select)

    # Row 2: Armament selector for character in active slot
    arm_secs = {
        "armaments",
        "weapons",
        "light cones",
        "lightcones",
        "w-engines",
        "wengines",
        "signature",
        "signatures",
    }
    unlocked_arms = self._get_unlocked_by_sections(arm_secs)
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
      await interaction.message.edit(embed=emb, attachments=fls, view=self)

    arm_select.callback = _on_arm_select
    self.add_item(arm_select)

    # Row 3: Clear & Refresh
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
    clear_btn.callback = self.btn_clear
    refresh_btn.callback = self.btn_refresh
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
        title=f"👥 {self.display_name}'s Active Team (4 Slots)",
        description=(
            f"Editing **Slot {self.selected_slot + 1}** • ✨ Synergy:"
            f" **x{total_synergy:.2f}** • Use dropdowns below or `a team set"
            " <1-4> <char>`."
        ),
        color=discord.Color.blurple(),
    )

    lines = []
    banner_entries = []
    for idx in range(4):
      marker = "👉 " if idx == self.selected_slot else ""
      if idx < len(team):
        member_name = team[idx]
        info = pool.get(member_name, {})
        ab = get_character_ability(member_name)
        wep_name = self._get_equipped_for_member(player, member_name)
        eval_info = evaluate_slot_loadout(member_name, wep_name)
        wep_tag = (
            f"⚔️ `{wep_name}` *[{eval_info['label']}]*"
            if wep_name
            else "⚔️ *No Armament*"
        )
        lines.append(
            f"{marker}**Slot {idx + 1}:** **{member_name}** —"
            f" *{ab.get('name', 'Passive')}* ({ab.get('desc', '')})\n└ {wep_tag}"
        )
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
                if (img_ref and str(img_ref).startswith("http"))
                else None
            ),
            "ability_name": ab.get("name", "Passive"),
            "ability_desc": ab.get("desc", ""),
            "armament": wep_name or "",
        })
      else:
        lines.append(f"{marker}**Slot {idx + 1}:** *Empty*")
        banner_entries.append({"empty": True})

    if team_buffs:
      syn_bonus = float(team_buffs.get("synergy_flat", 0.0))
      syn_bonus_txt = f"+{syn_bonus:.2f}x" if syn_bonus > 0 else "0.00x"
      lines.append(
          "📊 **Total Team Buffs:** Coin"
          f" `+{team_buffs.get('coin_mult', 0.0) * 100:.1f}%` • Luck"
          f" `+{team_buffs.get('luck_mult', 0.0) * 100:.1f}%` • Synergy Bonus"
          f" `{syn_bonus_txt}` • Extra Drop `+{team_buffs.get('extra_drop', 0)}`"
      )

    safe_add_fields(embed, "Team Lineup, Armaments & Buffs", lines)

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
    await interaction.message.edit(embed=emb, attachments=fls, view=self)

  async def btn_refresh(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    await self._safe_defer(interaction)
    player = self._refresh_player()
    emb, fls = self.build_payload(player=player)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)
