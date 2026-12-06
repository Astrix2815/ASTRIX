import io
import os
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

try:
  from PIL import Image, ImageDraw, ImageFont
except ImportError:
  Image = ImageDraw = ImageFont = None

GITHUB_OWNER_REPO = "chillchill1825-png/ASTRIX"
GITHUB_BRANCH = "main"
SUPPORTED_IMAGE_EXTS = (".jpg", ".png", ".webp", ".jpeg")

# ==================== CHARACTER ABILITIES DATABASE ====================
# Key = slug viết thường không dấu cách/ký tự đặc biệt (vd: "danhengil", "firefly", "sunday")
CHARACTER_ABILITIES: dict[str, dict] = {
    # --- HSR ---
    "firefly": {
        "name": "Complete Combustion",
        "type": "Expedition",
        "desc": "+25% Coin income & +15% Rare+ drop luck on expeditions.",
        "buff": {"coin_mult": 0.25, "luck_mult": 0.15},
    },
    "acheron": {
        "name": "Slashed Dream",
        "type": "Fortune",
        "desc": "+30% Rare+ drop luck across Supply Crates & expeditions.",
        "buff": {"luck_mult": 0.30},
    },
    "aventurine": {
        "name": "All or Nothing",
        "type": "Economy",
        "desc": "+30% Coin income & +10% Rare+ drop luck.",
        "buff": {"coin_mult": 0.30, "luck_mult": 0.10},
    },
    "sunday": {
        "name": "Ode to Caress and Cicatrix",
        "type": "Support",
        "desc": "Amplifies all other team members' abilities by +20%.",
        "buff": {"team_amp": 0.20},
    },
    "robin": {
        "name": "Vox Harmonique",
        "type": "Synergy",
        "desc": "+0.15x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.15, "coin_mult": 0.15},
    },
    "robinsummer": {
        "name": "Summer Concerto",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Rare+ drop luck.",
        "buff": {"synergy_flat": 0.20, "luck_mult": 0.15},
    },
    "saber": {
        "name": "Excalibur",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition claim & +15% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.15},
    },
    "archer": {
        "name": "Unlimited Blade Works",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition claim & +12% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.12},
    },
    "castorice": {
        "name": "Netherwing's Breath",
        "type": "Fortune",
        "desc": "+25% Rare+ drop luck & +0.10x flat Museum Synergy.",
        "buff": {"luck_mult": 0.25, "synergy_flat": 0.10},
    },
    "phainon": {
        "name": "Dawn of Amphoreus",
        "type": "Expedition",
        "desc": "+25% Coin income & +1 bonus fragment per expedition.",
        "buff": {"coin_mult": 0.25, "extra_drop": 1},
    },
    "cyrene": {
        "name": "This Love, Forever",
        "type": "Support",
        "desc": "Amplifies team abilities by +15% & +0.10x flat Synergy.",
        "buff": {"team_amp": 0.15, "synergy_flat": 0.10},
    },
    "sparkle": {
        "name": "A Thousand Faces",
        "type": "Economy",
        "desc": "+22% Coin income & +18% Rare+ drop luck.",
        "buff": {"coin_mult": 0.22, "luck_mult": 0.18},
    },
    "kafka": {
        "name": "Twilight Trill",
        "type": "Expedition",
        "desc": "+20% Coin income & +20% Rare+ drop luck.",
        "buff": {"coin_mult": 0.20, "luck_mult": 0.20},
    },
    "silverwolf": {
        "name": "System Override",
        "type": "Fortune",
        "desc": "+28% Rare+ drop luck on pulls and expeditions.",
        "buff": {"luck_mult": 0.28},
    },
    "sw999": {
        "name": "Lv.999 Root Access",
        "type": "Fortune",
        "desc": "+35% Rare+ drop luck & +1 bonus fragment per claim.",
        "buff": {"luck_mult": 0.35, "extra_drop": 1},
    },
    "aha": {
        "name": "Elation's Punchline",
        "type": "Wildcard",
        "desc": "+30% Rare+ drop luck, +20% Coins & +0.15x Synergy.",
        "buff": {"luck_mult": 0.30, "coin_mult": 0.20, "synergy_flat": 0.15},
    },
    "theherta": {
        "name": "Genius Society #83",
        "type": "Research",
        "desc": "+1 bonus fragment per expedition & +20% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.20},
    },
    "feixiao": {
        "name": "Flying Aureus",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +20% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.20},
    },
    "jingyuan": {
        "name": "Lightning-Lord",
        "type": "Economy",
        "desc": "+25% Coin income & +10% Rare+ drop luck.",
        "buff": {"coin_mult": 0.25, "luck_mult": 0.10},
    },
    "danhengil": {
        "name": "Fulgurant Leap",
        "type": "Economy",
        "desc": "+25% Coin income & +0.10x flat Museum Synergy.",
        "buff": {"coin_mult": 0.25, "synergy_flat": 0.10},
    },
    "ruanmei": {
        "name": "Petals to Stream",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.20, "coin_mult": 0.15},
    },
    # --- GENSHIN IMPACT ---
    "furina": {
        "name": "Salon Solitaire",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.20, "coin_mult": 0.15},
    },
    "neuvillette": {
        "name": "Equitable Judgment",
        "type": "Economy",
        "desc": "+30% Coin income & +10% Rare+ drop luck.",
        "buff": {"coin_mult": 0.30, "luck_mult": 0.10},
    },
    "arlecchino": {
        "name": "Balemoon Rising",
        "type": "Fortune",
        "desc": "+25% Rare+ drop luck & +15% Coin income.",
        "buff": {"luck_mult": 0.25, "coin_mult": 0.15},
    },
    "mavuika": {
        "name": "Blazing Sun",
        "type": "Expedition",
        "desc": "+1 bonus fragment per expedition & +20% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.20},
    },
    "raiden": {
        "name": "Musou Shinsetsu",
        "type": "Support",
        "desc": "Amplifies team abilities by +15% & +15% Coin income.",
        "buff": {"team_amp": 0.15, "coin_mult": 0.15},
    },
    "zhongli": {
        "name": "Planet Befall",
        "type": "Economy",
        "desc": "+25% Coin income & +0.10x flat Museum Synergy.",
        "buff": {"coin_mult": 0.25, "synergy_flat": 0.10},
    },
    "nahida": {
        "name": "Illusory Heart",
        "type": "Synergy",
        "desc": "+0.20x flat Museum Synergy & +15% Rare+ drop luck.",
        "buff": {"synergy_flat": 0.20, "luck_mult": 0.15},
    },
    # --- WUTHERING WAVES ---
    "shorekeeper": {
        "name": "Stellarealm",
        "type": "Support",
        "desc": "Amplifies all other team members' abilities by +20%.",
        "buff": {"team_amp": 0.20},
    },
    "camellya": {
        "name": "Ephemeral Blossom",
        "type": "Fortune",
        "desc": "+25% Rare+ drop luck & +15% Coin income.",
        "buff": {"luck_mult": 0.25, "coin_mult": 0.15},
    },
    "jinhsi": {
        "name": "Illuminous Epiphany",
        "type": "Economy",
        "desc": "+25% Coin income & +15% Rare+ drop luck.",
        "buff": {"coin_mult": 0.25, "luck_mult": 0.15},
    },
    "changli": {
        "name": "Radiance of Fealty",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +15% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.15},
    },
    "carlotta": {
        "name": "Fatal Finale",
        "type": "Economy",
        "desc": "+28% Coin income & +12% Rare+ drop luck.",
        "buff": {"coin_mult": 0.28, "luck_mult": 0.12},
    },
    # --- ZENLESS ZONE ZERO ---
    "miyabi": {
        "name": "Frostburn Slash",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +20% Rare+ luck.",
        "buff": {"extra_drop": 1, "luck_mult": 0.20},
    },
    "astra": {
        "name": "Cadenza of Stars",
        "type": "Support",
        "desc": "Amplifies team abilities by +18% & +0.12x flat Synergy.",
        "buff": {"team_amp": 0.18, "synergy_flat": 0.12},
    },
    "ellen": {
        "name": "Sharknami",
        "type": "Expedition",
        "desc": "+22% Coin income & +15% Rare+ drop luck.",
        "buff": {"coin_mult": 0.22, "luck_mult": 0.15},
    },
    "caesar": {
        "name": "Sons of Calydon",
        "type": "Synergy",
        "desc": "+0.18x flat Museum Synergy & +15% Coin income.",
        "buff": {"synergy_flat": 0.18, "coin_mult": 0.15},
    },
    # --- ARKNIGHTS: ENDFIELD ---
    "endministrator": {
        "name": "Originium Protocol",
        "type": "Command",
        "desc": "+20% Coin income, +20% Rare+ luck & +0.15x Synergy.",
        "buff": {"coin_mult": 0.20, "luck_mult": 0.20, "synergy_flat": 0.15},
    },
    "laevatain": {
        "name": "Twilight Flame",
        "type": "Excavation",
        "desc": "+1 bonus fragment per expedition & +20% Coin income.",
        "buff": {"extra_drop": 1, "coin_mult": 0.20},
    },
    "perlica": {
        "name": "Endfield Logistics",
        "type": "Support",
        "desc": "Amplifies team abilities by +15% & +15% Coin income.",
        "buff": {"team_amp": 0.15, "coin_mult": 0.15},
    },
}

