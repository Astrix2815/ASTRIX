"""Native Discord renderers for the ASTRIX Stitch Hybrid UI.

The Stitch HTML pages are design specifications, not runtime Discord pages.
These renderers translate their layout language into Pillow artwork that is
attached to Discord embeds; native Discord controls remain interactive.
"""
from __future__ import annotations

import io
import os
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


def _paste_art(canvas, path, box, centering=(0.5, 0.15)):
    if not path or not os.path.isfile(str(path)):
        return False
    x0, y0, x1, y1 = box
    try:
        with Image.open(path) as src:
            art = ImageOps.fit(src.convert("RGB"), (x1-x0, y1-y0),
                               method=Image.Resampling.LANCZOS,
                               centering=centering)
        mask = Image.new("L", art.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, art.width-1, art.height-1),
                                               radius=12, fill=255)
        canvas.paste(art, (x0, y0), mask)
        return True
    except Exception:
        return False


def render_index_grid(items, title, metrics, page, total_pages, image_resolver):
    """Eight-card, four-column archive layout matching ASTRIX_STITCH_UI/index.html."""
    width, height = 1200, 770
    image = _base(width, height, "ARCHIVE INDEX", "MULTIVERSE CATALOG",
                  "Filter the archive • Choose an entry with the Discord controls below")
    draw = ImageDraw.Draw(image, "RGBA")

    # Header counters and the horizontal category/filter rail.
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
        art_box = (x+10, y+10, x+card_w-10, y+145)
        if not _paste_art(image, image_resolver(item), art_box):
            draw.rounded_rectangle(art_box, radius=9, fill=ui.SURFACE_SLOT,
                                   outline=(*accent, 110), width=1)
            _text(draw, (x+100, y+65), "PORTRAIT", 12, ui.ON_SUBTLE, True, True)
        draw.rounded_rectangle((x+14, y+14, x+58, y+36), radius=6,
                               fill=ui.SURFACE_ELEVATED)
        _text(draw, (x+20, y+19), f"#{page*8+i+1:03d}", 10, ui.ON_MUTED, True, True)
        draw.rounded_rectangle((x+card_w-102, y+14, x+card_w-14, y+36), radius=6,
                               fill=ui.SURFACE_ELEVATED, outline=accent, width=1)
        _text(draw, (x+card_w-94, y+19), rarity.upper()[:12], 10, accent, True, True)
        name = _fit_text(draw, item.get("name", "Unknown"), _font(17, True),
                         card_w-26, 30)
        _text(draw, (x+13, y+154), name, 17, ui.ON_SURFACE, True)
        game = str(item.get("game") or "HSR").upper()
        section = str(item.get("section") or item.get("subtitle") or "ARCHIVE")
        _text(draw, (x+13, y+181), f"{game}  •  {section[:20].upper()}", 10,
              ui.ON_MUTED, True, True)
        fragments = item.get("fragments", item.get("fragment_count", ""))
        fragment_text = f"{fragments}/3 FRAGS" if fragments != "" else "ARCHIVE ENTRY"
        _text(draw, (x+13, y+216), str(fragment_text), 10, ui.SECONDARY, True, True)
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
        art_box = (x+10, y+10, x+174, y+232)
        if not _paste_art(image, image_resolver(name, info), art_box):
            draw.rounded_rectangle(art_box, radius=10, fill=ui.SURFACE_SLOT)
            _text(draw, (x+48, y+112), "RELIC ART", 11, ui.ON_SUBTLE, True, True)
        tx = x+194
        _text(draw, (tx, y+26), f"EXHIBIT  {page*4+i+1:02d}", 10,
              ui.ON_SUBTLE, True, True)
        _text(draw, (tx, y+54), _fit_text(draw, name, _font(21, True), 320, 34),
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
    """Four-slot team lineup plus the compact buff summary from the Stitch design."""
    width, height = 1200, 760
    image = _base(width, height, "ACTIVE TEAM", "YOUR ACTIVE TEAM",
                  "Interactive slot, character & armament loadout preview")
    draw = ImageDraw.Draw(image, "RGBA")
    active_count = sum(1 for e in entries if not e.get("empty"))
    _metric_strip(draw, [f"ACTIVE SLOTS  {active_count}/4",
                         "EDIT WITH DISCORD CONTROLS", "CHARACTER + ARMAMENT"], width, 150)
    card_w, gap, top = 270, 14, 212
    for i in range(4):
        x = 38 + i*(card_w+gap)
        entry = entries[i] if i < len(entries) else {"empty": True}
        selected = bool(entry.get("selected"))
        rarity = str(entry.get("rarity") or "Common")
        accent = ui.PRIMARY if selected else RARITY.get(rarity, ui.OUTLINE)
        draw.rounded_rectangle((x, top, x+card_w, top+326), radius=15,
                               fill=ui.SURFACE_LOW, outline=accent,
                               width=3 if selected else 1)
        _text(draw, (x+14, top+12), f"SLOT 0{i+1}  •  {'SELECTED' if selected else 'ACTIVE'}",
              10, accent, True, True)
        _text(draw, (x+card_w-62, top+12), f"LV.{entry.get('level',80)}",
              10, ui.ON_MUTED, True, True)
        art_box = (x+10, top+38, x+card_w-10, top+190)
        if not entry.get("empty"):
            art = None
            try:
                art = image_loader(entry)
            except Exception:
                art = None
            if art is not None:
                try:
                    thumb = ImageOps.fit(art.convert("RGB"), (art_box[2]-art_box[0], art_box[3]-art_box[1]),
                                         method=Image.Resampling.LANCZOS, centering=(0.5,0.14))
                    image.paste(thumb, (art_box[0], art_box[1]))
                except Exception:
                    pass
                finally:
                    try: art.close()
                    except Exception: pass
            else:
                _paste_art(image, entry.get("image_path") or entry.get("local_image"), art_box)
        else:
            draw.rounded_rectangle(art_box, radius=10, fill=ui.SURFACE_SLOT,
                                   outline=ui.OUTLINE, width=1)
            _text(draw, (x+94, top+102), "EMPTY", 12, ui.ON_SUBTLE, True, True)
        name = "EMPTY SLOT" if entry.get("empty") else entry.get("name", "Unknown")
        _text(draw, (x+14, top+204), _fit_text(draw, name, _font(17, True), card_w-28, 28),
              17, ui.ON_SURFACE, True)
        _text(draw, (x+14, top+232), f"{str(entry.get('game') or '—').upper()}  •  {rarity.upper()}",
              10, accent, True, True)
        _text(draw, (x+14, top+258), "ARMAMENT", 9, ui.ON_SUBTLE, True, True)
        _text(draw, (x+14, top+276), _fit_text(draw, entry.get("armament") or "No Armament",
              _font(12, True), card_w-28, 28), 12, ui.ON_MUTED, True)
    # Lower stat strip mirrors the source HTML's Coin / Drop Luck / Synergy / Extra Drop.
    buffs = team_buffs or {}
    labels = [
        ("COIN BUFF", f"+{float(buffs.get('coin_mult', 0) or 0)*100:.1f}%"),
        ("DROP LUCK", f"+{float(buffs.get('luck_mult', 0) or 0)*100:.1f}%"),
        ("TEAM SYNERGY", f"+{float(buffs.get('synergy_flat', 0) or 0):.2f}×"),
        ("EXTRA DROP", f"+{int(buffs.get('extra_drop', 0) or 0)}"),
    ]
    for i, (label, value) in enumerate(labels):
        x = 38+i*284
        draw.rounded_rectangle((x, 565, x+270, 632), radius=11,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
        _text(draw, (x+14, 575), label, 10, ui.ON_MUTED, True, True)
        _text(draw, (x+14, 596), value, 18, ui.SECONDARY, True)
    return image.convert("RGB")

def render_profile_dashboard(player, display_name, avatar_bytes, pool, total, achievement_total,
                             shard_key, find_image, tab="overview", image_loader=None):
    """Image-first profile pages. Each page is a full canvas; navigation lives in Discord."""
    width, height = 1200, 820
    tab = str(tab or "overview").lower()
    stones = player.get("stones") or {}
    shards = int(player.get(shard_key, player.get("astral_shards", player.get("shards", 0))) or 0)
    restored = len(player.get("completed", []) or [])
    rate = restored / max(1, total)
    streak = max(int(player.get("streak", 0) or 0), int(player.get("daily_streak", 0) or 0))
    name = str(display_name or "Curator")[:28]
    title = str(player.get("equipped_title") or "Unassigned")[:32]
    level = int(player.get("museum_lv", 1) or 1)

    if tab == "team":
        team = [str(x) for x in (player.get("team") or []) if isinstance(x, str) and x][:4]
        entries = []
        for member in team:
            info = pool.get(member) or {}
            path = info.get("local_image") or find_image(member, info)
            entries.append({
                "name": member, "game": info.get("game", "HSR"),
                "rarity": info.get("rarity", "Common"),
                "image_path": path if path and os.path.isfile(str(path)) else None,
                "image_url": path if isinstance(path, str) and path.startswith(("http://", "https://")) else None,
                "armament": info.get("armament") or "",
                "empty": False,
            })
        while len(entries) < 4:
            entries.append({"empty": True})
        def load_art(entry):
            if callable(image_loader):
                try:
                    return image_loader(entry)
                except Exception:
                    return None
            path = entry.get("image_path")
            if not path or not os.path.isfile(path):
                return None
            try:
                with Image.open(path) as src:
                    return src.convert("RGB")
            except Exception:
                return None
        team_image = render_team_banner(entries, load_art)
        # Keep every Profile carousel page at the same full-canvas dimensions.
        page = Image.new("RGB", (width, height), ui.SURFACE)
        page.paste(team_image.convert("RGB"), (0, (height - team_image.height) // 2))
        return page

    image = Image.new("RGBA", (width, height), (*ui.SURFACE, 255))
    draw = ImageDraw.Draw(image, "RGBA")
    for x in range(24, width-20, 22):
        for y in range(24, height-20, 22):
            draw.point((x, y), fill=(*ui.SECONDARY, 20))
    ui.gradient_bar(draw, width, 18, (ui.PRIMARY, ui.SECONDARY, ui.PRIMARY), height=6, inset=20)

    if tab == "overview":
        # Large avatar-led hero: remove the crowded top labels and let the image lead.
        draw.rounded_rectangle((28, 32, 1172, 788), radius=26,
                               fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=2)
        avatar_box = (58, 58, 510, 762)
        draw.rounded_rectangle(avatar_box, radius=22, fill=ui.SURFACE_SLOT,
                               outline=ui.OUTLINE, width=2)
        avatar_ok = False
        if avatar_bytes:
            try:
                with Image.open(io.BytesIO(avatar_bytes)) as src:
                    art = ImageOps.fit(src.convert("RGB"), (avatar_box[2]-avatar_box[0], avatar_box[3]-avatar_box[1]),
                                       method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
                mask = Image.new("L", art.size, 0)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, art.width-1, art.height-1), radius=18, fill=255)
                image.paste(art, (avatar_box[0], avatar_box[1]), mask)
                avatar_ok = True
            except Exception:
                avatar_ok = False
        if not avatar_ok:
            draw.ellipse((170, 250, 398, 478), fill=ui.SURFACE_ELEVATED, outline=ui.PRIMARY, width=4)
            _text(draw, (230, 344), "ASTRIX", 30, ui.ON_MUTED, True, True)

        _text(draw, (558, 108), name, 46, ui.ON_SURFACE, True)
        _text(draw, (562, 174), title.upper(), 18, ui.MYTHIC, True, True)
        _text(draw, (562, 244), f"CURATOR LEVEL  {level}", 17, ui.SECONDARY, True, True)
        draw.rounded_rectangle((560, 306, 1138, 330), radius=12, fill=ui.SURFACE_SLOT, outline=ui.OUTLINE, width=1)
        fill_w = int(574 * min(1.0, max(0.0, rate)))
        if fill_w:
            draw.rounded_rectangle((560, 306, 560+fill_w, 330), radius=12, fill=ui.SUCCESS)
        _text(draw, (562, 350), f"{restored:,} / {max(1,total):,} DISCOVERIES RESTORED", 15, ui.ON_MUTED, True, True)
        stats = [
            ("COINS", f"{int(player.get('coins', 0) or 0):,}", ui.PRIMARY),
            ("ASTRAL SHARDS", f"{shards:,}", ui.SECONDARY),
            ("DAILY STREAK", f"{streak} DAYS", ui.SUCCESS),
        ]
        for i, (label, value, color) in enumerate(stats):
            x = 558 + i*198
            draw.rounded_rectangle((x, 438, x+184, 548), radius=14, fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=1)
            _text(draw, (x+14, 458), label, 11, ui.ON_MUTED, True, True)
            _text(draw, (x+14, 494), value, 20, color, True)

    elif tab == "resources":
        _text(draw, (54, 54), "RESOURCE VAULT", 30, ui.ON_SURFACE, True)
        _text(draw, (58, 100), name.upper(), 14, ui.ON_MUTED, True, True)
        values = [
            ("COINS", f"{int(player.get('coins', 0) or 0):,}", ui.PRIMARY),
            ("ASTRAL SHARDS", f"{shards:,}", ui.SECONDARY),
            ("ROUGH GEODES", f"{int(stones.get('rough', 0) or 0):,}", ui.ON_SURFACE),
            ("ASTRAL GEODES", f"{int(stones.get('astral', 0) or 0):,}", ui.SECONDARY),
            ("PRIMORDIAL GEODES", f"{int(stones.get('primordial', 0) or 0):,}", ui.MYTHIC),
            ("DAILY STREAK", f"{streak} DAYS", ui.SUCCESS),
        ]
        for i, (label, value, color) in enumerate(values):
            col, row = i % 3, i // 3
            x, y = 48 + col*376, 178 + row*280
            draw.rounded_rectangle((x, y, x+344, y+232), radius=20, fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=2)
            draw.rounded_rectangle((x+22, y+22, x+322, y+210), radius=15, fill=ui.SURFACE_CARD, outline=ui.OUTLINE_SUBTLE, width=1)
            _text(draw, (x+48, y+70), label, 14, ui.ON_MUTED, True, True)
            _text(draw, (x+48, y+122), value, 34, color, True)

    elif tab == "progression":
        _text(draw, (54, 54), "CURATOR PROGRESSION", 30, ui.ON_SURFACE, True)
        _text(draw, (58, 100), "COLLECTION • MUSEUM • ACHIEVEMENTS", 14, ui.ON_MUTED, True, True)
        achievements = len(player.get("achievements", []) or [])
        rows = [
            ("COLLECTION RESTORED", f"{restored:,} / {max(1,total):,}", f"{rate*100:.1f}%", ui.SUCCESS),
            ("MUSEUM LEVEL", f"LEVEL {level}", "MUSEUM", ui.PRIMARY),
            ("EXCAVATION LEVEL", f"LEVEL {int(player.get('dig_lv', 1) or 1)}", "EXPEDITION", ui.SECONDARY),
            ("ACHIEVEMENTS", f"{achievements:,} / {achievement_total:,}", "MILESTONES", ui.MYTHIC),
        ]
        for i, (label, value, note, color) in enumerate(rows):
            x, y = 54, 166 + i*146
            draw.rounded_rectangle((x, y, 1146, y+116), radius=16, fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=1)
            _text(draw, (x+28, y+20), label, 13, ui.ON_MUTED, True, True)
            _text(draw, (x+28, y+54), value, 26, color, True)
            _text(draw, (900, y+56), note, 13, ui.ON_SUBTLE, True, True)
    else:
        _text(draw, (54, 54), "CURATOR PROFILE", 30, ui.ON_SURFACE, True)
        _text(draw, (58, 100), name.upper(), 14, ui.ON_MUTED, True, True)
    return image.convert("RGB")

def to_png_bytes(image):
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
