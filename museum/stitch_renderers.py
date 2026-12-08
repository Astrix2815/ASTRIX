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
    """Four portrait catalog cards, matching the Stitch Index card grid."""
    width, height = 1200, 590
    image = _base(width, height, "MULTIVERSE INDEX", title,
                  "Browse the archive • Select an entry below for its full details")
    draw = ImageDraw.Draw(image)
    _metric_strip(draw, metrics, width, 150)
    left, gap, card_w, card_h, top = 38, 12, 273, 338, 208
    for i in range(4):
        x = left + i*(card_w+gap)
        item = items[i] if i < len(items) else None
        if not item:
            draw.rounded_rectangle((x, top, x+card_w, top+card_h), radius=16,
                                   fill=ui.SURFACE_LOW, outline=ui.OUTLINE, width=2)
            _text(draw, (x+18, top+145), "NO ENTRY", 16, ui.ON_SUBTLE, True, True)
            continue
        rarity = str(item.get("rarity") or "Common")
        accent = RARITY.get(rarity, ui.ON_MUTED)
        draw.rounded_rectangle((x, top, x+card_w, top+card_h), radius=16,
                               fill=ui.SURFACE_CARD, outline=accent, width=2)
        art_box = (x+10, top+10, x+card_w-10, top+222)
        if not _paste_art(image, image_resolver(item), art_box):
            draw.rounded_rectangle(art_box, radius=12, fill=ui.SURFACE_SLOT)
            _text(draw, (x+75, top+105), "ARTWORK", 15, ui.ON_SUBTLE, True, True)
        name_font = _font(18, True)
        name = _fit_text(draw, item.get("name", "Unknown"), name_font, card_w-28, 34)
        _text(draw, (x+14, top+232), name, 18, ui.ON_SURFACE, True)
        _text(draw, (x+14, top+260), f"{str(item.get('game') or 'HSR').upper()}  •  {rarity.upper()}",
              13, accent, True, True)
        section = _fit_text(draw, item.get("section") or item.get("subtitle") or "Archive entry",
                            _font(13), card_w-28, 40)
        _text(draw, (x+14, top+285), section, 13, ui.ON_MUTED)
        draw.rounded_rectangle((x+14, top+310, x+card_w-14, top+330), radius=7,
                               fill=ui.SURFACE_ELEVATED)
        _text(draw, (x+22, top+311), f"ENTRY  {page*4+i+1:02d}", 11,
              ui.ON_SUBTLE, True, True)
    _text(draw, (width-190, height-42), f"PAGE  {page+1}/{total_pages}", 14,
          ui.SECONDARY, True, True)
    return image.convert("RGB")