DEFAULT_ABILITY: dict = {
    "name": "Multiverse Resonance",
    "type": "Passive",
    "desc": "+10% Coin income & +10% Rare+ drop luck.",
    "buff": {"coin_mult": 0.10, "luck_mult": 0.10},
}


def _norm_slug(slug: str) -> str:
  return re.sub(r"[^a-z0-9]", "", (slug or "").strip().lower())


def get_character_ability(slug: str) -> dict:
  clean = _norm_slug(slug)
  return CHARACTER_ABILITIES.get(clean, DEFAULT_ABILITY)


def get_team_buffs(team_slugs: list[str]) -> dict:
  """
    Tính tổng buff cộng dồn từ đội hình tối đa 4 nhân vật.
    Nếu trong đội có nhân vật buff 'team_amp' (như Sunday, Shorekeeper, Robin...),
    các chỉ số coin_mult, luck_mult, synergy_flat của cả đội sẽ được khuếch đại thêm.
    """
  unique_slugs = []
  for s in team_slugs or []:
    c = _norm_slug(s)
    if c and c not in unique_slugs:
      unique_slugs.append(c)
  unique_slugs = unique_slugs[:4]

  total_coin = 0.0
  total_luck = 0.0
  total_synergy = 0.0
  total_extra_drop = 0
  team_amp = 0.0

  for slug in unique_slugs:
    ab = get_character_ability(slug)
    b = ab.get("buff", {})
    total_coin += float(b.get("coin_mult", 0.0))
    total_luck += float(b.get("luck_mult", 0.0))
    total_synergy += float(b.get("synergy_flat", 0.0))
    total_extra_drop += int(b.get("extra_drop", 0))
    team_amp += float(b.get("team_amp", 0.0))

  amp_mult = 1.0 + team_amp
  return {
      "coin_mult": round(total_coin * amp_mult, 4),
      "luck_mult": round(total_luck * amp_mult, 4),
      "synergy_flat": round(total_synergy * amp_mult, 4),
      "extra_drop": total_extra_drop,
      "team_amp": round(team_amp, 4),
  }


