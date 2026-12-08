"""Native Discord renderers for the ASTRIX Stitch Hybrid UI.

The Stitch HTML pages are design specifications, not runtime Discord pages.
These renderers translate their layout language into Pillow artwork that is
attached to Discord embeds; native Discord controls remain interactive.
"""
from __future__ import annotations

import io
import os
from functools import lru_cache
from PIL import Image, ImageDraw, ImageOps
from museum import stitch_ui as ui
from museum.ui_assets import load_font

RARITY = {
    "Mythic": ui.MYTHIC, "Legendary": ui.LEGENDARY, "Epic": ui.EPIC,
    "Rare": ui.RARE, "Uncommon": ui.SUCCESS, "Common": ui.ON_MUTED,
}


def _font(size: int, bold: bool = False, mono: bool = False):
    return load_font(size, bold, mono)


def _text(draw, xy, value, size=18, color=None, bold=False, mono=False):
    draw.text(xy, str(value), font=_font(size, bold, mono),
              fill=color or ui.ON_SURFACE)


def _fit_text(draw, value, font, max_width: int, max_chars: int = 40) -> str:
    value = " ".join(str(value or "").split())[:max_chars]
    while value and draw.textlength(value, font=font) > max_width:
        value = value[:-2].rstrip() + "…"
    return value


def _base(width: int, height: int, eyebrow: str, title: str, subtitle: str):
    image = Image.new("RGBA", (width, height), (*ui.SURFACE, 255))
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rounded_rectangle((18, 18, width-18, height-18), radius=24,
                           fill=ui.SURFACE, outline=ui.OUTLINE, width=2)
    for x in range(30, width-24, 24):
        for y in range(30, height-24, 24):
            draw.point((x, y), fill=ui.SECONDARY)
    ui.gradient_bar(draw, width, 20, (ui.SECONDARY, ui.PRIMARY, ui.SECONDARY),
                    height=5, inset=24)
    _text(draw, (48, 42), f"ASTRIX  /  {eyebrow.upper()}", 17, ui.SECONDARY, True, True)
    title_font = _font(36, True)
    _text(draw, (46, 72), _fit_text(draw, title, title_font, width-100, 58),
          36, ui.ON_SURFACE, True)
    _text(draw, (48, 122), subtitle, 16, ui.ON_MUTED)
    return image