def render_unlock_grid(items, title, metrics, page, total_pages, image_resolver):
    """Two-column ownership cards with a strong owned/locked state."""
    width, height = 1200, 900
    image = _base(width, height, "PERSONAL COLLECTION", title,
                  "Your roster at a glance • Ownership state is always visible")
    draw = ImageDraw.Draw(image)
    _metric_strip(draw, metrics, width, 150)
    left, gap, card_w, card_h, top = 38, 16, 554, 314, 208
    for i in range(4):
        x = left + (i % 2)*(card_w+gap)
        y = top + (i // 2)*(card_h+14)
        item = items[i] if i < len(items) else None
        if not item:
            continue
        rarity = str(item.get("rarity") or "Common")
        accent = RARITY.get(rarity, ui.ON_MUTED)
        owned = bool(item.get("is_unlocked"))
        draw.rounded_rectangle((x, y, x+card_w, y+card_h), radius=18,
                               fill=ui.SURFACE_CARD, outline=accent, width=2)
        art_box = (x+12, y+12, x+188, y+card_h-12)
        if not _paste_art(image, image_resolver(item), art_box):
            draw.rounded_rectangle(art_box, radius=12, fill=ui.SURFACE_SLOT)
            _text(draw, (x+48, y+145), "NO ARTWORK", 13, ui.ON_SUBTLE, True, True)
        text_x = x+208
        name_font = _font(23, True)
        name = _fit_text(draw, item.get("name", "Unknown"), name_font, 320, 42)
        _text(draw, (text_x, y+34), name, 23, ui.ON_SURFACE, True)
        _text(draw, (text_x, y+82),
              f"{str(item.get('game') or 'HSR').upper()}  •  {rarity.upper()}",
              15, accent, True, True)
        section = _fit_text(draw, item.get("section") or item.get("subtitle") or "Collection entry",
                            _font(15), 310, 38)
        _text(draw, (text_x, y+122), section, 15, ui.ON_MUTED)
        status_color = ui.SUCCESS if owned else ui.ON_MUTED
        status = "✓  OWNED" if owned else "◈  NOT DISCOVERED"
        draw.rounded_rectangle((text_x, y+194, x+card_w-16, y+250), radius=10,
                               fill=ui.SURFACE_ELEVATED, outline=status_color, width=2)
        _text(draw, (text_x+14, y+211), status, 16, status_color, True, True)
        _text(draw, (text_x, y+276), f"ENTRY  {page*4+i+1:02d}", 12,
              ui.ON_SUBTLE, True, True)
    _text(draw, (width-190, height-42), f"PAGE  {page+1}/{total_pages}", 14,
          ui.SECONDARY, True, True)
    return image.convert("RGB")

def render_museum_gallery(player, names, page, max_slots, synergy, pool, image_resolver):
    """Two-column exhibition layout with large artwork and display-state chips."""
    width, height = 1200, 1000
    image = _base(width, height, "MULTIVERSE MUSEUM",
                  f"{str(player.get('museum_name') or 'CURATOR').upper()}  /  EXHIBITION",
                  "Curate your discoveries • Your active displays contribute to collection synergy")
    draw = ImageDraw.Draw(image)
    shown = names[page*4:(page+1)*4]
    _metric_strip(draw, [f"MUSEUM  LV.{player.get('museum_lv',1)}",
                         f"ON DISPLAY  {len(player.get('displayed',[]))}/{max_slots}",
                         f"SYNERGY  x{synergy:.2f}", f"PAGE  {page+1}"], width, 150)
    for i in range(4):
        x = 38 + (i % 2)*568
        y = 215 + (i // 2)*372
        name = shown[i] if i < len(shown) else None
        draw.rounded_rectangle((x, y, x+548, y+350), radius=18,
                               fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=2)
        if not name:
            _text(draw, (x+34, y+145), f"EMPTY PEDESTAL  /  {page*4+i+1:02d}",
                  18, ui.ON_SUBTLE, True, True)
            continue
        info = pool.get(name, {})
        rarity = str(info.get("rarity") or "Common")
        accent = RARITY.get(rarity, ui.ON_MUTED)
        _paste_art(image, image_resolver(name, info), (x+12, y+12, x+220, y+338))
        _text(draw, (x+242, y+38), _fit_text(draw, name, _font(25, True), 280, 32),
              25, ui.ON_SURFACE, True)
        _text(draw, (x+242, y+92),
              f"{str(info.get('game') or 'HSR').upper()}  /  {str(info.get('section') or 'ENTRY')[:18]}",
              14, ui.ON_MUTED, True, True)
        draw.rounded_rectangle((x+242, y+132, x+510, y+176), radius=9,
                               fill=ui.SURFACE_ELEVATED, outline=accent, width=2)
        _text(draw, (x+256, y+143), rarity.upper(), 16, accent, True, True)
        active = name in set(player.get("displayed", []))
        state = "●  ON DISPLAY" if active else "○  ARCHIVE"
        _text(draw, (x+242, y+210), state, 16, ui.SUCCESS if active else ui.ON_MUTED, True)
        _text(draw, (x+242, y+278), f"EXHIBIT  {page*4+i+1:02d}", 13,
              ui.ON_SUBTLE, True, True)
    _text(draw, (width-190, height-42), f"PAGE  {page+1}/{max(1,(len(names)+3)//4)}",
          14, ui.SECONDARY, True, True)
    return image.convert("RGB")


def render_team_banner(entries, image_loader):
    """Four equal portrait slots with selected-slot focus and clear equipment info."""
    width, height = 1200, 560
    image = _base(width, height, "ACTIVE TEAM", "YOUR ACTIVE LINEUP",
                  "Select a slot below to equip a character and armament")
    draw = ImageDraw.Draw(image)
    _metric_strip(draw, [f"ACTIVE  {sum(1 for e in entries if not e.get('empty'))}/4",
                         "TEAM MANAGEMENT", "4 CHARACTER SLOTS"], width, 150)
    card_w, gap, top = 270, 14, 212
    for i in range(4):
        x = 38 + i*(card_w+gap)
        entry = entries[i] if i < len(entries) else {"empty": True}
        selected = bool(entry.get("selected"))
        accent = ui.PRIMARY if selected else RARITY.get(str(entry.get("rarity") or "Common"), ui.OUTLINE)
        draw.rounded_rectangle((x, top, x+card_w, top+300), radius=16,
                               fill=ui.SURFACE_CARD, outline=accent, width=3 if selected else 2)
        if entry.get("empty"):
            _text(draw, (x+90, top+92), "+", 64, accent, True)
            _text(draw, (x+68, top+188), f"EMPTY SLOT {i+1}", 14, ui.ON_MUTED, True, True)
            continue
        art = None
        try:
            art = image_loader(entry)
        except Exception:
            art = None
        if art is not None:
            try:
                art = art.convert("RGB")
                thumb = ImageOps.fit(art, (card_w-20, 202), method=Image.Resampling.LANCZOS,
                                     centering=(0.5, 0.14))
                image.paste(thumb, (x+10, top+10))
            except Exception:
                pass
            finally:
                try: art.close()
                except Exception: pass
        else:
            path = entry.get("image_path")
            _paste_art(image, path, (x+10, top+10, x+card_w-10, top+212))
        _text(draw, (x+14, top+224), _fit_text(draw, entry.get("name",""), _font(17,True), card_w-28, 28),
              17, ui.ON_SURFACE, True)
        _text(draw, (x+14, top+251), f"{str(entry.get('game') or 'HSR').upper()}  •  {str(entry.get('rarity') or 'Common').upper()}",
              12, accent, True, True)
        arm = str(entry.get("armament") or "NO ARMAMENT")
        _text(draw, (x+14, top+274), _fit_text(draw, arm, _font(12,True), card_w-28, 32),
              12, ui.ON_MUTED, True)
    return image.convert("RGB")


def render_profile_dashboard(player, display_name, avatar_bytes, pool, total, achievement_total,
                             shard_key, find_image):
    """Hybrid profile: centered identity, side stats, progress and active team."""
    width, height = 1200, 1040
    image = _base(width, height, "CURATOR PROFILE", f"{display_name}  /  PROFILE",
                  "Identity • resources • progression • active team")
    draw = ImageDraw.Draw(image)
    stones = player.get("stones") or {}
    shards = int(player.get(shard_key, player.get("astral_shards", player.get("shards", 0))) or 0)
    restored = len(player.get("completed", []) or [])
    rate = restored / max(1, total)
    streak = max(int(player.get("streak",0) or 0), int(player.get("daily_streak",0) or 0))
    _metric_strip(draw, [f"COINS  {int(player.get('coins',0)):,}",
                         f"SHARDS  {shards:,}", f"RESTORED  {restored}/{total}",
                         f"STREAK  {streak} DAYS"], width, 150)
    # Side stat panels frame a central avatar and identity.
    for box in ((38, 218, 350, 622), (850, 218, 1162, 622)):
        draw.rounded_rectangle(box, radius=18, fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=2)
    _text(draw, (62, 242), "RESOURCES", 20, ui.PRIMARY, True)
    _text(draw, (874, 242), "PROGRESSION", 20, ui.PRIMARY, True)
    left = [("ROUGH GEODES", stones.get("rough",0)), ("ASTRAL GEODES", stones.get("astral",0)),
            ("PRIMORDIAL CORES", stones.get("primordial",0))]
    right = [("COLLECTION", f"{rate*100:.1f}%"), ("ACHIEVEMENTS", f"{len(player.get('achievements',[]) or [])}/{achievement_total}"),
             ("MUSEUM", f"LEVEL {int(player.get('museum_lv',1) or 1)}"),
             ("EXCAVATION", f"LEVEL {int(player.get('dig_lv',1) or 1)}")]
    y=292
    for label,value in left:
        _text(draw,(62,y),label,13,ui.ON_MUTED,True,True)
        _text(draw,(62,y+23),f"{int(value or 0):,}",24,ui.ON_SURFACE,True)
        y+=92
    y=292
    for label,value in right:
        _text(draw,(874,y),label,13,ui.ON_MUTED,True,True)
        _text(draw,(874,y+23),value,23,ui.ON_SURFACE,True)
        y+=76
    avatar_size=210
    ax=(width-avatar_size)//2
    draw.ellipse((ax-7,245,ax+avatar_size+7,245+avatar_size+14),
                 fill=ui.SURFACE_ELEVATED, outline=ui.PRIMARY, width=5)
    if avatar_bytes:
        try:
            with Image.open(io.BytesIO(avatar_bytes)) as src:
                avatar=ImageOps.fit(src.convert("RGB"),(avatar_size,avatar_size),
                                    method=Image.Resampling.LANCZOS)
            mask=Image.new("L",(avatar_size,avatar_size),0)
            ImageDraw.Draw(mask).ellipse((0,0,avatar_size-1,avatar_size-1),fill=255)
            image.paste(avatar,(ax,252),mask)
        except Exception:
            pass
    equipped=str(player.get("equipped_title") or "Unassigned")
    name_font=_font(30,True)
    _text(draw,(width//2-draw.textlength(str(display_name)[:22],font=name_font)//2,475),
          str(display_name)[:22],30,ui.ON_SURFACE,True)
    title_font=_font(15,True,True)
    title=f"✦  {equipped.upper()[:26]}  ✦"
    _text(draw,(width//2-draw.textlength(title,font=title_font)//2,520),title,15,ui.SECONDARY,True,True)
    # Progress bar is deliberately prominent and legible.
    draw.rounded_rectangle((390,566,810,604),radius=12,fill=ui.SURFACE_SLOT,outline=ui.OUTLINE,width=1)
    fill_w=int(416*min(1.0,max(0.0,rate)))
    if fill_w:
        draw.rounded_rectangle((392,568,392+fill_w,602),radius=10,fill=ui.PRIMARY)
    _text(draw,(430,575),f"COLLECTION COMPLETION  {rate*100:.1f}%",14,ui.ON_SURFACE,True,True)
    _text(draw,(48,660),"ACTIVE TEAM LINEUP",20,ui.SECONDARY,True,True)
    team=[str(x) for x in (player.get("team") or []) if isinstance(x,str) and x][:4]
    card_w,gap,top=270,14,704
    for i in range(4):
        x=38+i*(card_w+gap)
        draw.rounded_rectangle((x,top,x+card_w,top+270),radius=16,
                               fill=ui.SURFACE_CARD,outline=ui.OUTLINE,width=2)
        if i>=len(team):
            _text(draw,(x+82,top+100),"+",58,ui.ON_SUBTLE,True)
            _text(draw,(x+64,top+190),f"EMPTY SLOT {i+1}",13,ui.ON_MUTED,True,True)
            continue
        name=team[i]
        info=pool.get(name,{})
        path=info.get("local_image") or find_image(name,info)
        if not _paste_art(image,path,(x+10,top+10,x+card_w-10,top+190)):
            _text(draw,(x+88,top+82),"NO ART",14,ui.ON_SUBTLE,True,True)
        _text(draw,(x+14,top+204),_fit_text(draw,name,_font(16,True),card_w-28,28),
              16,ui.ON_SURFACE,True)
        _text(draw,(x+14,top+235),str(info.get("game") or "MULTIVERSE").upper(),
              12,ui.ON_MUTED,True,True)
    _text(draw,(48,1000),"ASTRIX  •  MULTIVERSE ARCHIVE",12,ui.ON_SUBTLE,True,True)
    return image.convert("RGB")


def to_png_bytes(image):
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