def _wrap_text(text: str, max_chars: int = 34, max_lines: int = 3) -> list[str]:
  words = (text or "").split()
  if not words:
    return []
  lines = []
  cur = ""
  for w in words:
    cand = f"{cur} {w}".strip() if cur else w
    if len(cand) <= max_chars:
      cur = cand
    else:
      if cur:
        lines.append(cur)
      cur = w
      if len(lines) >= max_lines:
        break
  if cur and len(lines) < max_lines:
    lines.append(cur)
  if len(lines) == max_lines and len(" ".join(words)) > len(" ".join(lines)):
    lines[-1] = lines[-1][: max(0, max_chars - 3)] + "..."
  return lines


def _load_art_image(item: dict) -> "Image.Image | None":
  img_path = item.get("image_path")
  if img_path and os.path.isfile(img_path):
    try:
      with Image.open(img_path) as im:
        return im.convert("RGBA")
    except Exception as exc:
      print(f"[ASTRIX][render_team_banner] Failed opening local {img_path}: {exc}")

  raw_name = (item.get("name") or "").strip()
  slug = _norm_slug(raw_name)
  if not slug:
    return None

  game = (item.get("game") or "hsr").strip().lower()
  games_to_try = []
  for g in (game, "hsr", "gi", "wuwa", "zzz", "ae"):
    if g and g not in games_to_try:
      games_to_try.append(g)

  clean_parts = re.findall(r"[A-Za-z0-9]+", raw_name)
  stems = []
  for cand in (
      slug,
      "".join(clean_parts),
      "".join(p[:1].upper() + p[1:] for p in clean_parts),
      raw_name,
  ):
    if cand and cand not in stems:
      stems.append(cand)

  raw_base = (
      f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
  )
  for g in games_to_try:
    for stem in stems:
      for ext in SUPPORTED_IMAGE_EXTS:
        url = f"{raw_base}/images/{g}/character/{quote(stem + ext)}"
        try:
          req = Request(url, headers={"User-Agent": "ASTRIX-Bot/1.0"})
          with urlopen(req, timeout=4) as resp:
            if resp.status == 200:
              data = resp.read()
              if data:
                with Image.open(io.BytesIO(data)) as im:
                  return im.convert("RGBA")
        except Exception:
          continue

  print(f"[ASTRIX][render_team_banner] No image found for {raw_name!r} ({slug})")
  return None