def _metric_strip(draw, metrics, width: int, y: int = 154):
    values = [str(x)[:26] for x in metrics[:4]]
    if not values:
        return
    gap, left, right = 10, 42, width-42
    card_w = (right-left-gap*(len(values)-1)) // len(values)
    for i, value in enumerate(values):
        x = left + i*(card_w+gap)
        draw.rounded_rectangle((x, y, x+card_w, y+42), radius=10,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        draw.ellipse((x+12, y+17, x+20, y+25), fill=ui.PRIMARY)
        _text(draw, (x+28, y+12), value, 15, ui.ON_SURFACE, True, True)


@lru_cache(maxsize=320)
def _cached_art_fit(path: str, width: int, height: int, mtime_ns: int):
    """Decode and fit one local artwork once; preserve the complete character."""
    try:
        with Image.open(path) as src:
            return ImageOps.contain(
                src.convert("RGBA"), (width, height),
                method=Image.Resampling.LANCZOS,
            ).copy()
    except Exception:
        return None


def _paste_art(canvas, path, box, centering=(0.5, 0.15)):
    """Draw full character art without cropping; reuse decoded previews between pages."""
    if not path or not os.path.isfile(str(path)):
        return False
    x0, y0, x1, y1 = box
    try:
        stat = os.stat(path)
        art = _cached_art_fit(str(path), x1-x0, y1-y0, stat.st_mtime_ns)
        if art is None:
            return False
        px = x0 + ((x1-x0)-art.width)//2
        py = y0 + ((y1-y0)-art.height)//2
        canvas.paste(art, (px, py), art.getchannel("A"))
        return True
    except Exception:
        return False


def _paste_full_art(canvas, art, box, bottom_align=True):
    """Paste complete character artwork without cropping or stretching it."""
    if art is None:
        return False
    x0, y0, x1, y1 = box
    try:
        fitted = ImageOps.contain(
            art.convert("RGBA"), (x1-x0, y1-y0),
            method=Image.Resampling.LANCZOS,
        )
        px = x0 + (x1-x0-fitted.width)//2
        py = y1-fitted.height if bottom_align else y0 + (y1-y0-fitted.height)//2
        canvas.alpha_composite(
            Image.new("RGBA", (x1-x0, y1-y0), (*ui.SURFACE_SLOT, 255)),
            (x0, y0),
        )
        canvas.alpha_composite(fitted, (px, py))
        return True
    except Exception:
        return False


def render_index_grid(items, title, metrics, page, total_pages, image_resolver,
                      detail_item=None, detail_resolver=None):
    """Eight-entry archive with readable side-by-side cards and an optional detail panel."""
    width, height = 1200, 1530 if detail_item else 770
    image = _base(width, height, "ARCHIVE INDEX", "MULTIVERSE CATALOG",
                  "Filter the archive • Choose an entry with the Discord controls below")
    draw = ImageDraw.Draw(image, "RGBA")

    for i, label in enumerate((metrics or [])[:1] + [f"PAGE  {page+1}/{max(1,total_pages)}"]):
        x = 720 + i * 208
        draw.rounded_rectangle((x, 48, x+194, 112), radius=12,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        _text(draw, (x+14, 57), ("DISCOVERED" if i == 0 else "PAGE"), 11,
              ui.ON_MUTED, True, True)
        value = str(label).split("  ", 1)[-1] if "  " in str(label) else str(label)
        _text(draw, (x+14, 78), _fit_text(draw, value, _font(22, True), 166, 20),
              22, ui.SUCCESS if i == 0 else ui.ON_SURFACE, True)

    draw.line((38, 145, width-38, 145), fill=ui.OUTLINE_SUBTLE, width=2)
    _text(draw, (42, 160), f"TAB: {str(title).upper()}", 13, ui.PRIMARY, True, True)
    rail = [str(x) for x in (metrics or [])[2:4]]
    for i, label in enumerate(rail):
        x = 280 + i*220
        draw.rounded_rectangle((x, 153, x+204, 185), radius=8,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        _text(draw, (x+10, 161), label, 12, ui.ON_SURFACE, True, True)
    legend = [("MYTHIC", ui.MYTHIC), ("LEGEND", ui.LEGENDARY),
              ("EPIC", ui.EPIC), ("RARE", ui.RARE)]
    lx = 760
    for label, color in legend:
        draw.ellipse((lx, 164, lx+9, 173), fill=color)
        _text(draw, (lx+14, 160), label, 10, color, True, True)
        lx += 105

    left, gap, card_w, card_h = 38, 12, 270, 254
    top = 205
    for i in range(8):
        col, row = i % 4, i // 4
        x, y = left + col*(card_w+gap), top + row*(card_h+12)
        item = items[i] if i < len(items) else None
        if not item:
            continue
        rarity = str(item.get("rarity") or "Common")
        accent = RARITY.get(rarity, ui.ON_MUTED)
        draw.rounded_rectangle((x, y, x+card_w, y+card_h), radius=13,
                               fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=1)
        art_box = (x+10, y+40, x+118, y+244)
        if not _paste_art(image, image_resolver(item), art_box):
            draw.rounded_rectangle(art_box, radius=9, fill=ui.SURFACE_SLOT,
                                   outline=(*accent, 110), width=1)
            _text(draw, (x+22, y+132), "NO ART", 10, ui.ON_SUBTLE, True, True)
        draw.rounded_rectangle((x+14, y+12, x+58, y+34), radius=6,
                               fill=ui.SURFACE_ELEVATED)
        _text(draw, (x+20, y+17), f"#{page*8+i+1:03d}", 10, ui.ON_MUTED, True, True)
        tx = x+130
        _text(draw, (tx, y+18), rarity.upper()[:12], 10, accent, True, True)
        name = _fit_text(draw, item.get("name", "Unknown"), _font(16, True),
                         card_w-142, 24)
        _text(draw, (tx, y+48), name, 16, ui.ON_SURFACE, True)
        game = str(item.get("game") or "HSR").upper()
        section = str(item.get("section") or item.get("subtitle") or "ARCHIVE")
        _text(draw, (tx, y+82), game, 11, ui.SECONDARY, True, True)
        _text(draw, (tx, y+104), _fit_text(draw, section, _font(11), card_w-142, 26),
              11, ui.ON_MUTED)
        subtitle = str(item.get("subtitle") or item.get("lore") or "")
        if subtitle:
            _text(draw, (tx, y+140), _fit_text(draw, subtitle, _font(10), card_w-142, 42),
                  10, ui.ON_MUTED)
        fragments = item.get("fragments", item.get("fragment_count", ""))
        fragment_text = f"{fragments}/3 FRAGS" if fragments != "" else "ARCHIVE ENTRY"
        _text(draw, (tx, y+218), str(fragment_text), 10, ui.SECONDARY, True, True)

    if detail_item:
        panel_top = 780
        draw.rounded_rectangle((38, panel_top, width-38, height-28), radius=18,
                               fill=ui.SURFACE_LOW, outline=ui.PRIMARY, width=2)
        _text(draw, (width//2-170, panel_top+18), "SELECTED CHARACTER  /  FULL DETAIL",
              13, ui.PRIMARY, True, True)

        # A dedicated centered portrait stage: never place the full-art preview beside text.
        art_box = (300, panel_top+52, 900, panel_top+510)
        draw.rounded_rectangle((art_box[0]-12, art_box[1]-8, art_box[2]+12, art_box[3]+8),
                               radius=14, fill=ui.SURFACE_SLOT, outline=ui.OUTLINE, width=1)
        art_path = detail_resolver(detail_item) if callable(detail_resolver) else None
        if not _paste_art(image, art_path, art_box):
            _text(draw, (width//2-92, panel_top+260), "ARTWORK UNAVAILABLE",
                  12, ui.ON_SUBTLE, True, True)

        # Caption is a separate full-width block below the artwork; long lore wraps naturally.
        name = str(detail_item.get("name") or "Unknown")
        rarity = str(detail_item.get("rarity") or "Common")
        game = str(detail_item.get("game") or "HSR").upper()
        section = str(detail_item.get("section") or detail_item.get("subtitle") or "Archive")
        title_font = _font(28, True)
        name_width = draw.textlength(name, font=title_font)
        _text(draw, (max(62, int((width-name_width)/2)), panel_top+530),
              _fit_text(draw, name, title_font, width-124, 60), 28, ui.ON_SURFACE, True)

        meta = f"{game}  •  {rarity.upper()}  •  {section.upper()}"
        meta_font = _font(13, True, True)
        meta_width = draw.textlength(meta, font=meta_font)
        _text(draw, (max(62, int((width-meta_width)/2)), panel_top+572),
              _fit_text(draw, meta, meta_font, width-124, 110), 13,
              RARITY.get(rarity, ui.SECONDARY), True, True)

        lore = str(detail_item.get("lore") or detail_item.get("subtitle") or
                   "No additional description available.").strip()
        body_font = _font(17)
        max_text_width = width-150
        lines, line = [], ""
        for word in lore.split():
            candidate = f"{line} {word}".strip()
            if draw.textlength(candidate, font=body_font) <= max_text_width:
                line = candidate
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
        # Keep the caption readable while allowing several wrapped lines.
        for j, caption_line in enumerate(lines[:7]):
            line_width = draw.textlength(caption_line, font=body_font)
            _text(draw, (int((width-line_width)/2), panel_top+612+j*27),
                  caption_line, 17, ui.ON_MUTED)
        _text(draw, (width//2-205, height-55),
              "Use the entry selector to switch the highlighted character.",
              11, ui.SECONDARY, True, True)

    _text(draw, (width-235, height-28), f"PAGE  {page+1}/{max(1,total_pages)}",
          12, ui.SECONDARY, True, True)
    return image.convert("RGB")

def render_unlock_grid(items, title, metrics, page, total_pages, image_resolver):
    """Six-card, three-column roster matching ASTRIX_STITCH_UI/unlock.html."""
    width, height = 1200, 790
    image = _base(width, height, "UNLOCKED COLLECTION",
                  f"{str(title or 'CURATOR').upper()}'S UNLOCKED ROSTER",
                  "Unlocked characters, armaments & shard restoration progress")
    draw = ImageDraw.Draw(image, "RGBA")
    # Two compact collection counters at the upper right, as in the source layout.
    for i, label in enumerate((metrics or [])[1:3]):
        x = 770 + i*190
        draw.rounded_rectangle((x, 48, x+176, 110), radius=11,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        _text(draw, (x+12, 57), ("CHARACTERS" if i == 0 else "WEAPONS"),
              10, ui.ON_MUTED, True, True)
        value = str(label).split("  ", 1)[-1] if "  " in str(label) else str(label)
        _text(draw, (x+12, 78), _fit_text(draw, value, _font(21, True), 150, 18),
              21, ui.PRIMARY if i == 0 else ui.SECONDARY, True)
    left, gap, card_w, card_h, top = 38, 14, 365, 276, 148
    for i in range(6):
        col, row = i % 3, i // 3
        x, y = left + col*(card_w+gap), top + row*(card_h+14)
        item = items[i] if i < len(items) else None
        if not item:
            continue
        rarity = str(item.get("rarity") or "Common")
        accent = RARITY.get(rarity, ui.ON_MUTED)
        owned = bool(item.get("is_unlocked"))
        draw.rounded_rectangle((x, y, x+card_w, y+card_h), radius=13,
                               fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=1)
        art_box = (x+10, y+10, x+112, y+160)
        if not _paste_art(image, image_resolver(item), art_box):
            draw.rounded_rectangle(art_box, radius=9, fill=ui.SURFACE_SLOT,
                                   outline=(*accent, 120), width=1)
            _text(draw, (x+28, y+76), "UNIT ART", 10, ui.ON_SUBTLE, True, True)
        _text(draw, (x+12, y+12), f"LV.{int(item.get('level',80) or 80)}",
              9, accent, True, True)
        tx = x+126
        _text(draw, (tx, y+18), f"{str(item.get('game') or 'HSR').upper()} • {str(item.get('section') or 'CHARACTER').upper()[:14]}",
              10, ui.ON_MUTED, True, True)
        _text(draw, (tx, y+40), rarity.upper(), 11, accent, True, True)
        _text(draw, (tx, y+66), _fit_text(draw, item.get('name', 'Unknown'),
              _font(17, True), card_w-140, 24), 17, ui.ON_SURFACE, True)
        effects = item.get("effects") or item.get("bonus") or ""
        if effects:
            _text(draw, (tx, y+96), _fit_text(draw, effects, _font(10), card_w-142, 30),
                  10, ui.ON_MUTED)
        status_color = ui.SUCCESS if owned else ui.ON_MUTED
        status = "✓ RESTORED" if owned else "◈ NOT RESTORED"
        draw.line((tx, y+190, x+card_w-12, y+190), fill=ui.OUTLINE_SUBTLE, width=1)
        _text(draw, (tx, y+204), status, 10, status_color, True, True)
        fragments = item.get("fragments", item.get("fragment_count", 0))
        _text(draw, (tx, y+229), f"{fragments}/3 FRAGMENTS", 10,
              ui.SECONDARY, True, True)
    _text(draw, (width-230, height-24), f"PAGE  {page+1}/{max(1,total_pages)}",
          12, ui.SECONDARY, True, True)
    return image.convert("RGB")

def render_museum_gallery(player, names, page, max_slots, synergy, pool, image_resolver):
    """Two-column exhibition hall with header KPIs and a compact active-games rail."""
    width, height = 1200, 820
    image = _base(width, height, "MULTIVERSE MUSEUM",
                  f"{str(player.get('museum_name') or 'CURATOR').upper()}'S EXHIBITION HALL",
                  "Multi-Game Synergy • Curate, display and upgrade your restored discoveries")
    draw = ImageDraw.Draw(image, "RGBA")
    metrics = [f"MUSEUM LV  {player.get('museum_lv',1)}",
               f"ON DISPLAY  {len(player.get('displayed',[]))}/{max_slots}",
               f"TOTAL SYNERGY  x{synergy:.2f}"]
    _metric_strip(draw, metrics, width, 150)
    shown = names[page*4:(page+1)*4]
    for i in range(4):
        col, row = i % 2, i // 2
        x, y = 38 + col*568, 215 + row*258
        name = shown[i] if i < len(shown) else None
        draw.rounded_rectangle((x, y, x+548, y+242), radius=15,
                               fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=1)
        if not name:
            _text(draw, (x+34, y+105), f"EMPTY PEDESTAL  /  {page*4+i+1:02d}",
                  14, ui.ON_SUBTLE, True, True)
            continue
        info = pool.get(name, {}) or {}
        rarity = str(info.get("rarity") or "Common")
        accent = RARITY.get(rarity, ui.ON_MUTED)
        art_box = (x+10, y+10, x+204, y+232)
        if not _paste_art(image, image_resolver(name, info), art_box):
            draw.rounded_rectangle(art_box, radius=10, fill=ui.SURFACE_SLOT)
            _text(draw, (x+48, y+112), "RELIC ART", 11, ui.ON_SUBTLE, True, True)
        tx = x+218
        _text(draw, (tx, y+26), f"EXHIBIT  {page*4+i+1:02d}", 10,
              ui.ON_SUBTLE, True, True)
        _text(draw, (tx, y+54), _fit_text(draw, name, _font(21, True), 294, 34),
              21, ui.ON_SURFACE, True)
        _text(draw, (tx, y+91), f"{str(info.get('game') or 'HSR').upper()} • {str(info.get('section') or 'ARCHIVE').upper()[:18]}",
              11, ui.ON_MUTED, True, True)
        draw.rounded_rectangle((tx, y+122, x+532, y+158),
                               radius=8, fill=ui.SURFACE_CARD, outline=accent, width=1)
        _text(draw, (tx+12, y+133), rarity.upper(), 12, accent, True, True)
        active = name in set(player.get("displayed", []) or [])
        _text(draw, (tx, y+184), "● ON DISPLAY" if active else "○ ARCHIVE",
              11, ui.SUCCESS if active else ui.ON_MUTED, True, True)
    games = sorted({str(pool.get(n, {}).get("game") or "HSR").upper() for n in names})
    _text(draw, (44, 748), "ACTIVE GAMES", 11, ui.SECONDARY, True, True)
    gx = 170
    for game in games[:7]:
        draw.rounded_rectangle((gx, 740, gx+76, 768), radius=7,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        _text(draw, (gx+10, 748), game, 10, ui.ON_SURFACE, True, True)
        gx += 86
    _text(draw, (width-230, 748), f"PAGE  {page+1}/{max(1,(len(names)+3)//4)}",
          12, ui.SECONDARY, True, True)
    return image.convert("RGB")

def render_team_banner(entries, image_loader, team_buffs=None):
    """Four-slot team layout with large portraits beside readable loadout details."""
    width, height = 1200, 790
    image = _base(width, height, "ACTIVE TEAM", "YOUR ACTIVE TEAM",
                  "Interactive slot, character & armament loadout preview")
    draw = ImageDraw.Draw(image, "RGBA")
    active_count = sum(1 for e in entries if not e.get("empty"))
    _metric_strip(draw, [f"ACTIVE SLOTS  {active_count}/4",
                         "EDIT WITH DISCORD CONTROLS", "CHARACTER + ARMAMENT"], width, 150)

    for i in range(4):
        col, row = i % 2, i // 2
        x, y = 38 + col*568, 212 + row*184
        entry = entries[i] if i < len(entries) else {"empty": True}
        selected = bool(entry.get("selected"))
        rarity = str(entry.get("rarity") or "Common")
        accent = ui.PRIMARY if selected else RARITY.get(rarity, ui.OUTLINE)
        draw.rounded_rectangle((x, y, x+548, y+168), radius=14,
                               fill=ui.SURFACE_LOW, outline=accent,
                               width=3 if selected else 1)
        _text(draw, (x+14, y+10), f"SLOT 0{i+1}  •  {'SELECTED' if selected else 'ACTIVE'}",
              10, accent, True, True)
        art_box = (x+12, y+34, x+172, y+156)
        if not entry.get("empty"):
            art = None
            try:
                art = image_loader(entry)
            except Exception:
                art = None
            if art is not None:
                try:
                    _paste_full_art(image, art, art_box, bottom_align=True)
                finally:
                    try: art.close()
                    except Exception: pass
            else:
                fallback_path = entry.get("image_path") or entry.get("local_image")
                if fallback_path and os.path.isfile(str(fallback_path)):
                    try:
                        with Image.open(fallback_path) as src:
                            _paste_full_art(image, src, art_box, bottom_align=True)
                    except Exception:
                        pass
                else:
                    draw.rounded_rectangle(art_box, radius=9, fill=ui.SURFACE_SLOT,
                                           outline=ui.OUTLINE, width=1)
            tx = x+188
            _text(draw, (tx, y+40), _fit_text(draw, entry.get("name", "Unknown"),
                  _font(19, True), 335, 34), 19, ui.ON_SURFACE, True)
            _text(draw, (tx, y+72), f"{str(entry.get('game') or '—').upper()}  •  {rarity.upper()}",
                  11, accent, True, True)
            _text(draw, (tx, y+102), "PASSIVE  /  ARMAMENT", 9, ui.ON_SUBTLE, True, True)
            ability = str(entry.get("ability_name") or "Passive")
            desc = str(entry.get("ability_desc") or "Boosts expedition output.")
            _text(draw, (tx, y+118), _fit_text(draw, f"{ability}: {desc}", _font(10),
                  335, 62), 10, ui.ON_MUTED)
            _text(draw, (tx, y+145), _fit_text(draw, f"ARM  {entry.get('armament') or 'No Armament'}",
                  _font(11, True), 335, 38), 11, ui.SECONDARY, True)
        else:
            draw.rounded_rectangle(art_box, radius=9, fill=ui.SURFACE_SLOT,
                                   outline=ui.OUTLINE, width=1)
            _text(draw, (x+48, y+88), "EMPTY", 12, ui.ON_SUBTLE, True, True)
            _text(draw, (x+158, y+74), "No character assigned to this slot",
                  13, ui.ON_MUTED)

    buffs = team_buffs or {}
    labels = [
        ("COIN BUFF", f"+{float(buffs.get('coin_mult', 0) or 0)*100:.1f}%"),
        ("DROP LUCK", f"+{float(buffs.get('luck_mult', 0) or 0)*100:.1f}%"),
        ("TEAM SYNERGY", f"+{float(buffs.get('synergy_flat', 0) or 0):.2f}×"),
        ("EXTRA DROP", f"+{int(buffs.get('extra_drop', 0) or 0)}"),
    ]
    for i, (label, value) in enumerate(labels):
        x = 38+i*284
        draw.rounded_rectangle((x, 610, x+270, 677), radius=11,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        _text(draw, (x+14, 620), label, 10, ui.ON_MUTED, True, True)
        _text(draw, (x+14, 641), value, 18, ui.SECONDARY, True)
    return image.convert("RGB")

def render_profile_dashboard(player, display_name, avatar_bytes, pool, total, achievement_total,
                             shard_key, find_image, tab="overview", image_loader=None):
    """Render the complete Stitch Profile dashboard in one persistent view."""
    width, height = 1200, 820
    stones = player.get("stones") or {}
    shards = int(player.get(shard_key, player.get("astral_shards", player.get("shards", 0))) or 0)
    restored = len(player.get("completed", []) or [])
    rate = restored / max(1, total)
    streak = max(int(player.get("streak", 0) or 0), int(player.get("daily_streak", 0) or 0))
    name = str(display_name or "Curator")[:28]
    title = str(player.get("equipped_title") or "Unassigned")[:32]
    level = int(player.get("museum_lv", 1) or 1)
    dig_level = int(player.get("dig_lv", 1) or 1)
    achievements = len(player.get("achievements", []) or [])
    team = [str(x) for x in (player.get("team") or []) if isinstance(x, str) and x][:4]

    image = Image.new("RGBA", (width, height), (*ui.SURFACE, 255))
    draw = ImageDraw.Draw(image, "RGBA")
    for x in range(20, width-16, 22):
        for y in range(20, height-16, 22):
            draw.point((x, y), fill=(*ui.SECONDARY, 18))
    ui.gradient_bar(draw, width, 18, (ui.PRIMARY, ui.SECONDARY, ui.PRIMARY), height=6, inset=20)

    def panel(box, radius=16):
        draw.rounded_rectangle(box, radius=radius, fill=ui.SURFACE_LOW,
                               outline=ui.OUTLINE, width=2)

    def label(x, y, value, color=ui.ON_MUTED, size=12):
        _text(draw, (x, y), str(value).upper(), size, color, True, True)

    def value(x, y, val, color=ui.ON_SURFACE, size=20):
        _text(draw, (x, y), val, size, color, True)

    # Top row follows profile.html: resources | identity | progression.
    top_y, top_h = 38, 414
    left, middle, right = (36, top_y, 390, top_y+top_h), (402, top_y, 798, top_y+top_h), (810, top_y, 1164, top_y+top_h)
    panel(left); panel(middle); panel(right)

    label(58, 58, "◈  RESOURCES  /  VAULT", ui.PRIMARY, 15)
    resource_rows = [
        ("COINS", f"{int(player.get('coins', 0) or 0):,}", ui.PRIMARY),
        ("ASTRAL SHARDS", f"{shards:,}", ui.SECONDARY),
    ]
    for i, (key, val, color) in enumerate(resource_rows):
        y = 104 + i*72
        draw.rounded_rectangle((56, y, 370, y+56), radius=11, fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        label(72, y+9, key, ui.ON_MUTED, 10)
        value(72, y+27, val, color, 19)
    geo_rows = [
        ("ROUGH", int(stones.get("rough", 0) or 0), ui.ON_SURFACE),
        ("ASTRAL", int(stones.get("astral", 0) or 0), ui.SECONDARY),
        ("PRIMORDIAL", int(stones.get("primordial", 0) or 0), ui.MYTHIC),
    ]
    for i, (key, val, color) in enumerate(geo_rows):
        x = 56 + i*106
        draw.rounded_rectangle((x, 278, x+100, 340), radius=9, fill=ui.SURFACE_CARD, outline=ui.OUTLINE_SUBTLE, width=1)
        label(x+8, 288, key, color, 8)
        value(x+8, 310, str(val), ui.ON_SURFACE, 17)
    label(58, 372, "DAILY STREAK", ui.ON_MUTED, 10)
    value(58, 393, f"{streak} DAYS", ui.SUCCESS, 17)

    # Curator identity card with the user's actual Discord avatar.
    label(428, 58, "ASTRIX  //  CURATOR PROFILE", ui.SECONDARY, 12)
    avatar_box = (514, 94, 686, 266)
    draw.ellipse(avatar_box, fill=ui.SURFACE_SLOT, outline=ui.PRIMARY, width=4)
    if avatar_bytes:
        try:
            with Image.open(io.BytesIO(avatar_bytes)) as src:
                art = ImageOps.fit(src.convert("RGB"), (avatar_box[2]-avatar_box[0]-8, avatar_box[3]-avatar_box[1]-8),
                                   method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
            mask = Image.new("L", art.size, 0)
            ImageDraw.Draw(mask).ellipse((0, 0, art.width-1, art.height-1), fill=255)
            image.paste(art, (avatar_box[0]+4, avatar_box[1]+4), mask)
        except Exception:
            _text(draw, (552, 164), "ASTRIX", 20, ui.ON_MUTED, True, True)
    else:
        _text(draw, (552, 164), "ASTRIX", 20, ui.ON_MUTED, True, True)
    name_font = _font(27, True)
    display = _fit_text(draw, name, name_font, 350, 28)
    _text(draw, (600-int(draw.textlength(display, font=name_font)/2), 286), display, 27, ui.ON_SURFACE, True)
    title_text = _fit_text(draw, title.upper(), _font(12, True, True), 340, 34)
    _text(draw, (600-int(draw.textlength(title_text, font=_font(12, True, True))/2), 326), title_text, 12, ui.MYTHIC, True, True)
    draw.rounded_rectangle((500, 356, 700, 386), radius=14, fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
    _text(draw, (548, 364), f"CURATOR  •  LV.{level}", 13, ui.SECONDARY, True, True)
    label(450, 405, f"COLLECTION  {rate*100:.1f}%  •  STREAK  {streak}D", ui.ON_MUTED, 9)

    # Progression / archive panel.
    label(832, 58, "↗  PROGRESSION  /  ARCHIVE", ui.SECONDARY, 14)
    progress_rows = [
        ("RESTORED", f"{restored:,} / {max(1,total):,}", ui.SUCCESS),
        ("MUSEUM  •  EXCAVATION", f"LV.{level}  •  LV.{dig_level}", ui.PRIMARY),
        ("ACHIEVEMENTS", f"{achievements:,} / {achievement_total:,}", ui.MYTHIC),
        ("MUSEUM SYNERGY", f"×{float(player.get('synergy', 1.0) or 1.0):.2f}", ui.SECONDARY),
    ]
    for i, (key, val, color) in enumerate(progress_rows):
        y = 105 + i*72
        draw.rounded_rectangle((832, y, 1142, y+56), radius=10, fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        label(848, y+8, key, ui.ON_MUTED, 9)
        value(848, y+27, val, color, 17)
    # Collection progress bar.
    draw.rounded_rectangle((832, 405, 1142, 420), radius=7, fill=ui.SURFACE_SLOT, outline=ui.OUTLINE, width=1)
    fill_w = int(306 * min(1.0, max(0.0, rate)))
    if fill_w:
        draw.rounded_rectangle((832, 405, 832+fill_w, 420), radius=7, fill=ui.SUCCESS)

    # Active team: 2x2 cards with full portraits on the left and readable captions on the right.
    team_box = (36, 468, 1164, 790)
    panel(team_box)
    label(58, 488, "♧  ACTIVE TEAM LINEUP", ui.PRIMARY, 14)
    label(900, 490, f"{len(team)}/4 DEPLOYED", ui.SECONDARY, 11)
    card_w, card_h, gap = 548, 112, 12
    for i in range(4):
        col, row = i % 2, i // 2
        x, y = 56 + col*(card_w+gap), 526 + row*124
        member = team[i] if i < len(team) else None
        draw.rounded_rectangle((x, y, x+card_w, y+card_h), radius=12,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        label(x+12, y+8, f"SLOT 0{i+1}", ui.ON_MUTED, 8)
        art_box = (x+12, y+28, x+154, y+104)
        if member:
            info = pool.get(member) or {}
            art_path = info.get("local_image") or find_image(member, info)
            loaded = False
            if callable(image_loader):
                try:
                    art_obj = image_loader({"name": member, **info, "local_image": art_path})
                    if art_obj is not None:
                        art = ImageOps.contain(art_obj.convert("RGB"),
                                               (art_box[2]-art_box[0], art_box[3]-art_box[1]),
                                               method=Image.Resampling.LANCZOS)
                        px = art_box[0] + ((art_box[2]-art_box[0])-art.width)//2
                        py = art_box[1] + ((art_box[3]-art_box[1])-art.height)//2
                        image.paste(art, (px, py))
                        try: art_obj.close()
                        except Exception: pass
                        loaded = True
                except Exception:
                    loaded = False
            if not loaded and art_path and os.path.isfile(str(art_path)):
                try:
                    with Image.open(art_path) as src:
                        art = ImageOps.contain(src.convert("RGB"),
                                               (art_box[2]-art_box[0], art_box[3]-art_box[1]),
                                               method=Image.Resampling.LANCZOS)
                    px = art_box[0] + ((art_box[2]-art_box[0])-art.width)//2
                    py = art_box[1] + ((art_box[3]-art_box[1])-art.height)//2
                    image.paste(art, (px, py))
                    loaded = True
                except Exception:
                    pass
            if not loaded:
                draw.rounded_rectangle(art_box, radius=8, fill=ui.SURFACE_SLOT,
                                       outline=ui.OUTLINE, width=1)
            tx = x+166
            member_name = _fit_text(draw, member, _font(16, True), 362, 30)
            _text(draw, (tx, y+28), member_name, 16, ui.ON_SURFACE, True)
            game = str(info.get("game") or "HSR").upper()
            rarity = str(info.get("rarity") or "Common").upper()
            _text(draw, (tx, y+54), f"{game}  •  {rarity}", 10,
                  RARITY.get(info.get("rarity", "Common"), ui.ON_MUTED), True, True)
            arm = (player.get("equipped_armaments") or {}).get(member) or info.get("armament") or "No Armament"
            _text(draw, (tx, y+78), _fit_text(draw, f"ARMAMENT  {arm}",
                  _font(10, True, True), 362, 34), 10, ui.SECONDARY, True, True)
        else:
            draw.rounded_rectangle(art_box, radius=8, fill=ui.SURFACE_SLOT,
                                   outline=ui.OUTLINE_SUBTLE, width=1)
            _text(draw, (x+118, y+48), "Empty slot  •  Assign from Team Builder",
                  12, ui.ON_MUTED)
    return image.convert("RGB")

def to_png_bytes(image):
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