def render_team_banner(
    entries: list[dict], max_slots: int = 4
) -> io.BytesIO:
  """
    Ghép 4 thẻ nhân vật theo chiều ngang (1220 x 430 px) kèm khung Rarity,
    ảnh nhân vật và mô tả Ability riêng trên từng thẻ.
    """
  if Image is None or ImageDraw is None or ImageFont is None:
    raise RuntimeError(
        "Pillow (`PIL`) is not installed yet. Add `Pillow` to"
        " requirements.txt and redeploy."
    )

  card_w, card_h = 280, 390
  gap = 18
  padding = 20
  total_w = padding * 2 + max_slots * card_w + (max_slots - 1) * gap
  total_h = padding * 2 + card_h

  rarity_colors = {
      "Mythic": (239, 68, 68),
      "Legendary": (245, 197, 66),
      "Epic": (168, 85, 247),
      "Rare": (59, 130, 246),
      "Uncommon": (34, 197, 94),
      "Common": (156, 163, 175),
  }

  canvas = Image.new("RGBA", (total_w, total_h), (20, 22, 28, 255))
  draw = ImageDraw.Draw(canvas)
  font = ImageFont.load_default()

  for idx in range(max_slots):
    x0 = padding + idx * (card_w + gap)
    y0 = padding
    x1 = x0 + card_w
    y1 = y0 + card_h

    item = entries[idx] if idx < len(entries) else {"empty": True}
    if item.get("empty"):
      draw.rounded_rectangle(
          [x0, y0, x1, y1],
          radius=16,
          fill=(32, 35, 44, 255),
          outline=(75, 85, 99, 255),
          width=2,
      )
      draw.text(
          (x0 + 82, y0 + 185),
          f"EMPTY SLOT {idx + 1}",
          fill=(156, 163, 175),
          font=font,
      )
      continue

    rarity = item.get("rarity", "Common")
    border_col = rarity_colors.get(rarity, (156, 163, 175))
    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=16,
        fill=(30, 33, 42, 255),
        outline=border_col,
        width=4,
    )

    # Khung ảnh nhân vật phía trên
    art_box = (x0 + 14, y0 + 14, x1 - 14, y0 + 244)
    draw.rounded_rectangle(art_box, radius=10, fill=(22, 24, 30, 255))

    art = _load_art_image(item)
    if art is not None:
      try:
        target_w = art_box[2] - art_box[0]
        target_h = art_box[3] - art_box[1]
        art.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
        paste_x = art_box[0] + (target_w - art.width) // 2
        paste_y = art_box[1] + (target_h - art.height) // 2
        canvas.alpha_composite(art, (paste_x, paste_y))
      except Exception as exc:
        print(f"[ASTRIX][render_team_banner] Composite error: {exc}")
        draw.text(
            (x0 + 95, y0 + 120), "NO IMAGE", fill=(120, 125, 135), font=font
        )
    else:
      draw.text(
          (x0 + 95, y0 + 120), "NO IMAGE", fill=(120, 125, 135), font=font
      )

    # Badge Slot & Game ở góc trên
    draw.rounded_rectangle(
        [x0 + 18, y0 + 18, x0 + 115, y0 + 38],
        radius=6,
        fill=(15, 17, 22, 220),
    )
    draw.text(
        (x0 + 24, y0 + 23),
        f"SLOT {idx + 1} • {item.get('game', 'HSR')}",
        fill=border_col,
        font=font,
    )

    # Tên nhân vật + Ability bên dưới
    name_txt = str(item.get("name", "Unknown"))[:28]
    ab_name = f"Skill: {item.get('ability_name', 'Passive')}"[:34]
    ab_lines = _wrap_text(item.get("ability_desc", ""), max_chars=36, max_lines=3)

    draw.text(
        (x0 + 16, y0 + 256), name_txt, fill=(255, 255, 255), font=font
    )
    draw.text(
        (x0 + 16, y0 + 278), ab_name, fill=border_col, font=font
    )
    for l_idx, line in enumerate(ab_lines):
      draw.text(
          (x0 + 16, y0 + 302 + l_idx * 18),
          line,
          fill=(209, 213, 219),
          font=font,
      )

  buf = io.BytesIO()
  canvas.save(buf, format="PNG")
  buf.seek(0)
  return buf
