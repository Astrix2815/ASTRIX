"""Native Discord renderers for the ASTRIX Stitch Hybrid UI.

The Stitch HTML pages are design specifications, not runtime Discord pages.
These renderers translate their layout language into Pillow artwork that is
attached to Discord embeds; native Discord controls remain interactive.

Banner layout (shared by every page): a centered title strip, a row of badge
chips under it, then thin framed panels with corner accents and diamond section
markers. Text never goes below ``MIN_TEXT_PX`` and every string is fitted to its
box (wrapped or ellipsized) so nothing crosses a panel border.
"""
from __future__ import annotations

import io
import os
import unicodedata
from functools import lru_cache
from PIL import Image, ImageDraw, ImageOps, ImageFont
from museum import stitch_ui as ui
from museum.ui_assets import load_font
from contextvars import ContextVar
from functools import wraps
from museum.i18n import normalize_language, ui_text, translate_catalog_description
from museum.build_i18n import build_text, build_catalog_text

_BANNER_LOCALE = ContextVar("astrix_banner_locale", default="en")
def _banner_text(value):
    # Normalize styled Discord usernames, then apply the same per-player
    # localization catalog used by embeds and Discord components.
    normalized = unicodedata.normalize("NFKC", build_text(_BANNER_LOCALE.get(), str(value)))
    return ui_text(_BANNER_LOCALE.get(), normalized)


def _catalog_banner_text(value):
    """Translate exact offline catalog prose, then apply fixed UI localization."""
    locale = _BANNER_LOCALE.get()
    source = str(value or "")
    translated = translate_catalog_description(locale, source)
    return build_catalog_text(locale, translated or source)
def _localized_banner(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        locale = kwargs.pop("_locale", None)
        if locale is None:
            for arg in args:
                if isinstance(arg, dict) and arg.get("language"):
                    locale = arg.get("language")
                    break
        token = _BANNER_LOCALE.set(normalize_language(locale))
        try:
            return fn(*args, **kwargs)
        finally:
            _BANNER_LOCALE.reset(token)
    return wrapped

RARITY = {
    "Mythic": ui.MYTHIC, "Legendary": ui.LEGENDARY, "Epic": ui.EPIC,
    "Rare": ui.RARE, "Uncommon": ui.SUCCESS, "Common": ui.ON_MUTED,
}

MIN_TEXT_PX = 13   # smallest text on a 1200 px banner (Discord shows ~400-550 px wide)
NAME_TEXT_PX = 16  # smallest size for character / player names
CONTENT_TOP = 172  # first y below the shared header (title strip + chip row)

# Tests set this to a list to record every drawn string: (bbox, size, text).
_TEXT_LOG: list | None = None


def _font(size: int, bold: bool = False, mono: bool = False):
    return load_font(size, bold, mono)


def _font_for_text(value, size: int, bold: bool = False, mono: bool = False):
    """Choose a glyph-complete font for CJK and other non-Latin display names."""
    value = str(value or "")
    if any(ord(char) > 127 for char in value):
        return _display_font(value, size, bold)
    return _font(size, bold, mono)


def _text(draw, xy, value, size=18, color=None, bold=False, mono=False):
    value = _banner_text(value)
    font = _font_for_text(value, size, bold, mono)
    draw.text(xy, value, font=font, fill=color or ui.ON_SURFACE)
    if _TEXT_LOG is not None and str(value):
        _TEXT_LOG.append((draw.textbbox(xy, str(value), font=font), size, str(value)))


def _text_center(draw, cx, y, value, size, color=None, bold=False, mono=False):
    value = _banner_text(value)
    font = _font_for_text(value, size, bold, mono)
    _text(draw, (int(cx - draw.textlength(str(value), font=font) / 2), y),
          value, size, color, bold, mono)


def _display_font(value, size: int, bold: bool = False):
    """Use the shared script-aware Noto Sans font selector."""
    from museum.ui_assets import font_for_text
    return font_for_text(value, size, bold, False)


def _text_center_font(draw, cx, y, value, font, color=None):
    shown = _banner_text(value)
    shown = _fit_text(draw, shown, font, 1040, 200)
    if any(ord(char) > 127 for char in shown):
        font = _display_font(shown, getattr(font, "size", NAME_TEXT_PX), True)
    x = int(cx - draw.textlength(shown, font=font) / 2)
    draw.text((x, y), shown, font=font, fill=color or ui.ON_SURFACE)
    if _TEXT_LOG is not None and shown:
        _TEXT_LOG.append((draw.textbbox((x, y), shown, font=font),
                          getattr(font, "size", NAME_TEXT_PX), shown))


def _text_right(draw, right, y, value, size, color=None, bold=False, mono=False):
    value = _banner_text(value)
    font = _font_for_text(value, size, bold, mono)
    _text(draw, (int(right - draw.textlength(str(value), font=font)), y),
          value, size, color, bold, mono)


def _fit_text(draw, value, font, max_width: int, max_chars: int = 40) -> str:
    raw = " ".join(_banner_text(value).split())
    if any(ord(char) > 127 for char in raw):
        font = _display_font(raw, getattr(font, "size", NAME_TEXT_PX),
                             "Bold" in str(getattr(font, "getname", lambda: ("", ""))()[1]))
    value = raw
    if len(raw) > max_chars:
        # Mark the cut so a long name never ends mid-word without an ellipsis.
        value = raw[:max(1, max_chars - 1)].rstrip() + "…"
    while value and draw.textlength(value, font=font) > max_width:
        value = value[:-2].rstrip() + "…"
    return value


def _fit_size(draw, value, max_width: int, size: int, min_size: int = MIN_TEXT_PX,
              bold: bool = False, mono: bool = False) -> tuple[str, int]:
    """Shrink a value (e.g. a 9-digit number) before ellipsizing it."""
    value = str(value)
    while size > min_size and draw.textlength(value, font=_font(size, bold, mono)) > max_width:
        size -= 1
    return _fit_text(draw, value, _font(size, bold, mono), max_width, 200), size


def _wrap(draw, value, font, max_width: int, max_lines: int) -> list[str]:
    """Word-wrap with a glyph-complete font; the last line gets an ellipsis if cut."""
    raw = _banner_text(value)
    if any(ord(char) > 127 for char in raw):
        try:
            font_name = font.getname()[1]
        except Exception:
            font_name = ""
        font = _display_font(raw, getattr(font, "size", NAME_TEXT_PX), "Bold" in font_name)
    words = " ".join(raw.split()).split(" ")
    lines: list[str] = []
    line = ""
    truncated = False
    for idx, word in enumerate(words):
        if not word:
            continue
        candidate = f"{line} {word}".strip()
        if draw.textlength(candidate, font=font) <= max_width:
            line = candidate
            continue
        if line:
            lines.append(line)
            line = ""
        if len(lines) >= max_lines:
            truncated = True
            break
        if draw.textlength(word, font=font) <= max_width:
            line = word
            continue
        # Long unbroken tokens (ciphertext, hashes, generated identifiers)
        # must wrap by glyph, not be shortened with an ellipsis.
        chunk = ""
        for char in word:
            candidate_chunk = chunk + char
            if draw.textlength(candidate_chunk, font=font) <= max_width:
                chunk = candidate_chunk
            else:
                if chunk:
                    lines.append(chunk)
                if len(lines) >= max_lines:
                    truncated = True
                    chunk = ""
                    break
                chunk = char
        line = chunk
        if truncated:
            break
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines, truncated = lines[:max_lines], True
    if truncated and lines:
        last = lines[-1]
        while last and draw.textlength(last + "…", font=font) > max_width:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return lines


def _draw_lines(draw, x, y, lines, size, color, bold=False, mono=False, leading=None):
    step = leading or int(size * 1.3)
    for i, line in enumerate(lines):
        _text(draw, (x, y + i * step), line, size, color, bold, mono)
    return y + len(lines) * step


# --- Shared header: title strip + badge chips ---------------------------------

def _chip_row(draw, chips, width: int, y: int, size: int = 14, height: int = 30,
              margin: int = 48, gap: int = 10):
    """Centered row of badge chips. ``chips`` items are text or (text, color)."""
    chips = [(c, ui.PRIMARY) if isinstance(c, str) else (str(c[0]), c[1]) for c in chips if c]
    if not chips:
        return
    avail = width - margin * 2 - gap * (len(chips) - 1)

    def widths(sz):
        f = _font(sz, True, True)
        return [int(draw.textlength(t, font=f)) + 40 for t, _ in chips]

    while size > MIN_TEXT_PX and sum(widths(size)) > avail:
        size -= 1
    ws = widths(size)
    if sum(ws) > avail:  # still too wide: share the space evenly, ellipsize long chips
        each = avail // len(chips)
        ws = [min(w, each) for w in ws]
    x = (width - sum(ws) - gap * (len(ws) - 1)) // 2
    font = _font(size, True, True)
    for (label, color), w in zip(chips, ws):
        draw.rounded_rectangle((x, y, x + w, y + height), radius=height // 2,
                               fill=ui.SURFACE_CARD, outline=(*color, 170), width=1)
        ui.diamond(draw, (x + 16, y + height // 2), 4, fill=color)
        shown = _fit_text(draw, label, font, w - 34, 200)
        _text(draw, (x + 26, y + (height - size) // 2 - 2), shown, size, ui.ON_SURFACE, True, True)
        x += w + gap


def _title_strip(draw, width: int, y: int, title: str, size: int = 34,
                 max_width: int | None = None):
    """Centered title with gold rules and diamonds on each side."""
    title = _banner_text(title)
    available = max_width or width - (64 if width <= 600 else 300)
    chosen_size = size
    font = _display_font(title, chosen_size, True)
    while chosen_size > 17 and draw.textlength(title, font=font) > available:
        chosen_size -= 1
        font = _display_font(title, chosen_size, True)
    shown = title
    if draw.textlength(shown, font=font) > available:
        # Very long headings use complete centered rows rather than an ellipsis.
        words = title.split()
        rows, row = [], ""
        for word in words:
            candidate = f"{row} {word}".strip()
            if row and draw.textlength(candidate, font=font) > available:
                rows.append(row)
                row = word
            else:
                row = candidate
        if row:
            rows.append(row)
        if len(rows) > 2:
            while chosen_size > 13 and len(rows) > 2:
                chosen_size -= 1
                font = _display_font(title, chosen_size, True)
                rows, row = [], ""
                for word in words:
                    candidate = f"{row} {word}".strip()
                    if row and draw.textlength(candidate, font=font) > available:
                        rows.append(row)
                        row = word
                    else:
                        row = candidate
                if row:
                    rows.append(row)
        shown = rows
    tw = draw.textlength(shown, font=font) if isinstance(shown, str) else 0
    left, right = int((width - tw) / 2), int((width + tw) / 2)
    mid = y + chosen_size // 2 + 4
    if left - 70 > 60:
        draw.line((60, mid, left - 26, mid), fill=(*ui.PRIMARY, 140), width=1)
        draw.line((right + 26, mid, width - 60, mid), fill=(*ui.PRIMARY, 140), width=1)
        ui.diamond(draw, (left - 18, mid), 5, fill=ui.PRIMARY)
        ui.diamond(draw, (right + 18, mid), 5, fill=ui.PRIMARY)
    if isinstance(shown, list):
        for index, row in enumerate(shown):
            row_width = draw.textlength(row, font=font)
            row_x = int((width - row_width) / 2)
            row_y = y + index * (chosen_size + 2)
            draw.text((row_x, row_y), row, font=font, fill=ui.ON_SURFACE)
            if _TEXT_LOG is not None and row:
                _TEXT_LOG.append((draw.textbbox((row_x, row_y), row, font=font), chosen_size, row))
    else:
        shown = _banner_text(shown)
        left = int((width - draw.textlength(shown, font=font)) / 2)
        draw.text((left, y), shown, font=font, fill=ui.ON_SURFACE)
        if _TEXT_LOG is not None and shown:
            _TEXT_LOG.append((draw.textbbox((left, y), shown, font=font), chosen_size, shown))


def _base(width: int, height: int, eyebrow: str, title: str, subtitle: str,
          title_max_width: int | None = None, chips=None, phone_mode: bool = False):
    eyebrow, title, subtitle = map(_banner_text, (eyebrow, title, subtitle))
    chips = [(_banner_text(label), color) for label, color in (chips or [])]
    image = Image.new("RGBA", (width, height), (*ui.SURFACE, 255))
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rounded_rectangle((18, 18, width-18, height-18), radius=24,
                           fill=ui.SURFACE, outline=ui.OUTLINE, width=2)
    for x in range(30, width-24, 24):
        for y in range(30, height-24, 24):
            draw.point((x, y), fill=(*ui.SECONDARY, 60))
    ui.gradient_bar(draw, width, 20, (ui.SECONDARY, ui.PRIMARY, ui.SECONDARY),
                    height=5, inset=24)
    eyebrow_size = 19 if phone_mode else 14
    title_size = 43 if phone_mode else 34
    subtitle_size = 22 if phone_mode else 15
    _text_center(draw, width // 2, 34, f"ASTRIX  ·  {eyebrow.upper()}",
                 eyebrow_size, ui.SECONDARY, True, True)
    _title_strip(draw, width, 54, title, title_size, title_max_width)
    # Keep localized subtitles intact: CJK and Vietnamese copy can be wider
    # than the English source, so shrink the font before considering truncation.
    sub_font = _display_font(subtitle, subtitle_size)
    while subtitle_size > MIN_TEXT_PX and draw.textlength(subtitle, font=sub_font) > width - 160:
        subtitle_size -= 1
        sub_font = _display_font(subtitle, subtitle_size)
    _text_center_font(draw, width // 2, 108, subtitle, sub_font, ui.ON_MUTED)
    if chips:
        # Keep enlarged Phone Mode chips above CONTENT_TOP (172).
        # The old 140px + 40px row overlapped the first panel by 8px.
        _chip_row(draw, chips, width, 136 if phone_mode else 128,
                  size=18 if phone_mode else 14,
                  height=34 if phone_mode else 30)
    return image


def _metric_strip(draw, metrics, width: int, y: int = 154):
    """Kept for callers outside this module; renders metrics as a chip row."""
    _chip_row(draw, [str(x) for x in metrics[:4]], width, y)


def _section_title(draw, x, y, label, color=ui.PRIMARY, size=15):
    ui.diamond(draw, (x + 6, y + size // 2 + 2), 5, fill=color)
    _text(draw, (x + 20, y), str(label).upper(), size, color, True, True)


def _panel(draw, box, title=None, accent=ui.PRIMARY, fill=ui.SURFACE_LOW):
    ui.corner_frame(draw, box, accent=accent, fill=fill)
    if title:
        _section_title(draw, box[0] + 16, box[1] + 14, title, accent)


def _stat_row(draw, x, y, w, kind, label, value, color, size=19, height=46, divider=True):
    """Icon + label on the left, value right-aligned; value shrinks before it is cut."""
    ui.icon(draw, kind, (x + 13, y + height // 2), 9, color)
    label_font = _font(MIN_TEXT_PX, True, True)
    label_w = int(draw.textlength(str(label).upper(), font=label_font)) + 2
    label_w = min(label_w, int(w * 0.55))
    _text(draw, (x + 32, y + (height - MIN_TEXT_PX) // 2 - 2),
          _fit_text(draw, str(label).upper(), label_font, label_w, 60),
          MIN_TEXT_PX, ui.ON_MUTED, True, True)
    shown, sz = _fit_size(draw, value, w - label_w - 48, size, MIN_TEXT_PX, True)
    _text_right(draw, x + w, y + (height - sz) // 2 - 3, shown, sz, color, True)
    if divider:
        draw.line((x, y + height, x + w, y + height), fill=ui.OUTLINE_SUBTLE, width=1)


def _placeholder(draw, box, label, accent=ui.OUTLINE):
    draw.rounded_rectangle(box, radius=8, fill=ui.SURFACE_SLOT, outline=accent, width=1)
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    ui.diamond(draw, (cx, cy - 16), 7, fill=None, outline=ui.ON_SUBTLE)
    _text_center(draw, cx, cy, label, MIN_TEXT_PX, ui.ON_SUBTLE, True, True)


def _fragment_pips(draw, x, y, count, total=3, color=ui.SECONDARY):
    try:
        count = int(count)
    except (TypeError, ValueError):
        count = 0
    try:
        total = max(1, min(10, int(total)))
    except (TypeError, ValueError):
        total = 3
    step = 12 if total > 5 else 18
    radius = 5 if total > 5 else 7
    for k in range(total):
        cx = x + radius + k * step
        if k < count:
            ui.diamond(draw, (cx, y + 8), radius, fill=color)
        else:
            ui.diamond(draw, (cx, y + 8), radius, fill=None, outline=ui.ON_SUBTLE)
    return x + total * step + 6


# --- Artwork -------------------------------------------------------------------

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




_ARCADE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ARCADE_ART = {
    "memory": {
        "pc": "assets/ui/arcade/paradox_observatory.png",
        "phone": "assets/ui/arcade/paradox_observatory.png",
        "brief_pc": "assets/ui/arcade/paradox_observatory.png",
        "brief_phone": "assets/ui/arcade/paradox_observatory.png",
    },
    "expedition": {
        "pc": "assets/ui/arcade/geode_fracture.png",
        "phone": "assets/ui/arcade/geode_fracture.png",
        "active_pc": "assets/ui/arcade/geode_fracture.png",
        "active_phone": "assets/ui/arcade/geode_fracture.png",
        "failure": "assets/ui/arcade/geode_fracture.png",
    },
    "cipher": {
        "pc": "assets/ui/arcade/cipher_workbench.png",
        "phone": "assets/ui/arcade/cipher_workbench.png",
    },
    "raid": {
        "pc": "assets/ui/arcade/astral_raid.png",
        "phone": "assets/ui/arcade/astral_raid.png",
        "active_pc": "assets/ui/arcade/astral_raid.png",
        "active_phone": "assets/ui/arcade/astral_raid.png",
        "phase": "assets/ui/arcade/astral_raid.png",
    },
}


def _arcade_art_path(game_key: str, phone_mode: bool = False, state: str = "") -> str | None:
    """Resolve Stitch artwork from the checked-in arcade design bundle."""
    record = _ARCADE_ART.get(str(game_key or "").lower(), {})
    suffix = "phone" if phone_mode else "pc"
    key = state if state else suffix
    if state == "brief":
        key = "brief_phone" if phone_mode else "brief_pc"
    elif state == "active":
        key = "active_phone" if phone_mode else "active_pc"
    relative = record.get(key) or record.get(suffix)
    if not relative:
        return None

    roots = []
    for start in (__file__, os.getcwd()):
        current = os.path.abspath(start)
        if os.path.isfile(current):
            current = os.path.dirname(current)
        for _ in range(8):
            if current not in roots:
                roots.append(current)
            if os.path.isdir(os.path.join(current, "ASTRIX_STITCH_UI", "arcade")):
                candidate = os.path.join(current, relative)
                if os.path.isfile(candidate):
                    return candidate
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
    for root in (_ARCADE_ROOT, os.getcwd()):
        candidate = os.path.join(root, relative)
        if os.path.isfile(candidate):
            return candidate
    return None


@lru_cache(maxsize=64)
def _cached_arcade_art(path: str, width: int, height: int, mtime_ns: int):
    """Decode and crop Stitch artwork once per path/slot/version."""
    try:
        with Image.open(path) as source:
            return ImageOps.fit(source.convert("RGBA"), (width, height),
                                method=Image.Resampling.LANCZOS,
                                centering=(0.5, 0.5)).copy()
    except Exception:
        return None


def _paste_arcade_art(canvas, path: str | None, box, *, alpha: int = 255, radius: int = 12) -> bool:
    """Cover a Stitch artwork slot without stretching; crop only its outer edges."""
    if not path or not os.path.isfile(path):
        return False
    x0, y0, x1, y1 = map(int, box)
    if x1 <= x0 or y1 <= y0:
        return False
    try:
        stat = os.stat(path)
        art = _cached_arcade_art(path, x1 - x0, y1 - y0, stat.st_mtime_ns).copy()
        if alpha < 255:
            art.putalpha(art.getchannel("A").point(lambda value: value * alpha // 255))
        mask = Image.new("L", art.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, art.width - 1, art.height - 1),
                                                radius=radius, fill=255)
        art.putalpha(mask)
        canvas.alpha_composite(art, (x0, y0))
        ImageDraw.Draw(canvas).rounded_rectangle((x0, y0, x1, y1),
                                                   radius=radius, outline=(*ui.OUTLINE, 230), width=2)
        return True
    except Exception:
        return False


def _paste_catalog_art(canvas, item, path, box):
    """Zoom category artwork to fill its card; preserve character portraits unchanged."""
    record = item or {}
    section = str(record.get("section") or "").strip().casefold()
    is_astrix_curio = str(record.get("id") or "").upper().startswith("CUR-")
    if not is_astrix_curio and section not in {
        "curios", "curio", "relics", "relic", "geodes", "geode",
        "the starbound atlas", "chronicles beyond time", "relics of the abyss",
        "echoes of eternity", "genesis remnants", "heirlooms of the firmament",
    }:
        return _paste_art(canvas, path, box)
    if not path or not os.path.isfile(str(path)):
        return False
    x0, y0, x1, y1 = box
    try:
        # Reuse the same bounded, mtime-aware preview cache as character
        # artwork. Curio/Geode assets are frequently rendered on several pages;
        # reopening their large source files on every render wastes CPU and RAM.
        stat = os.stat(path)
        fitted = _cached_art_fit(
            str(path), x1 - x0, y1 - y0, stat.st_mtime_ns
        )
        if fitted is None:
            return False
        px = x0 + ((x1 - x0) - fitted.width) // 2
        py = y0 + ((y1 - y0) - fitted.height) // 2
        canvas.alpha_composite(
            Image.new("RGBA", (x1 - x0, y1 - y0), (*ui.SURFACE_SLOT, 255)),
            (x0, y0),
        )
        canvas.alpha_composite(fitted, (px, py))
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


def _paste_loaded_art(canvas, loader, entry, fallback_path, box, bottom_align=False):
    """Use an image loader (may return None), then a local path; never raises."""
    art = None
    if callable(loader):
        try:
            art = loader(entry)
        except Exception:
            art = None
    if art is not None:
        try:
            return _paste_full_art(canvas, art, box, bottom_align=bottom_align)
        finally:
            try:
                art.close()
            except Exception:
                pass
    if fallback_path and os.path.isfile(str(fallback_path)):
        try:
            with Image.open(fallback_path) as src:
                return _paste_full_art(canvas, src, box, bottom_align=bottom_align)
        except Exception:
            return False
    return False


def _contain_rgba(source, size):
    """Resize artwork inside a fixed box without cropping its transparent edges."""
    source = source.convert("RGBA")
    source.thumbnail(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    x = (size[0] - source.width) // 2
    y = (size[1] - source.height) // 2
    canvas.alpha_composite(source, (x, y))
    return canvas


def _circle_avatar(image, draw, avatar_bytes, center, radius, fallback="ASTRIX",
                   frame_bytes=None, badge_bytes=None):
    """Render a circular avatar with cosmetics constrained to its own profile slot.

    Frame artwork is contained rather than cropped, preserving transparent corners
    and decorative details. The frame is deliberately kept inside a small safe
    margin so it cannot collide with the name, title, or neighbouring panels on
    either the desktop or phone dashboard.
    """
    cx, cy = center
    box = (cx - radius, cy - radius, cx + radius, cy + radius)
    ui.glow_ring(image, center, radius)
    draw.ellipse(box, fill=ui.SURFACE_SLOT)
    if avatar_bytes:
        try:
            with Image.open(io.BytesIO(avatar_bytes)) as src:
                art = ImageOps.fit(src.convert("RGB"), (radius * 2, radius * 2),
                                   method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
            mask = Image.new("L", art.size, 0)
            ImageDraw.Draw(mask).ellipse((0, 0, art.width - 1, art.height - 1), fill=255)
            image.paste(art, (box[0], box[1]), mask)
        except Exception:
            _text_center(draw, cx, cy - 12, fallback, 22, ui.ON_MUTED, True, True)
    else:
        _text_center(draw, cx, cy - 12, fallback, 22, ui.ON_MUTED, True, True)

    if frame_bytes:
        try:
            # The cosmetic is a display frame around the avatar, not a small
            # sticker hugging its edge. Give it most of the available identity
            # column while keeping a safe margin on both desktop and phone.
            # Radius-based scaling also adapts the compact sidebar avatar.
            frame_extent = max(2, int(radius * 2.90))
            with Image.open(io.BytesIO(frame_bytes)) as src:
                has_transparency = (
                    src.mode in ("RGBA", "LA") or "transparency" in src.info
                )
                frame = _contain_rgba(src, (frame_extent, frame_extent))
            if has_transparency and frame.getchannel("A").getextrema()[0] < 255:
                image.alpha_composite(
                    frame, (cx - frame_extent // 2, cy - frame_extent // 2)
                )
            else:
                # Opaque artwork is treated as a frame style, not a square
                # image layer that would cover the user's avatar.
                draw.ellipse(
                    (box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6),
                    outline=ui.PRIMARY, width=max(4, int(radius * 0.07)),
                )
        except Exception:
            # Keep a clean, bounded fallback instead of rendering a broken image.
            draw.ellipse((box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3),
                         outline=ui.PRIMARY, width=max(3, int(radius * 0.045)))

    if badge_bytes:
        try:
            # Badge stays inside the avatar silhouette; the old 0.62r badge
            # extended beyond the slot and could collide with adjacent content.
            badge_size = max(28, int(radius * 0.40))
            with Image.open(io.BytesIO(badge_bytes)) as src:
                badge = _contain_rgba(src, (badge_size, badge_size))
            bx = cx + int(radius * 0.43) - badge_size // 2
            by = cy + int(radius * 0.43) - badge_size // 2
            shadow = Image.new("RGBA", (badge_size + 8, badge_size + 8), (0, 0, 0, 0))
            sd = ImageDraw.Draw(shadow)
            sd.ellipse((0, 0, badge_size + 7, badge_size + 7),
                       fill=ui.SURFACE_CARD, outline=ui.PRIMARY,
                       width=max(2, int(radius * 0.025)))
            image.alpha_composite(shadow, (bx - 4, by - 4))
            image.alpha_composite(badge, (bx, by))
        except Exception:
            pass


# --- Index ---------------------------------------------------------------------

@_localized_banner
def render_index_grid(items, title, metrics, page, total_pages, image_resolver, phone_mode=False):
    """Render eight archive entries in the original wide 1200x770 Index banner."""
    width, height = 1200, 820 if phone_mode else 770
    metrics = [str(m) for m in (metrics or [])]
    discovered = metrics[0].split("  ", 1)[-1] if metrics else str(len(items or []))
    chips = [(f"TAB  {str(title).upper()}", ui.PRIMARY),
             (f"DISCOVERED  {discovered}", ui.SUCCESS)]
    chips += [(m, ui.SECONDARY) for m in metrics[2:4]]
    chips.append((f"PAGE  {page+1}/{max(1,total_pages)}", ui.SECONDARY))
    image = _base(width, height, "ARCHIVE INDEX", "MULTIVERSE CATALOG",
                  ("Two enlarged entries • artwork beside readable details • select an entry below" if phone_mode else "Eight archive entries • artwork beside concise details • select an entry below"),
                  chips=chips, phone_mode=phone_mode)
    draw = ImageDraw.Draw(image, "RGBA")

    if phone_mode:
        # Phone uses two full-width stacked cards. A two-column grid shrank
        # artwork and copy too far to remain readable on narrow Discord clients.
        image = _base(width, height, "ARCHIVE INDEX", "MULTIVERSE CATALOG",
                      "Two entries • artwork beside readable details • select an entry below",
                      chips=chips, phone_mode=True)
        draw = ImageDraw.Draw(image, "RGBA")
        left, card_w, card_h, gap_y = 38, 1124, 268, 12
        top, art_w = CONTENT_TOP + 2, 238
        for i in range(2):
            x, y = left, top + i * (card_h + gap_y)
            item = (items or [])[i] if i < len(items or []) else None
            if not item:
                continue
            rarity = str(item.get("rarity") or "Common")
            accent = RARITY.get(rarity, ui.ON_MUTED)
            ui.corner_frame(draw, (x, y, x + card_w, y + card_h),
                            accent=accent, corner=14)
            art_box = (x + 10, y + 10, x + art_w, y + card_h - 10)
            if not _paste_catalog_art(image, item, image_resolver(item), art_box):
                _placeholder(draw, art_box, "NO ART", (*accent, 110))
            tx, tw = x + art_w + 24, card_w - art_w - 48
            _text(draw, (tx, y + 14), f"#{page * 2 + i + 1:03d}",
                  17, ui.ON_SUBTLE, True, True)
            _text(draw, (tx + 88, y + 14), rarity.upper(),
                  18, accent, True, True)
            name_y = _draw_lines(
                draw, tx, y + 44,
                _wrap(draw, item.get("name", "Unknown"), _font(27, True), tw, 2),
                27, ui.ON_SURFACE, True, leading=32,
            )
            game = str(item.get("game") or "HSR").upper()
            section = str(item.get("section") or item.get("subtitle") or "ARCHIVE")
            meta_y = _draw_lines(
                draw, tx, name_y + 4,
                _wrap(draw, f"{game} • {section}", _font(17, True, True), tw, 2),
                17, ui.SECONDARY, True, True, leading=21,
            )
            draw.line((tx, meta_y + 8, x + card_w - 16, meta_y + 8),
                      fill=ui.OUTLINE_SUBTLE, width=1)
            description = str(
                item.get("description") or item.get("lore")
                or item.get("short_description") or item.get("subtitle")
                or "No short description available."
            ).strip()
            description = translate_catalog_description(_BANNER_LOCALE.get(), description)
            _draw_lines(
                draw, tx, meta_y + 18,
                _wrap(draw, description, _font(18), tw, 3),
                18, ui.ON_MUTED, leading=23,
            )
    else:
        # Desktop keeps the original 4-column × 2-row archive grid.
        left, gap_x, card_w, card_h = 38, 14, 270, 260
        top, gap_y = CONTENT_TOP + 2, 12
        art_w = 88
        for i in range(8):
            col, row = i % 4, i // 4
            x = left + col * (card_w + gap_x)
            y = top + row * (card_h + gap_y)
            item = (items or [])[i] if i < len(items or []) else None
            if not item:
                continue
            rarity = str(item.get("rarity") or "Common")
            accent = RARITY.get(rarity, ui.ON_MUTED)
            ui.corner_frame(draw, (x, y, x+card_w, y+card_h), accent=accent, corner=10)

            art_box = (x+7, y+7, x+7+art_w, y+card_h-7)
            if not _paste_catalog_art(image, item, image_resolver(item), art_box):
                _placeholder(draw, art_box, "NO ART", (*accent, 110))

            tx, tw = x+art_w+16, card_w-art_w-30
            _text(draw, (tx, y+10), f"#{page*8+i+1:03d}", MIN_TEXT_PX, ui.ON_SUBTLE, True, True)
            _text(draw, (tx, y+30), rarity.upper(), MIN_TEXT_PX, accent, True, True)

            name = str(item.get("name") or "Unknown")
            name_lines = _wrap(draw, name, _font(16, True), tw, 2)
            name_y = _draw_lines(draw, tx, y+51, name_lines, 16, ui.ON_SURFACE, True, leading=19)

            game = str(item.get("game") or "HSR").upper()
            section = str(item.get("section") or item.get("subtitle") or "ARCHIVE")
            meta_y = name_y + 3
            meta_lines = _wrap(draw, f"{game} • {section}", _font(13, True, True), tw, 2)
            meta_y = _draw_lines(draw, tx, meta_y, meta_lines, 13, ui.SECONDARY, True, True, leading=16)

            divider_y = min(y+card_h-91, meta_y+6)
            draw.line((tx, divider_y, x+card_w-10, divider_y),
                      fill=ui.OUTLINE_SUBTLE, width=1)
            description = str(
                item.get("description") or item.get("lore") or
                item.get("short_description") or item.get("subtitle") or
                "No short description available."
            ).strip()
            description = translate_catalog_description(_BANNER_LOCALE.get(), description)
            desc_top = divider_y + 8
            desc_bottom = y + card_h - 9
            max_lines = max(2, (desc_bottom - desc_top) // 16)
            desc_lines = _wrap(draw, description, _font(13), tw, max_lines)
            _draw_lines(draw, tx, desc_top, desc_lines, 13, ui.ON_MUTED, leading=16)

    if not items:
        _placeholder(draw, (38, top, width-38, top+(card_h if phone_mode else card_h*2+gap_y)), "NO ENTRIES MATCH THESE FILTERS")

    legend = [("MYTHIC", ui.MYTHIC), ("LEGENDARY", ui.LEGENDARY),
              ("EPIC", ui.EPIC), ("RARE", ui.RARE)]
    lx, ly = 48, height - 48
    for label, color in legend:
        ui.diamond(draw, (lx + 6, ly + 8), 6, fill=color)
        _text(draw, (lx + 18, ly-1), label, MIN_TEXT_PX, color, True, True)
        lx += 36 + int(draw.textlength(label, font=_font(MIN_TEXT_PX, True, True)))
    _text_right(draw, width - 48, ly-1, f"PAGE  {page+1}/{max(1,total_pages)}",
                14, ui.SECONDARY, True, True)
    return image.convert("RGB")

@_localized_banner
def render_index_detail_banner(detail_item, detail_resolver=None, phone_mode=False):
    """Dedicated detail banner with a split desktop and stacked phone composition."""
    width, height = 1200, (1440 if phone_mode else 1080)
    name = str(detail_item.get("name") or "Unknown")
    rarity = str(detail_item.get("rarity") or "Common")
    accent = RARITY.get(rarity, ui.PRIMARY)
    game = str(detail_item.get("game") or "HSR").upper()
    section = str(detail_item.get("section") or detail_item.get("subtitle") or "Archive")
    fragments = detail_item.get("fragments", detail_item.get("fragment_count", ""))
    required_fragments = detail_item.get("required_fragments", 3)
    chips = [(game, ui.SECONDARY), (rarity.upper(), accent), (section.upper(), ui.PRIMARY)]
    if fragments != "":
        chips.append((f"FRAGMENTS  {fragments}/{required_fragments}", ui.SECONDARY))
    image = _base(width, height, "CHARACTER DETAIL", name.upper(),
                  f"{game}  •  {rarity.upper()}  •  {section.upper()}",
                  chips=chips, phone_mode=phone_mode)
    draw = ImageDraw.Draw(image, "RGBA")

    art_path = detail_resolver(detail_item) if callable(detail_resolver) else None
    if phone_mode:
        # Phone: large portrait/artwork first, with all metadata and lore below.
        art_panel = (38, 194, width - 38, 744)
        info_panel = (38, 760, width - 38, height - 36)
        _panel(draw, art_panel, None, accent)
        art_box = (art_panel[0] + 14, art_panel[1] + 14,
                   art_panel[2] - 14, art_panel[3] - 14)
        if not _paste_catalog_art(image, detail_item, art_path, art_box):
            _placeholder(draw, art_box, "ARTWORK UNAVAILABLE")
        _panel(draw, info_panel, "ARCHIVE ENTRY", accent)
        ix, iw = info_panel[0] + 24, info_panel[2] - info_panel[0] - 48
        ny = _draw_lines(draw, ix, info_panel[1] + 54,
                         _wrap(draw, name, _font(34, True), iw, 2),
                         34, ui.ON_SURFACE, True, leading=42)
        rows = [("star", "RARITY", rarity.upper(), accent),
                ("book", "GAME", game, ui.SECONDARY),
                ("gem", "SECTION", section, ui.PRIMARY)]
        if fragments != "":
            rows.append(("shard", "FRAGMENTS", f"{fragments}/{required_fragments}", ui.SECONDARY))
        ry = ny + 14
        for kind, label, val, color in rows:
            _stat_row(draw, ix, ry, iw, kind, label, val, color, size=21, height=48)
            ry += 52
        _section_title(draw, ix, ry + 18, "LORE", ui.SECONDARY, 18)
        lore = str(detail_item.get("lore") or detail_item.get("subtitle") or
                   "No additional description available.").strip()
        lore = translate_catalog_description(_BANNER_LOCALE.get(), lore)
        body_font = _display_font(lore, 27, False)
        leading = 38
        max_lines = max(1, (info_panel[3] - 24 - (ry + 54)) // leading)
        _draw_lines(draw, ix, ry + 54, _wrap(draw, lore, body_font, iw, max_lines),
                    27, ui.ON_MUTED, leading=leading)
    else:
        # Desktop: artwork and information side by side.
        art_panel = (38, CONTENT_TOP, 560, height-36)
        info_panel = (574, CONTENT_TOP, width-38, height-36)
        _panel(draw, art_panel, None, accent)
        art_box = (art_panel[0]+14, art_panel[1]+14, art_panel[2]-14, art_panel[3]-14)
        if not _paste_catalog_art(image, detail_item, art_path, art_box):
            _placeholder(draw, art_box, "ARTWORK UNAVAILABLE")
        _panel(draw, info_panel, "ARCHIVE ENTRY", accent)
        ix, iw = info_panel[0] + 22, info_panel[2] - info_panel[0] - 44
        ny = _draw_lines(draw, ix, info_panel[1] + 52,
                         _wrap(draw, name, _font(30, True), iw, 2), 30, ui.ON_SURFACE, True, leading=36)
        rows = [("star", "RARITY", rarity.upper(), accent),
                ("book", "GAME", game, ui.SECONDARY),
                ("gem", "SECTION", section, ui.PRIMARY)]
        if fragments != "":
            rows.append(("shard", "FRAGMENTS", f"{fragments}/{required_fragments}", ui.SECONDARY))
        ry = ny + 14
        for kind, label, val, color in rows:
            _stat_row(draw, ix, ry, iw, kind, label, val, color, size=17, height=40)
            ry += 44
        _section_title(draw, ix, ry + 16, "LORE", ui.SECONDARY, 14)
        lore = str(detail_item.get("lore") or detail_item.get("subtitle") or
                   "No additional description available.").strip()
        lore = translate_catalog_description(_BANNER_LOCALE.get(), lore)
        body_font = _display_font(lore, 25, False)
        leading = 34
        max_lines = max(1, (info_panel[3] - 22 - (ry + 46)) // leading)
        _draw_lines(draw, ix, ry + 46, _wrap(draw, lore, body_font, iw, max_lines), 25,
                    ui.ON_MUTED, leading=leading)
    return image.convert("RGB")

# --- Unlock --------------------------------------------------------------------

@_localized_banner
def render_unlock_grid(
    items, title, metrics, page, total_pages, image_resolver,
    heading="UNLOCKED COLLECTION",
    subtitle="Unlocked characters, armaments & shard restoration progress",
    empty_text="NOTHING UNLOCKED ON THIS PAGE YET",
    phone_mode=False,
):
    """Six-card roster; optional heading/subtitle also support restoration progress."""
    width, height = 1200, 850
    metrics = [str(m) for m in (metrics or [])]
    colors = [ui.SUCCESS, ui.PRIMARY, ui.SECONDARY, ui.MYTHIC]
    chips = [(m, colors[i % 4]) for i, m in enumerate(metrics[:4])]
    chips.append((f"PAGE  {page+1}/{max(1,total_pages)}", ui.SECONDARY))
    image = _base(width, height, heading,
                  f"{str(title or 'CURATOR').upper()}'S {str(heading).upper()}",
                  subtitle,
                  chips=chips, phone_mode=phone_mode)
    draw = ImageDraw.Draw(image, "RGBA")
    if phone_mode:
        # Phone uses a single-column stack of two full-width collection cards.
        height = 850
        image = _base(width, height, heading,
                      f"{str(title or 'CURATOR').upper()}'S {str(heading).upper()}",
                      subtitle, chips=chips, phone_mode=True)
        draw = ImageDraw.Draw(image, "RGBA")
        left, card_w, card_h, gap_y, top = 38, 1124, 312, 14, CONTENT_TOP
        for i in range(2):
            x, y = left, top + i*(card_h+gap_y)
            item = (items or [])[i] if i < len(items or []) else None
            if not item:
                continue
            rarity = str(item.get("rarity") or "Common")
            accent = RARITY.get(rarity, ui.ON_MUTED)
            owned = bool(item.get("is_unlocked"))
            ui.corner_frame(draw, (x, y, x+card_w, y+card_h), accent=accent, corner=14)
            art_box = (x+10, y+10, x+238, y+card_h-10)
            if not _paste_art(image, image_resolver(item), art_box):
                _placeholder(draw, art_box, "UNIT ART", (*accent, 120))
            tx, tw = x+258, card_w-282
            level = item.get("level", 80)
            try:
                level = int(level or 80)
            except (TypeError, ValueError):
                level = 80
            _text(draw, (tx, y+18), f"LV.{level}  •  {str(item.get('game') or 'HSR').upper()}",
                  15, ui.SECONDARY, True, True)
            _text(draw, (tx, y+44), rarity.upper(), 17, accent, True, True)
            ny = _draw_lines(draw, tx, y+72,
                             _wrap(draw, item.get("name", "Unknown"), _font(27, True), tw, 2),
                             27, ui.ON_SURFACE, True, leading=32)
            effects = _catalog_banner_text(item.get("effects") or item.get("bonus") or "")
            if effects:
                _draw_lines(draw, tx, ny+8, _wrap(draw, effects, _font(16), tw, 2),
                            16, ui.ON_MUTED, leading=21)
            status_y = y+card_h-62
            draw.line((tx, status_y-8, x+card_w-16, status_y-8), fill=ui.OUTLINE_SUBTLE, width=1)
            status_color = ui.SUCCESS if owned else ui.ON_MUTED
            _text(draw, (tx, status_y+2), "✓ RESTORED" if owned else "◈ NOT RESTORED",
                  16, status_color, True, True)
            fragments = item.get("fragments", item.get("fragment_count", 0))
            required_fragments = item.get("required_fragments", 3)
            px = _fragment_pips(draw, tx, status_y+28, fragments, total=required_fragments)
            _text(draw, (px, status_y+28), _fit_text(draw, f"{fragments}/{required_fragments} FRAGMENTS",
                  _font(MIN_TEXT_PX, True, True), max(20, tw-(px-tx))),
                  MIN_TEXT_PX, ui.SECONDARY, True, True)
    else:
        left, gap, card_w, card_h, top = 38, 14, 365, 306, CONTENT_TOP
        for i in range(6):
            col, row = i % 3, i // 3
            x, y = left + col*(card_w+gap), top + row*(card_h+14)
            item = (items or [])[i] if i < len(items or []) else None
            if not item:
                continue
            rarity = str(item.get("rarity") or "Common")
            accent = RARITY.get(rarity, ui.ON_MUTED)
            owned = bool(item.get("is_unlocked"))
            ui.corner_frame(draw, (x, y, x+card_w, y+card_h), accent=accent, corner=12)
            art_box = (x+8, y+8, x+170, y+card_h-8)
            if not _paste_art(image, image_resolver(item), art_box):
                _placeholder(draw, art_box, "UNIT ART", (*accent, 120))
            tx, tw = x+182, card_w-194
            level = item.get("level", 80)
            try:
                level = int(level or 80)
            except (TypeError, ValueError):
                level = 80
            lv_text, lv_size = _fit_size(draw, f"LV.{level}", tw - 20, 15, MIN_TEXT_PX, True, True)
            _text(draw, (tx, y+12), lv_text, lv_size, accent, True, True)
            meta = f"{str(item.get('game') or 'HSR').upper()} • {str(item.get('section') or 'CHARACTER').upper()}"
            my = _draw_lines(draw, tx, y+36, _wrap(draw, meta, _font(MIN_TEXT_PX, True, True), tw, 2),
                             MIN_TEXT_PX, ui.ON_MUTED, True, True, leading=17)
            _text(draw, (tx, my+4), _fit_text(draw, rarity.upper(), _font(14, True, True), tw),
                  14, accent, True, True)
            ny = _draw_lines(draw, tx, my+26,
                             _wrap(draw, item.get('name', 'Unknown'), _font(18, True), tw, 2),
                             18, ui.ON_SURFACE, True, leading=22)
            effects = _catalog_banner_text(item.get("effects") or item.get("bonus") or "")
            status_y = y + card_h - 62
            if effects:
                room = max(0, (status_y - 10 - (ny + 6)) // 17)
                if room:
                    _draw_lines(draw, tx, ny+6, _wrap(draw, effects, _font(MIN_TEXT_PX), tw, room),
                                MIN_TEXT_PX, ui.ON_MUTED, leading=17)
            draw.line((tx, status_y - 6, x+card_w-12, status_y - 6), fill=ui.OUTLINE_SUBTLE, width=1)
            status_color = ui.SUCCESS if owned else ui.ON_MUTED
            status = "✓ RESTORED" if owned else "◈ NOT RESTORED"
            _text(draw, (tx, status_y + 2), status, MIN_TEXT_PX, status_color, True, True)
            fragments = item.get("fragments", item.get("fragment_count", 0))
            required_fragments = item.get("required_fragments", 3)
            px = _fragment_pips(draw, tx, status_y + 26, fragments, total=required_fragments)
            _text(draw, (px, status_y + 26), _fit_text(draw, f"{fragments}/{required_fragments} FRAGMENTS",
                  _font(MIN_TEXT_PX, True, True), tw - (px - tx)), MIN_TEXT_PX, ui.SECONDARY, True, True)
    if not items:
        _placeholder(draw, (38, top, width-38, top+(card_h if phone_mode else card_h*2+14)), empty_text)
    return image.convert("RGB")


# --- Museum --------------------------------------------------------------------

@_localized_banner
def render_museum_banner(
    player, featured_name, featured_info, image_path, max_slots,
    collection_count, displayed_count, phone_mode=False, synergy=1.0,
):
    """Wide desktop hero or compact, larger-type phone hero."""
    width, height = 1200, (420 if phone_mode else 360)
    if phone_mode:
        chips = [
            (f"{_banner_text('MUSEUM LV')}  {player.get('museum_lv', 1)}", ui.PRIMARY),
            (f"{_banner_text('DISPLAY')}  {displayed_count}/{max_slots}", ui.SUCCESS),
            (f"{_banner_text('SYNERGY')}  {synergy:.2f}", ui.SECONDARY),
        ]
    else:
        chips = [
            (f"{_banner_text('MUSEUM LV')}  {player.get('museum_lv', 1)}", ui.PRIMARY),
            (f"{_banner_text('DISPLAY')}  {displayed_count}/{max_slots}", ui.SUCCESS),
            (f"{_banner_text('COLLECTED')}  {collection_count} {_banner_text('CURIOS')}", ui.SECONDARY),
            (_banner_text("30 CURIOS"), ui.MYTHIC),
        ]
    museum_name = str(player.get("museum_name") or _banner_text("Curator")).upper()
    image = _base(
        width, height,
        "THE ASTRIX CURIO ARCHIVE",
        f"{museum_name} · {_banner_text('Museum')}",
        _banner_text("A private exhibition of original ASTRIX discoveries"),
        chips=chips,
        phone_mode=phone_mode,
    )
    draw = ImageDraw.Draw(image, "RGBA")
    # Phone header chips end at y=170; start the exhibit panel below them.
    content_top = 190 if phone_mode else CONTENT_TOP
    box = (38, content_top, width - 38, height - 22)
    ui.corner_frame(draw, box, accent=ui.PRIMARY, fill=ui.SURFACE_LOW, corner=18)
    art_box = (52, content_top + 12, 390, height - 38)
    if not _paste_art(image, image_path, art_box):
        _placeholder(draw, art_box, _banner_text("CURIO ARTWORK"))
    tx = 420
    tw = width - 470
    info = featured_info if isinstance(featured_info, dict) else {}
    curio_id = str(info.get("id") or "CUR-001")
    category = str(info.get("category") or "THE STARBOUND ATLAS")
    text_size = 16 if phone_mode else 14
    title_size = 31
    body_size = 17
    _section_title(draw, tx, content_top + 18,
                   f"{_banner_text('FEATURED EXHIBIT')}  /  {curio_id}  /  {_catalog_banner_text(category)}",
                   ui.SECONDARY, text_size)
    name = str(featured_name or "The Atlas of Dying Stars")
    name_y = _draw_lines(
        draw, tx, content_top + 54,
        _wrap(draw, name, _font(title_size, True), tw, 2),
        title_size, ui.ON_SURFACE, True, leading=title_size + 5,
    )
    description = _catalog_banner_text(
        info.get("description") or info.get("lore")
        or _banner_text("The ASTRIX Curio Archive preserves rare discoveries from across the multiverse.")
    )
    if phone_mode:
        description = _fit_text(draw, description, _font(body_size), tw)
        _text(draw, (tx, name_y + 8), description, body_size, ui.ON_MUTED)
    else:
        _draw_lines(draw, tx, name_y + 8,
                    _wrap(draw, description, _font(body_size), tw, 2),
                    body_size, ui.ON_MUTED, leading=body_size + 5)
    if not phone_mode:
        _text(draw, (tx, height - 48),
              _banner_text("30 ORIGINAL EXHIBITS  •  SIX COLLECTIONS  •  CURATE YOUR OWN DISPLAY"),
              14, ui.SECONDARY, True, True)
    return image.convert("RGB")


@_localized_banner
def render_museum_gallery(
    player, names, page, max_slots, synergy, pool, image_resolver, per_page=4
):
    """Render the Stitch Museum exhibition: desktop 2×2, phone stacked cards."""
    width = 1200
    requested_page_size = int(per_page or 4)
    per_page = 1 if requested_page_size <= 1 else (2 if requested_page_size <= 2 else 4)
    total_pages = max(1, (len(names) + per_page - 1) // per_page)
    shown = names[page * per_page:(page + 1) * per_page]
    phone_layout = per_page <= 2
    empty_state = not shown
    locale = _BANNER_LOCALE.get()

    if phone_layout:
        content_top = 78
        card_h = 360 if len(shown) <= 1 else 350
        image_height = 620 if empty_state else content_top + len(shown) * card_h + max(0, len(shown)-1) * 14 + 66
    else:
        content_top = 172
        # Desktop Museum uses a wide 1200×770 exhibition canvas. Four Curios
        # remain in a 2×2 grid, but each card is tall enough for real artwork,
        # readable descriptions, and an unclipped status line.
        card_h = 320 if len(shown) <= 2 else 260
        image_height = 770

    image = Image.new("RGBA", (width, image_height), (*ui.SURFACE, 255))
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rounded_rectangle((18, 18, width-18, image_height-18), radius=24,
                           fill=ui.SURFACE, outline=ui.OUTLINE, width=2)
    for gx in range(30, width-24, 24):
        for gy in range(30, image_height-24, 24):
            draw.point((gx, gy), fill=(*ui.SECONDARY, 60))
    ui.gradient_bar(draw, width, 20, (ui.SECONDARY, ui.PRIMARY, ui.SECONDARY),
                    height=5, inset=24)
    if phone_layout:
        _text_center(draw, width // 2, 30, _banner_text("CURIO EXHIBITION"), 30,
                     ui.SECONDARY, True, True)
        _text_right(draw, width - 48, 32,
                    f"{_banner_text('PAGE')}  {page + 1}/{total_pages}", 24, ui.ON_MUTED, True, True)
    else:
        _text(draw, (48, 30), _banner_text("THE ASTRIX CURIO ARCHIVE"), 14,
              ui.SECONDARY, True, True)
        museum_name = str(player.get("museum_name") or _banner_text("Curator")).upper()
        header_title = f"{museum_name} · {_banner_text('Exhibition')}"
        _text(draw, (48, 58), _fit_text(draw, header_title, _font(34, True), 540, 60),
              34, ui.ON_SURFACE, True)
        subtitle = _banner_text("Original ASTRIX Curios • Restore rare discoveries and curate your own display")
        subtitle_lines = _wrap(draw, subtitle, _display_font(subtitle, 13), 550, 2)
        _draw_lines(draw, 48, 104, subtitle_lines, 13, ui.ON_MUTED, leading=16)
        stat_cards = [
            (_banner_text("MUSEUM LEVEL"), f"Lv. {player.get('museum_lv', 1)}", ui.ON_SURFACE),
            (_banner_text("ON DISPLAY"), f"{len(player.get('displayed', []))} / {max_slots}", ui.PRIMARY),
            (_banner_text("TOTAL SYNERGY"), f"×{synergy:.2f}", ui.SECONDARY),
        ]
        for stat_index, (label, value, accent) in enumerate(stat_cards):
            sx = 650 + stat_index * 174
            draw.rounded_rectangle((sx, 42, sx + 162, 132), radius=13,
                                   fill=ui.SURFACE_CARD, outline=ui.OUTLINE, width=2)
            _text(draw, (sx + 12, 58), label, 13, ui.ON_MUTED, True, True)
            _text(draw, (sx + 12, 91), value, 23, accent, True)

    displayed = set(player.get("displayed", []) or [])

    if empty_state:
        box = (38, content_top, width - 38, image.height - 64)
        ui.corner_frame(draw, box, accent=ui.SECONDARY, corner=16)
        center_x = width // 2
        if phone_layout:
            _text_center(draw, center_x, box[1] + 112,
                         _banner_text("YOUR EXHIBITION IS AWAITING ITS FIRST DISCOVERY"),
                         34, ui.SECONDARY, True, True)
            _text_center(draw, center_x, box[1] + 210,
                         _banner_text("NO RESTORED CURIOS YET"), 43, ui.ON_SURFACE, True)
            empty_copy = _banner_text("Restore an original ASTRIX Curio through Expeditions to fill this gallery.")
            _draw_lines(draw, 100, box[1] + 292,
                        _wrap(draw, empty_copy, _font(28), width - 200, 2),
                        28, ui.ON_MUTED, leading=36)
            last_copy = _banner_text("Your display cases will appear here when your collection grows.")
            _draw_lines(draw, 100, box[1] + 390,
                        _wrap(draw, last_copy, _font(25), width - 200, 2),
                        25, ui.ON_SUBTLE, leading=32)
        else:
            _text_center(draw, center_x, box[1] + 105,
                         _banner_text("YOUR EXHIBITION IS AWAITING ITS FIRST DISCOVERY"),
                         21, ui.SECONDARY, True, True)
            _text_center(draw, center_x, box[1] + 170,
                         _banner_text("NO RESTORED CURIOS YET"), 30, ui.ON_SURFACE, True)
            _text_center(draw, center_x, box[1] + 226,
                         _banner_text("Restore an original ASTRIX Curio through Expeditions to fill this gallery."),
                         17, ui.ON_MUTED)
            _text_center(draw, center_x, box[1] + 276,
                         _banner_text("Your display cases will appear here when your collection grows."),
                         15, ui.ON_SUBTLE)
    else:
        if phone_layout:
            card_w = width - 76
        elif len(shown) <= 2:
            card_w = width - 76 if len(shown) == 1 else 556
        else:
            card_w = 556

        for index, name in enumerate(shown):
            if phone_layout:
                x = 38
                y = content_top + index * (card_h + 14)
            elif len(shown) <= 2:
                x = 38 + index * (card_w + 12)
                y = content_top
            else:
                x = 38 + (index % 2) * (card_w + 12)
                y = content_top + (index // 2) * (card_h + 12)

            info = pool.get(name, {}) or {}
            rarity = str(info.get("rarity") or "Common")
            accent = RARITY.get(rarity, ui.ON_MUTED)
            ui.corner_frame(draw, (x, y, x + card_w, y + card_h),
                            accent=accent, corner=16)

            curio_id = str(info.get("id") or f"EXHIBIT {page * per_page + index + 1:02d}")
            category = _catalog_banner_text(str(info.get("category") or "ASTRIX ARCHIVE"))
            if phone_layout:
                # Stitch phone reference: full-width artwork first, then a
                # readable title/metadata block; never squeeze a desktop card.
                _section_title(draw, x + 18, y + 12,
                               f"{_banner_text('Pedestal')}  #{page * per_page + index + 1:02d}",
                               ui.SECONDARY, 23)
                _text_right(draw, x + card_w - 18, y + 12,
                            _banner_text(rarity.upper()), 24, accent, True, True)
                art_box = (x + 12, y + 42, x + card_w - 12, y + 246)
                if not _paste_art(image, image_resolver(name, info), art_box):
                    _placeholder(draw, art_box, _banner_text("CURIO ARTWORK"), accent)
                _draw_lines(draw, x + 22, y + 258,
                            _wrap(draw, name, _font(33, True), card_w - 44, 1),
                            33, ui.ON_SURFACE, True, leading=38)
                meta = f"{_banner_text(rarity.upper())}  •  {category.upper()[:30]}"
                _text(draw, (x + 22, y + 303),
                      _fit_text(draw, meta, _font(17, True), card_w - 44),
                      17, accent, True, True)
                active = name in displayed
                status = _banner_text("ON DISPLAY") if active else _banner_text("RESTORED")
                _text(draw, (x + 22, y + card_h - 28), status, 18,
                      ui.SUCCESS if active else ui.ON_MUTED, True, True)
            else:
                if len(shown) <= 2:
                    art_width = 280 if len(shown) == 1 else 180
                else:
                    art_width = 204
                art_box = (x + 10, y + 10, x + 10 + art_width, y + card_h - 10)
                if not _paste_art(image, image_resolver(name, info), art_box):
                    _placeholder(draw, art_box, _banner_text("CURIO ARTWORK"), accent)
                tx = art_box[2] + 18
                tw = x + card_w - 22 - tx
                _section_title(draw, tx, y + 16,
                               f"{curio_id}  /  {category.upper()[:34]}",
                               ui.ON_SUBTLE, 14)
                name_size = 24 if len(shown) <= 2 else 22
                _draw_lines(draw, tx, y + 48,
                            _wrap(draw, name, _font(name_size, True), tw, 1 if len(shown) > 2 else 2),
                            name_size, ui.ON_SURFACE, True, leading=name_size + 4)
                description = _catalog_banner_text(
                    info.get("description") or info.get("lore")
                    or _banner_text("A restored Curio preserved in the ASTRIX Multiverse Archive.")
                )
                description_y = y + 112 if len(shown) <= 2 else y + 104
                description_size = 16
                description_lines = 3 if len(shown) <= 2 else 2
                _draw_lines(draw, tx, description_y,
                            _wrap(draw, description, _font(description_size), tw, description_lines),
                            description_size, ui.ON_MUTED, leading=description_size + 4)
                active = name in displayed
                status = _banner_text("ON DISPLAY") if active else _banner_text("RESTORED COLLECTION")
                _text(draw, (tx, y + card_h - (32 if len(shown) <= 2 else 24)), status, 14,
                      ui.SUCCESS if active else ui.ON_MUTED, True, True)

    footer_y = image.height - 48
    _section_title(draw, 48, footer_y, _banner_text("ASTRIX ORIGINALS  •  SIX CURIO COLLECTIONS"),
                   ui.SECONDARY, 14 if not phone_layout else 22)
    frame_enabled = (
        "celestial_frame" in (player.get("owned_items") or [])
        and bool((player.get("item_toggles") or {}).get("celestial_frame", True))
    )
    if frame_enabled:
        draw.rounded_rectangle(
            (16, 16, width - 16, image.height - 16),
            radius=24, outline=(226, 190, 104, 235), width=5,
        )
        draw.rounded_rectangle(
            (25, 25, width - 25, image.height - 25),
            radius=18, outline=(248, 224, 164, 125), width=1,
        )
    return image.convert("RGB")

# --- Team ----------------------------------------------------------------------

def _team_slot(image, draw, box, index, entry, image_loader, show_state=True):
    """One team slot card: big contained portrait left, readable loadout right."""
    x, y, x1, y1 = box
    selected = bool(entry.get("selected"))
    rarity = str(entry.get("rarity") or "Common")
    empty = bool(entry.get("empty"))
    accent = ui.PRIMARY if selected else (ui.OUTLINE if empty else RARITY.get(rarity, ui.OUTLINE))
    ui.corner_frame(draw, box, accent=accent, corner=14, accent_width=3 if selected else 2)
    state = ("SELECTED" if selected else ("EMPTY" if empty else "ACTIVE")) if show_state else ""
    _section_title(draw, x+14, y+12, f"SLOT 0{index+1}" + (f"  •  {state}" if state else ""),
                   accent if not empty else ui.ON_SUBTLE, 14)
    art_box = (x+12, y+40, x+196, y1-12)
    tx, tw = x+210, x1-x-224
    if empty:
        _placeholder(draw, art_box, "EMPTY")
        _draw_lines(draw, tx, y+60, _wrap(draw, "No character assigned to this slot",
                    _font(15), tw, 2), 15, ui.ON_MUTED)
        return
    path = entry.get("image_path") or entry.get("local_image")
    if not _paste_loaded_art(image, image_loader, entry, path, art_box, bottom_align=True):
        _placeholder(draw, art_box, "NO ART")
    ny = _draw_lines(draw, tx, y+42, _wrap(draw, entry.get("name", "Unknown"), _font(20, True), tw, 2),
                     20, ui.ON_SURFACE, True, leading=24)
    meta = f"{str(entry.get('game') or '—').upper()}  •  {rarity.upper()}"
    _text(draw, (tx, ny+4), _fit_text(draw, meta, _font(14, True, True), tw), 14,
          RARITY.get(rarity, ui.ON_MUTED), True, True)
    py = ny + 30
    ability = entry.get("ability_name")
    desc = entry.get("ability_desc")
    arm = entry.get("armament") or "No Armament"
    if ability is not None or desc is not None:
        _text(draw, (tx, py), "PASSIVE  /  ARMAMENT", MIN_TEXT_PX, ui.ON_SUBTLE, True, True)
        ability = str(ability or "Passive")
        desc = _catalog_banner_text(desc or "Boosts expedition output.")
        arm_lines = _wrap(draw, f"ARM  {arm}", _font(14, True), tw, 2)
        arm_y = y1 - 14 - len(arm_lines) * 18
        room = max(1, (arm_y - 6 - (py + 22)) // 18)
        _draw_lines(draw, tx, py+22, _wrap(draw, f"{ability}: {desc}", _font(14), tw, room),
                    14, ui.ON_MUTED, leading=18)
        _draw_lines(draw, tx, arm_y, arm_lines, 14, ui.SECONDARY, True, leading=18)
    else:
        _draw_lines(draw, tx, py, _wrap(draw, f"ARMAMENT  {arm}", _font(14, True), tw, 2),
                    14, ui.SECONDARY, True, leading=18)


@_localized_banner
def render_team_banner(entries, image_loader, team_buffs=None, phone_mode=False):
    """Horizontal four-portrait team banner with individual buffs below each image."""
    width, height = 1200, 920
    active_count = sum(1 for entry in entries if not entry.get("empty"))
    image = _base(width, height, "ACTIVE TEAM", "YOUR ACTIVE TEAM",
                  "Four character portraits • individual passives below • team bonuses at the bottom",
                  chips=[(f"ACTIVE SLOTS  {active_count}/4", ui.SUCCESS),
                         ("CHARACTER + ARMAMENT", ui.PRIMARY),
                         ("EDIT WITH DISCORD CONTROLS", ui.SECONDARY)],
                  phone_mode=phone_mode)
    draw = ImageDraw.Draw(image, "RGBA")
    if phone_mode:
        # Phone mode is a genuinely compact composition: four stacked rows,
        # artwork remains visible, and per-character passive prose is omitted.
        height = 1120
        image = _base(width, height, "ACTIVE TEAM", "YOUR ACTIVE TEAM",
                      "Four compact character cards • artwork + armament • team-wide bonuses",
                      chips=[(f"ACTIVE SLOTS  {active_count}/4", ui.SUCCESS),
                             ("TEAM SUMMARY", ui.PRIMARY),
                             ("EDIT WITH DISCORD CONTROLS", ui.SECONDARY)],
                      phone_mode=True)
        draw = ImageDraw.Draw(image, "RGBA")
        left, card_w, card_h, gap_y = 38, 1124, 174, 10
        top = CONTENT_TOP + 2
        for index in range(4):
            entry = entries[index] if index < len(entries) else {"empty": True}
            x, y = left, top + index * (card_h + gap_y)
            empty = bool(entry.get("empty"))
            rarity = str(entry.get("rarity") or "Common")
            accent = ui.OUTLINE if empty else RARITY.get(rarity, ui.PRIMARY)
            ui.corner_frame(draw, (x, y, x + card_w, y + card_h),
                            accent=accent, corner=12)
            art_box = (x + 10, y + 10, x + 176, y + card_h - 10)
            if empty:
                _placeholder(draw, art_box, "EMPTY SLOT", accent)
                _text(draw, (x + 198, y + 48), f"SLOT 0{index + 1}  •  NO CHARACTER ASSIGNED",
                      21, ui.ON_MUTED, True, True)
                continue
            if not _paste_loaded_art(
                image, image_loader, entry,
                entry.get("image_path") or entry.get("local_image"),
                art_box, bottom_align=True
            ):
                _placeholder(draw, art_box, "NO ART", accent)
            tx, tw = x + 198, card_w - 226
            _text(draw, (tx, y + 14), f"SLOT 0{index + 1}  •  {str(entry.get('game') or '—').upper()}",
                  16, ui.SECONDARY, True, True)
            name = str(entry.get("name") or "Unknown")
            _draw_lines(draw, tx, y + 42, _wrap(draw, name, _font(26, True), tw, 2),
                        26, ui.ON_SURFACE, True, leading=31)
            _text(draw, (tx, y + 112),
                  _fit_text(draw, f"{rarity.upper()}  •  ARMAMENT  {entry.get('armament') or 'No Armament'}",
                            _font(17, True), tw),
                  17, accent, True, True)

        buffs = team_buffs if isinstance(team_buffs, dict) else {}
        panel = (38, top + 4 * card_h + 3 * gap_y + 12, width - 38, height - 22)
        _panel(draw, panel, "TEAM-WIDE BONUSES", ui.SECONDARY)
        rows = [
            ("COINS", f"+{float(buffs.get('coin_mult', 0) or 0)*100:.1f}%", ui.PRIMARY),
            ("DROP LUCK", f"+{float(buffs.get('luck_mult', 0) or 0)*100:.1f}%", ui.MYTHIC),
            ("SYNERGY", f"+{float(buffs.get('synergy_flat', 0) or 0):.2f}×", ui.SECONDARY),
            ("EXTRA DROP", f"+{int(buffs.get('extra_drop', 0) or 0)}", ui.SUCCESS),
        ]
        col_w = (panel[2] - panel[0] - 40 - 3 * 16) // 4
        for i, (label, value, color) in enumerate(rows):
            _stat_row(draw, panel[0] + 20 + i * (col_w + 16), panel[1] + 42,
                      col_w, "gem", label, value, color, size=17, height=44,
                      divider=False)
        return image.convert("RGB")
    card_y, card_h, card_w, gap = CONTENT_TOP, 590, 270, 14
    for index in range(4):
        entry = entries[index] if index < len(entries) else {"empty": True}
        x, y = 38 + index * (card_w + gap), card_y
        empty = bool(entry.get("empty"))
        rarity = str(entry.get("rarity") or "Common")
        accent = ui.OUTLINE if empty else RARITY.get(rarity, ui.PRIMARY)
        ui.corner_frame(draw, (x, y, x + card_w, y + card_h), accent=accent, corner=14)
        _section_title(draw, x + 12, y + 12, f"SLOT 0{index + 1}", accent, 15)
        art_box = (x + 12, y + 42, x + card_w - 12, y + 360)
        if empty:
            _placeholder(draw, art_box, "EMPTY SLOT", accent)
            _draw_lines(draw, x + 16, y + 378,
                        _wrap(draw, "No character assigned", _font(17, True), card_w - 32, 2),
                        17, ui.ON_MUTED, True, leading=21)
            continue
        art_path = entry.get("image_path") or entry.get("local_image")
        if not _paste_loaded_art(image, image_loader, entry, art_path, art_box, bottom_align=True):
            _placeholder(draw, art_box, "NO ART", accent)
        name = str(entry.get("name") or "Unknown")
        name_y = _draw_lines(draw, x + 14, y + 370,
                             _wrap(draw, name, _font(19, True), card_w - 28, 1),
                             19, ui.ON_SURFACE, True, leading=23)
        meta = f"{str(entry.get('game') or '—').upper()}  •  {rarity.upper()}"
        _text(draw, (x + 14, name_y + 4), _fit_text(draw, meta, _font(13, True, True), card_w - 28),
              13, accent, True, True)
        buff_name = str(entry.get("ability_name") or "Character passive")
        buff_desc = _catalog_banner_text(entry.get("ability_desc") or "No individual buff description available.")
        _section_title(draw, x + 14, name_y + 29, "INDIVIDUAL BUFF", ui.SECONDARY, 13)
        _draw_lines(draw, x + 14, name_y + 52,
                    _wrap(draw, buff_name, _font(15, True), card_w - 28, 1),
                    15, ui.ON_SURFACE, True, leading=18)
        desc_y = name_y + 76
        desc_room = max(1, (y + card_h - 44 - desc_y) // 17)
        _draw_lines(draw, x + 14, desc_y,
                    _wrap(draw, buff_desc, _font(13), card_w - 28, min(3, desc_room)),
                    13, ui.ON_MUTED, leading=17)
        armament = str(entry.get("armament") or "No Armament")
        _text(draw, (x + 14, y + card_h - 29),
              _fit_text(draw, f"ARM  {armament}", _font(13, True), card_w - 28),
              13, ui.SECONDARY, True, True)
    buffs = team_buffs if isinstance(team_buffs, dict) else {}
    rows = [
        ("coin", "COIN BUFF", f"+{float(buffs.get('coin_mult', 0) or 0)*100:.1f}%", ui.PRIMARY),
        ("star", "DROP LUCK", f"+{float(buffs.get('luck_mult', 0) or 0)*100:.1f}%", ui.MYTHIC),
        ("spark", "TEAM SYNERGY", f"+{float(buffs.get('synergy_flat', 0) or 0):.2f}×", ui.SECONDARY),
        ("gem", "EXTRA DROP", f"+{int(buffs.get('extra_drop', 0) or 0)}", ui.SUCCESS),
    ]
    panel = (38, 790, width - 38, height - 28)
    _panel(draw, panel, "TEAM-WIDE BONUSES", ui.SECONDARY)
    col_w = (panel[2] - panel[0] - 40 - 3 * 16) // 4
    for i, (kind, label, value, color) in enumerate(rows):
        _stat_row(draw, panel[0] + 20 + i * (col_w + 16), panel[1] + 43,
                  col_w, kind, label, value, color, size=17, height=44, divider=False)
    return image.convert("RGB")

# --- Profile -------------------------------------------------------------------

PROFILE_TABS = ("overview", "team", "resources", "progression")


@_localized_banner
def render_profile_dashboard(player, display_name, avatar_bytes, pool, total, achievement_total,
                             shard_key, find_image, tab="overview", image_loader=None,
                             phone_mode=False, avatar_frame_bytes=None, badge_bytes=None):
    """Profile banner with independent desktop and phone-first compositions.
    ``tab`` selects overview / team / resources / progression."""
    width = 1200
    tab = str(tab or "overview").lower()
    if tab not in PROFILE_TABS:
        tab = "overview"
    height = (2010 if tab == "overview" else 1500) if phone_mode else 900
    stones = player.get("stones") or {}
    shards = int(player.get(shard_key, player.get("astral_shards", player.get("shards", 0))) or 0)
    coins = int(player.get('coins', 0) or 0)
    restored = len(player.get("completed", []) or [])
    rate = restored / max(1, total)
    streak = max(int(player.get("streak", 0) or 0), int(player.get("daily_streak", 0) or 0))
    name = str(display_name or "Curator")
    title = str(player.get("equipped_title") or "Unassigned")
    level = int(player.get("museum_lv", 1) or 1)
    dig_level = int(player.get("dig_lv", 1) or 1)
    achievements = len(player.get("achievements", []) or [])
    synergy = float(player.get('synergy', 1.0) or 1.0)
    team = [str(x) for x in (player.get("team") or []) if isinstance(x, str) and x][:4]
    games = sorted({str((pool.get(m) or {}).get("game") or "HSR").upper() for m in team})

    chips = [(f"CURATOR LV.{level}", ui.PRIMARY), (f"STREAK  {streak}D", ui.SUCCESS),
             (f"COLLECTION  {rate*100:.1f}%", ui.SECONDARY)]
    chips += [(g, ui.SECONDARY) for g in games[:3]]
    eyebrow = {"overview": "CURATOR PROFILE", "team": "PROFILE  ·  TEAM",
               "resources": "PROFILE  ·  RESOURCES", "progression": "PROFILE  ·  PROGRESSION"}[tab]
    image = _base(width, height, eyebrow, name, f"Title  •  {title}", chips=chips, phone_mode=phone_mode)
    draw = ImageDraw.Draw(image, "RGBA")

    resource_rows = [
        ("coin", "Coins", f"{coins:,}", ui.PRIMARY),
        ("shard", "Astral Shards", f"{shards:,}", ui.SECONDARY),
        ("gem", "Rough Stones", f"{int(stones.get('rough', 0) or 0):,}", ui.ON_SURFACE),
        ("gem", "Astral Stones", f"{int(stones.get('astral', 0) or 0):,}", ui.SECONDARY),
        ("gem", "Primordial", f"{int(stones.get('primordial', 0) or 0):,}", ui.MYTHIC),
        ("flame", "Daily Streak", f"{streak:,} days", ui.SUCCESS),
    ]
    progress_rows = [
        ("book", "Restored", f"{restored:,} / {max(1,total):,}", ui.SUCCESS),
        ("level", "Museum", f"LV.{level}", ui.PRIMARY),
        ("pick", "Excavation", f"LV.{dig_level}", ui.PRIMARY),
        ("star", "Achievements", f"{achievements:,} / {achievement_total:,}", ui.MYTHIC),
        ("spark", "Synergy", f"×{synergy:.2f}", ui.SECONDARY),
    ]

    def member_entry(member):
        info = pool.get(member) or {}
        art_path = info.get("local_image") or find_image(member, info)
        arm = (player.get("equipped_armaments") or {}).get(member) or info.get("armament") or "No Armament"
        return {"name": member, **info, "local_image": art_path, "image_path": art_path,
                "armament": arm, "rarity": info.get("rarity") or "Common",
                "game": info.get("game") or "HSR"}

    if phone_mode:
        # A genuine phone-first vertical dashboard, not a scaled desktop panel.
        def phone_panel(box, heading, accent=ui.PRIMARY):
            _panel(draw, box, heading, accent)
            return box[0] + 22, box[1] + 52, box[2] - box[0] - 44

        if tab == "overview":
            x, y, w = phone_panel((38, CONTENT_TOP, 1162, 610), "CURATOR IDENTITY", ui.PRIMARY)
            _circle_avatar(image, draw, avatar_bytes, (x+125, y+145), 94, frame_bytes=avatar_frame_bytes, badge_bytes=badge_bytes)
            tx = x + 260
            _draw_lines(draw, tx, y+20, _wrap(draw, name, _font(29, True), w-280, 2),
                        29, ui.ON_SURFACE, True, leading=35)
            _draw_lines(draw, tx, y+104, _wrap(draw, title.upper(), _font(16, True, True), w-280, 2),
                        16, ui.MYTHIC, True, True, leading=21)
            _stat_row(draw, tx, y+160, w-280, "level", "CURATOR LEVEL",
                      f"LV.{level}", ui.PRIMARY, size=20, height=44)
            _text(draw, (tx, y+222), f"STREAK  •  {streak} DAYS", 15, ui.SECONDARY, True, True)
            _text(draw, (x, y+270), "COLLECTION COMPLETION", 15, ui.ON_MUTED, True, True)
            _text_right(draw, x+w, y+270, f"{rate*100:.1f}%", 15, ui.SUCCESS, True, True)
            draw.rounded_rectangle((x, y+298, x+w, y+316), radius=9,
                                   fill=ui.SURFACE_SLOT, outline=ui.OUTLINE, width=1)
            fill_w = int(w * min(1.0, max(0.0, rate)))
            if fill_w > 4:
                draw.rounded_rectangle((x, y+298, x+fill_w, y+316), radius=9, fill=ui.SUCCESS)

            x, y, w = phone_panel((38, 620, 1162, 950), "CURRENCIES & GEODES", ui.SECONDARY)
            for i, (kind, label, val, color) in enumerate(resource_rows[:5]):
                _stat_row(draw, x, y+i*48, w, kind, label, val, color, size=18, height=42,
                          divider=i < 4)

            x, y, w = phone_panel((38, 970, 1162, 1170), "COLLECTION & ACTIVITY", ui.PRIMARY)
            _stat_row(draw, x, y, w, "book", "RESTORED",
                      f"{restored:,}/{max(1,total):,}", ui.SUCCESS, size=18, height=42)
            _stat_row(draw, x, y+48, w, "star", "ACHIEVEMENTS",
                      f"{achievements:,}/{achievement_total:,}", ui.MYTHIC, size=18, height=42, divider=False)
            _text(draw, (x, y+104),
                  f"MUSEUM LV.{level}  •  EXCAVATION LV.{dig_level}  •  STREAK {streak}D",
                  14, ui.SECONDARY, True, True)

            x, y, w = phone_panel((38, 1190, 1162, 1970), "TEAM & SHOWCASE", ui.CYAN)
            _text_right(draw, x+w, y-2, f"{len(team)}/4 DEPLOYED", 14, ui.SECONDARY, True, True)
            slot_h = 168
            for i in range(4):
                sy = y + 22 + i * (slot_h + 10)
                member = team[i] if i < len(team) else None
                sx = x
                ui.corner_frame(draw, (sx, sy, sx+w, sy+slot_h),
                                accent=ui.OUTLINE, fill=ui.SURFACE_CARD, corner=12)
                if not member:
                    _text(draw, (sx+24, sy+48), f"SLOT 0{i+1}  •  EMPTY",
                          17, ui.ON_MUTED, True, True)
                    continue
                entry = member_entry(member)
                art_box = (sx+12, sy+9, sx+152, sy+slot_h-9)
                if not _paste_loaded_art(image, image_loader, entry, entry.get("local_image"), art_box):
                    _placeholder(draw, art_box, "ART")
                tx, tw = sx+172, w-196
                _draw_lines(draw, tx, sy+24, _wrap(draw, member, _font(25, True), tw, 2),
                            25, ui.ON_SURFACE, True, leading=30)
                _text(draw, (tx, sy+82),
                      f"{str(entry.get('game') or '—').upper()}  •  {str(entry.get('rarity') or 'COMMON').upper()}",
                      17, ui.SECONDARY, True, True)
                armament = str(entry.get("armament") or "No Armament")
                _draw_lines(draw, tx, sy+116, _wrap(draw, f"ARMAMENT  ·  {armament}", _font(15), tw, 1),
                            15, ui.ON_MUTED, leading=18)
            return image.convert("RGB")

        if tab == "team":
            phone_panel((38, CONTENT_TOP, 1162, 1460), "ACTIVE TEAM SHOWCASE", ui.CYAN)
            for i in range(4):
                member = team[i] if i < len(team) else None
                entry = member_entry(member) if member else {"empty": True}
                _team_slot(image, draw, (38, CONTENT_TOP+i*300, 1162, CONTENT_TOP+i*300+280),
                           i, entry, image_loader, show_state=False)
            return image.convert("RGB")

        x, y, w = phone_panel((38, CONTENT_TOP, 1162, 1460),
                              "RESOURCES / VAULT" if tab == "resources" else "PROGRESSION / ARCHIVE",
                              ui.PRIMARY if tab == "resources" else ui.SECONDARY)
        rows = resource_rows if tab == "resources" else progress_rows
        for i, (kind, label, val, color) in enumerate(rows):
            _stat_row(draw, x, y+i*76, w, kind, label, val, color, size=24, height=62)
        if tab == "progression":
            bar_y = y+len(rows)*76+14
            draw.rounded_rectangle((x, bar_y, x+w, bar_y+20), radius=9,
                                   fill=ui.SURFACE_SLOT, outline=ui.OUTLINE, width=1)
            fill_w = int(w * min(1.0, max(0.0, rate)))
            if fill_w > 4:
                draw.rounded_rectangle((x, bar_y, x+fill_w, bar_y+20), radius=9, fill=ui.SUCCESS)
        return image.convert("RGB")

    def progress_bar(x, y, w):
        _text(draw, (x, y), "COLLECTION", MIN_TEXT_PX, ui.ON_MUTED, True, True)
        _text_right(draw, x + w, y, f"{rate*100:.1f}%", MIN_TEXT_PX, ui.SUCCESS, True, True)
        draw.rounded_rectangle((x, y+22, x+w, y+36), radius=7, fill=ui.SURFACE_SLOT,
                               outline=ui.OUTLINE, width=1)
        fill_w = int(w * min(1.0, max(0.0, rate)))
        if fill_w > 4:
            draw.rounded_rectangle((x, y+22, x+fill_w, y+36), radius=7, fill=ui.SUCCESS)

    if tab == "team":
        card_w, card_h = 556, 340
        for i in range(4):
            col, row = i % 2, i // 2
            x, y = 38 + col*(card_w+12), CONTENT_TOP + row*(card_h+12)
            entry = member_entry(team[i]) if i < len(team) else {"empty": True}
            _team_slot(image, draw, (x, y, x+card_w, y+card_h), i, entry, image_loader,
                       show_state=False)
        return image.convert("RGB")

    if tab in ("resources", "progression"):
        side = (38, CONTENT_TOP, 380, height-36)
        _panel(draw, side, "CURATOR", ui.SECONDARY)
        _circle_avatar(image, draw, avatar_bytes, (209, CONTENT_TOP + 180), 110, frame_bytes=avatar_frame_bytes, badge_bytes=badge_bytes)
        name_font = _display_font(name, 22, True)
        shown_name = _fit_text(draw, name, name_font, 300)
        _text_center_font(draw, 209, CONTENT_TOP + 318, shown_name, name_font, ui.ON_SURFACE)
        _draw_lines(draw, 58, CONTENT_TOP + 356,
                    _wrap(draw, title.upper(), _font(14, True, True), 300, 2), 14, ui.MYTHIC, True, True)
        progress_bar(58, height - 100, 302)
        main = (394, CONTENT_TOP, width-38, height-36)
        if tab == "resources":
            _panel(draw, main, "RESOURCES  /  VAULT", ui.PRIMARY)
            rows = resource_rows
        else:
            _panel(draw, main, "PROGRESSION  /  ARCHIVE", ui.SECONDARY)
            rows = progress_rows
        mw = main[2] - main[0] - 48
        for i, (kind, label, val, color) in enumerate(rows):
            _stat_row(draw, main[0] + 24, main[1] + 58 + i*86, mw, kind, label, val, color,
                      size=30, height=72)
        if tab == "progression":
            progress_bar(main[0] + 24, main[3] - 64, mw)
        return image.convert("RGB")

    # Overview: left resources | portrait ring | right progression, team strip below.
    left, right = (38, CONTENT_TOP, 392, 566), (808, CONTENT_TOP, width-38, 566)
    _panel(draw, left, "RESOURCES", ui.PRIMARY)
    _panel(draw, right, "PROGRESSION", ui.SECONDARY)
    for i, (kind, label, val, color) in enumerate(resource_rows):
        _stat_row(draw, left[0]+18, left[1]+46 + i*56, left[2]-left[0]-36, kind, label, val,
                  color, size=19, height=48, divider=i < len(resource_rows)-1)
    for i, (kind, label, val, color) in enumerate(progress_rows):
        _stat_row(draw, right[0]+18, right[1]+46 + i*56, right[2]-right[0]-36, kind, label, val,
                  color, size=19, height=48, divider=True)
    progress_bar(right[0]+18, right[3]-50, right[2]-right[0]-36)

    _circle_avatar(image, draw, avatar_bytes, (600, CONTENT_TOP + 170), 138, frame_bytes=avatar_frame_bytes, badge_bytes=badge_bytes)
    pill = f"CURATOR  •  LV.{level}"
    pw = int(draw.textlength(pill, font=_font(15, True, True))) + 40
    py = CONTENT_TOP + 336
    draw.rounded_rectangle((600 - pw//2, py, 600 + pw//2, py + 32), radius=16,
                           fill=ui.SURFACE_CARD, outline=ui.PRIMARY, width=1)
    _text_center(draw, 600, py + 6, pill, 15, ui.SECONDARY, True, True)
    _text_center(draw, 600, py + 46, f"{restored:,} RESTORED  •  {achievements:,} ACHIEVEMENTS",
                 MIN_TEXT_PX, ui.ON_MUTED, True, True)

    team_box = (38, 580, width-38, height-36)
    _panel(draw, team_box, "ACTIVE TEAM LINEUP", ui.PRIMARY)
    _text_right(draw, team_box[2]-18, team_box[1]+14, f"{len(team)}/4 DEPLOYED",
                14, ui.SECONDARY, True, True)
    slot_w = (team_box[2] - team_box[0] - 36 - 3*12) // 4
    for i in range(4):
        x = team_box[0] + 18 + i*(slot_w+12)
        y, y1 = team_box[1] + 44, team_box[3] - 14
        member = team[i] if i < len(team) else None
        ui.corner_frame(draw, (x, y, x+slot_w, y1), accent=ui.OUTLINE, fill=ui.SURFACE_CARD, corner=10)
        art_box = (x+8, y+8, x+118, y1-8)
        tx, tw = x+126, slot_w-134
        _text(draw, (tx, y+10), f"SLOT 0{i+1}", MIN_TEXT_PX, ui.ON_SUBTLE, True, True)
        if not member:
            _placeholder(draw, art_box, "EMPTY")
            _draw_lines(draw, tx, y+36, _wrap(draw, "Assign from Team Builder", _font(14), tw, 3),
                        14, ui.ON_MUTED, leading=18)
            continue
        entry = member_entry(member)
        if not _paste_loaded_art(image, image_loader, entry, entry.get("local_image"), art_box):
            _placeholder(draw, art_box, "NO ART")
        ny = _draw_lines(draw, tx, y+32, _wrap(draw, member, _font(NAME_TEXT_PX, True), tw, 3),
                         NAME_TEXT_PX, ui.ON_SURFACE, True, leading=20)
        rarity = str(entry.get("rarity") or "Common")
        _text(draw, (tx, ny+4), _fit_text(draw, str(entry.get("game")).upper(),
              _font(MIN_TEXT_PX, True, True), tw), MIN_TEXT_PX, ui.SECONDARY, True, True)
        _text(draw, (tx, ny+24), _fit_text(draw, rarity.upper(), _font(MIN_TEXT_PX, True, True), tw),
              MIN_TEXT_PX, RARITY.get(rarity, ui.ON_MUTED), True, True)
        arm_lines = _wrap(draw, str(entry.get("armament")), _font(MIN_TEXT_PX), tw, 3)
        _draw_lines(draw, tx, y1 - 10 - len(arm_lines)*17, arm_lines, MIN_TEXT_PX, ui.SECONDARY,
                    leading=17)
    return image.convert("RGB")


def to_png_bytes(image):
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()




def _render_build_phone_page(d: dict, tab: int, art_path: str | None,
                             weapon_mode: bool, eyebrow: str, title: str,
                             subtitle: str, chips):
    """Vertical, phone-first counterpart to the four desktop Build pages."""
    width, height = 1200, 1960
    image = _base(width, height, eyebrow, title, subtitle, chips=chips, phone_mode=True)
    draw = ImageDraw.Draw(image, "RGBA")
    name = str(d.get("name") or "Character")
    game = str(d.get("game_name") or d.get("game") or "UNKNOWN").upper()
    role = str(d.get("role") or "Role pending")
    weapon = d.get("signature") or d.get("primary") or {}
    if not isinstance(weapon, dict):
        weapon = {}
    weapon_name = str(weapon.get("name") or "No verified weapon fit")
    score = weapon.get("score")
    score_label = f"{score}/100" if score is not None else "NOT SCORED"
    focus = d.get("focus") or d.get("stat_priority") or []
    if isinstance(focus, str):
        focus = [focus]
    alternatives = [item for item in (d.get("alternatives") or []) if isinstance(item, dict)]
    bonds = [item for item in (d.get("bonds") or []) if isinstance(item, dict)]
    stats = d.get("substat_priority") or d.get("stat_priority") or []
    if isinstance(stats, str):
        stats = [stats]

    def panel(y, h, heading, accent=ui.PRIMARY):
        box = (38, y, 1162, y+h)
        _panel(draw, box, heading, accent)
        return box[0]+22, box[1]+54, box[2]-box[0]-44

    def body(x, y, w, value, size=18, color=None, max_lines=4, bold=False):
        shown = _catalog_banner_text(value or "Not indexed yet")
        lines = _wrap(draw, shown, _font(size, bold), w, max_lines)
        return _draw_lines(draw, x, y, lines, size, color or ui.ON_MUTED,
                           bold, leading=int(size*1.4))

    def ranked_rows(x, y, w, items, limit=5, row_height=72):
        for i, item in enumerate(items[:limit]):
            yy = y+i*row_height
            _text(draw, (x, yy), f"{i+1:02d}", 16, ui.SECONDARY, True, True)
            _text(draw, (x+44, yy), _fit_text(draw, item.get("name", "Unknown"),
                  _font(18, True), w-180), 18, ui.ON_SURFACE, True)
            _text_right(draw, x+w, yy, f"{item.get('score', '—')}/100", 16, ui.MYTHIC, True, True)
            body(x+44, yy+26, w-54, item.get("reason") or "", 14, ui.ON_MUTED, 2)
            if i < min(limit-1, len(items)-1):
                draw.line((x, yy+row_height-8, x+w, yy+row_height-8),
                          fill=ui.OUTLINE_SUBTLE, width=1)

    if weapon_mode:
        x, y, w = panel(CONTENT_TOP, 420, "BEST COMPATIBLE WEAPON", ui.MYTHIC)
        if not _paste_art(image, art_path, (x, y, x+280, y+330)):
            _placeholder(draw, (x, y, x+280, y+330), "CHARACTER ART")
        tx, tw = x+310, w-310
        body(tx, y+8, tw, weapon_name, 28, ui.ON_SURFACE, 3, True)
        body(tx, y+116, tw, score_label, 24, ui.MYTHIC, 1, True)
        body(tx, y+166, tw, weapon.get("reason") or "No verified compatible candidate.", 17, ui.ON_MUTED, 5)
        _stat_row(draw, tx, y+300, tw, "sword", "WEAPON FAMILY",
                  d.get("weapon_class") or "Unverified", ui.SECONDARY, size=18, height=48)
        x, y, w = panel(610, 500, "RANKED ALTERNATIVES", ui.SECONDARY)
        ranked_rows(x, y, w, ([weapon] if weapon else [])+alternatives, 6, 72)
        x, y, w = panel(1120, 460, "FIT SCORE BREAKDOWN", ui.PRIMARY)
        components = weapon.get("components") or {}
        for i, (key, label) in enumerate((("stat_fit","STATS"),("passive_fit","EFFECT"),
                                          ("condition_uptime","UPTIME"),("role_fit","ROLE"),
                                          ("flexibility","FLEX"))):
            value = components.get(key) if isinstance(components, dict) else None
            _stat_row(draw, x, y+i*70, w, "gem", label,
                      f"{value}/100" if value is not None else "NOT SCORED",
                      ui.SECONDARY, size=19, height=54)
        return image.convert("RGB")

    if tab == 0:
        x, y, w = panel(CONTENT_TOP, 420, "CHARACTER PROFILE", ui.SECONDARY)
        if not _paste_art(image, art_path, (x, y, x+260, y+330)):
            _placeholder(draw, (x, y, x+260, y+330), "CHARACTER ARTWORK")
        tx, tw = x+290, w-290
        body(tx, y+10, tw, name, 29, ui.ON_SURFACE, 2, True)
        body(tx, y+95, tw, f"{game} • {role}", 18, ui.SECONDARY, 2, True)
        body(tx, y+170, tw, f"Weapon family: {d.get('weapon_class') or 'Unverified'}", 17, ui.ON_MUTED, 2)
        x, y, w = panel(610, 380, "RECOMMENDED BUILD", ui.MYTHIC)
        body(x, y, w, weapon_name, 28, ui.ON_SURFACE, 2, True)
        body(x, y+80, w, score_label, 23, ui.MYTHIC, 1, True)
        body(x, y+132, w, weapon.get("reason") or "No verified weapon fit has been curated yet.", 17, ui.ON_MUTED, 4)
        x, y, w = panel(1000, 400, "BUILD SNAPSHOT", ui.PRIMARY)
        _stat_row(draw, x, y, w, "shield", "WEAPON FAMILY",
                  d.get("weapon_class") or "Unverified", ui.SECONDARY, size=20, height=56)
        _stat_row(draw, x, y+68, w, "gem", "GAMEPLAY FOCUS",
                  " • ".join(str(v).replace("_", " ").title() for v in focus[:5]) or "Not indexed",
                  ui.PRIMARY, size=18, height=56)
        body(x, y+160, w, "Equipment → Synergy → Advanced", 16, ui.SECONDARY, 1, True)

    elif tab == 1:
        x, y, w = panel(CONTENT_TOP, 400, "WEAPON RANKING", ui.MYTHIC)
        if not _paste_art(image, art_path, (x, y, x+230, y+300)):
            _placeholder(draw, (x, y, x+230, y+300), "CHARACTER ART")
        tx, tw = x+260, w-260
        body(tx, y+6, tw, weapon_name, 27, ui.ON_SURFACE, 2, True)
        body(tx, y+88, tw, score_label, 23, ui.MYTHIC, 1, True)
        body(tx, y+140, tw, weapon.get("reason") or "No verified weapon fit.", 16, ui.ON_MUTED, 5)
        x, y, w = panel(590, 440, "ALTERNATIVE WEAPONS", ui.SECONDARY)
        ranked_rows(x, y, w, alternatives, 5, 72)
        x, y, w = panel(1040, 850, "EQUIPMENT AFFINITY & STAT PRIORITY", ui.PRIMARY)
        body(x, y, w, d.get("equipment_affinity") or
             "No equipment affinity has been curated yet.", 17, ui.ON_MUTED, 4)
        equipment_sets = d.get("equipment_sets") or []
        if equipment_sets:
            _section_title(draw, x, y+112, "CURATED EQUIPMENT SETS", ui.PRIMARY)
            for i, item in enumerate(equipment_sets[:3]):
                if isinstance(item, dict):
                    label = item.get("name") or item.get("set") or "Equipment set"
                    note = item.get("reason") or item.get("effect") or ""
                else:
                    label, note = str(item), ""
                body(x, y+146+i*56, w, label + (f" — {note}" if note else ""),
                     15, ui.ON_SURFACE, 2, True)
        main_stats = d.get("main_stats") or {}
        if isinstance(main_stats, dict) and main_stats:
            _section_title(draw, x, y+330, "MAIN STAT PRIORITY", ui.PRIMARY)
            for i, (slot, value) in enumerate(list(main_stats.items())[:4]):
                _stat_row(draw, x, y+364+i*48, w, "gem", str(slot), str(value),
                          ui.SECONDARY, size=16, height=42)
        _section_title(draw, x, y+560, "SUBSTAT PRIORITY", ui.PRIMARY)
        for i, value in enumerate(stats[:4]):
            _stat_row(draw, x, y+594+i*42, w, f"gem", f"PRIORITY {i+1}", value,
                      ui.SECONDARY, size=16, height=38)
        catalog_weapons = d.get("catalog_reference_weapons") or []
        if catalog_weapons:
            _section_title(draw, x, y+760, "SOURCE WEAPON REFERENCES", ui.SECONDARY)
            body(x, y+792, w, " • ".join(str(v) for v in catalog_weapons[:4]),
                 14, ui.ON_MUTED, 2)
        if focus:
            body(x, y+844, w, "Focus tags: " + " • ".join(
                str(v).replace("_", " ").title() for v in focus[:5]
            ), 14, ui.ON_MUTED, 2)

    elif tab == 2:
        x, y, w = panel(CONTENT_TOP, 520, "BEST TEAM / SYNERGY LOGIC", ui.CYAN)
        recommended_team = d.get("recommended_team") or []
        if recommended_team:
            _section_title(draw, x, y, "CURATED BEST TEAM", ui.PRIMARY)
            for i, member in enumerate(recommended_team[:4]):
                if isinstance(member, dict):
                    label = member.get("name") or "Unknown member"
                    meta = " • ".join(str(v) for v in (member.get("game"), member.get("role")) if v)
                    note = member.get("reason") or member.get("description") or ""
                else:
                    label, meta, note = str(member), "", ""
                body(x, y+34+i*76, w, f"{i+1}. {label}" + (f" · {meta}" if meta else ""),
                     17, ui.ON_SURFACE, 2, True)
                if note:
                    body(x+28, y+62+i*76, w-28, note, 14, ui.ON_MUTED, 2)
        else:
            synergies = d.get("team_synergy") or []
            if isinstance(synergies, str):
                synergies = [synergies]
            if synergies:
                for i, line in enumerate(synergies[:4]):
                    body(x, y+i*84, w, f"{i+1:02d}  {line}", 18, ui.ON_SURFACE, 3)
            else:
                body(x, y, w, "No character-specific teammate lineup is curated. This panel shows role logic only; teammate names are not invented.",
                     17, ui.ON_MUTED, 5)
        alternative_teams = d.get("alternative_teams") or []
        if alternative_teams:
            _section_title(draw, x, y+360, "ALTERNATIVE TEAMS", ui.SECONDARY)
            for i, team in enumerate(alternative_teams[:3]):
                if isinstance(team, dict):
                    label = team.get("name") or team.get("members") or "Alternative team"
                    note = team.get("reason") or team.get("description") or ""
                else:
                    label, note = str(team), ""
                body(x, y+394+i*38, w, str(label), 15, ui.ON_SURFACE, 1, True)
                if note:
                    body(x+24, y+416+i*38, w-24, note, 13, ui.ON_MUTED, 1)
        x, y, w = panel(720, 760, "ASTRIX CROSS-GAME BONDS", ui.SECONDARY)
        if not bonds:
            body(x, y, w, "No Cross-Game Bond is recorded for this character.", 17, ui.ON_MUTED, 3)
        for i, bond in enumerate(bonds[:5]):
            yy = y+i*132
            body(x, yy, w, bond.get("name") or "ASTRIX BOND", 19, ui.SECONDARY, 1, True)
            body(x, yy+30, w, bond.get("partner") or "Partner not indexed", 17, ui.ON_SURFACE, 2)
            body(x, yy+74, w, bond.get("theme") or bond.get("effect") or
                 "Collection connection", 15, ui.ON_MUTED, 2)

    else:
        x, y, w = panel(CONTENT_TOP, 330, "COMBAT ROTATION", ui.MYTHIC)
        body(x, y, w, d.get("combat_loop") or
             "Combat loop has not been curated yet.", 19, ui.ON_SURFACE, 6)
        x, y, w = panel(530, 280, "SKILL PRIORITY", ui.PRIMARY)
        body(x, y, w, d.get("skill_priority") or
             "Skill priority has not been curated yet.", 18, ui.ON_SURFACE, 5)
        x, y, w = panel(820, 260, "SITUATIONAL / EQUIPMENT NOTES", ui.SECONDARY)
        situations = d.get("situational_recommendations") or []
        if isinstance(situations, str):
            situations = [situations]
        notes = " • ".join(
            str(item.get("recommendation") or item.get("reason") or item.get("name") or "")
            if isinstance(item, dict) else str(item)
            for item in situations[:4]
        )
        body(x, y, w, notes or d.get("equipment_affinity") or
             "No situational or equipment notes have been curated yet.", 16, ui.ON_MUTED, 4)
        x, y, w = panel(1090, 360, "FIT SCORE BREAKDOWN", ui.PRIMARY)
        components = weapon.get("components") or {}
        for i, (key, label) in enumerate((("stat_fit","STATS"),("passive_fit","EFFECT"),
                                          ("condition_uptime","UPTIME"),("role_fit","ROLE"),
                                          ("flexibility","FLEX"))):
            value = components.get(key) if isinstance(components, dict) else None
            _stat_row(draw, x, y+i*58, w, "gem", label,
                      f"{value}/100" if value is not None else "NOT SCORED",
                      ui.SECONDARY, size=17, height=44)
        x, y, w = panel(1460, 420, "BUILD ALTERNATIVES", ui.SECONDARY)
        ranked_rows(x, y, w, alternatives, 5, 72)
    return image.convert("RGB")



# --- Quest and Bond Archive -----------------------------------------------------

@_localized_banner
def render_quest_banner(quests, progress, claimed, quest_date, phone_mode=False,
                        show_details=True, period_label="Daily"):
    """Daily or Weekly Quest cards with claim state and rewards."""
    quests = list(quests or [])
    progress = progress if isinstance(progress, dict) else {}
    claimed = set(claimed or [])
    width, height = 1200, (1300 if phone_mode else 850)
    period_label = "Weekly" if str(period_label).lower() == "weekly" else "Daily"
    image = _base(width, height, f"{period_label.upper()} QUESTS", "ASTRIX QUEST LOG",
                  f"{period_label} objectives • {quest_date} • progress updates as you play",
                  chips=[(f"QUESTS  {len(quests)}", ui.SECONDARY),
                         (f"CLAIMED  {len(claimed)}", ui.SUCCESS)],
                  phone_mode=phone_mode)
    draw = ImageDraw.Draw(image, "RGBA")
    if phone_mode:
        left, card_w, card_h, gap = 38, 1124, 350, 14
        for i, quest in enumerate(quests[:3]):
            x, y = left, CONTENT_TOP+i*(card_h+gap)
            ui.corner_frame(draw, (x,y,x+card_w,y+card_h), accent=ui.PRIMARY, corner=16)
            qid = str(quest.get("id") or "")
            target = max(1, int(quest.get("target", 1) or 1))
            current = min(target, max(0, int(progress.get(qid, 0) or 0)))
            is_claimed = qid in claimed
            ready = current >= target and not is_claimed
            accent = ui.SUCCESS if (ready or is_claimed) else ui.SECONDARY
            _section_title(draw, x+18, y+18, f"{period_label.upper()} QUEST  /  {i+1:02d}", accent)
            _draw_lines(draw, x+22, y+58, _wrap(draw, quest.get("name") or "Quest",
                        _font(28, True), card_w-44, 2), 28, ui.ON_SURFACE, True, leading=34)
            state = "CLAIMED" if is_claimed else ("READY TO CLAIM" if ready else f"IN PROGRESS  {current}/{target}")
            _text(draw, (x+22,y+142), state, 17, accent, True, True)
            bar_x, bar_y, bar_w = x+22, y+176, card_w-44
            draw.rounded_rectangle((bar_x,bar_y,bar_x+bar_w,bar_y+18),radius=9,
                                   fill=ui.SURFACE_SLOT,outline=ui.OUTLINE,width=1)
            fill_w = int(bar_w * current / target)
            if fill_w:
                draw.rounded_rectangle((bar_x,bar_y,bar_x+fill_w,bar_y+18),radius=9,fill=accent)
            if show_details:
                desc = _catalog_banner_text(quest.get("desc") or "")
                _draw_lines(draw, x+22, y+214, _wrap(draw, desc, _font(16), card_w-44, 2),
                            16, ui.ON_MUTED, leading=21)
            reward_y = y+card_h-54
            _text(draw, (x+22,reward_y),
                  f"+{int(quest.get('reward_coins',0) or 0):,} COINS   •   +{int(quest.get('reward_shards',0) or 0):,} SHARDS",
                  16, ui.MYTHIC, True, True)
    else:
        left, gap_x, card_w, card_h = 38, 14, 556, 300
        for i, quest in enumerate(quests[:4]):
            col, row = i%2, i//2
            x, y = left+col*(card_w+gap_x), CONTENT_TOP+row*(card_h+14)
            ui.corner_frame(draw,(x,y,x+card_w,y+card_h),accent=ui.PRIMARY,corner=14)
            qid = str(quest.get("id") or "")
            target = max(1,int(quest.get("target",1) or 1))
            current = min(target,max(0,int(progress.get(qid,0) or 0)))
            is_claimed = qid in claimed
            ready = current >= target and not is_claimed
            accent = ui.SUCCESS if (ready or is_claimed) else ui.SECONDARY
            _section_title(draw,x+16,y+14,f"{period_label.upper()} QUEST  {i+1:02d}",accent)
            _draw_lines(draw,x+18,y+48,_wrap(draw,quest.get("name") or "Quest",
                        _font(20,True),card_w-36,2),20,ui.ON_SURFACE,True,leading=24)
            state = "CLAIMED" if is_claimed else ("READY TO CLAIM" if ready else f"{current}/{target} IN PROGRESS")
            _text(draw,(x+18,y+112),state,14,accent,True,True)
            desc = _catalog_banner_text(quest.get("desc") or "")
            if show_details:
                _draw_lines(draw,x+18,y+142,_wrap(draw,desc,_font(14),card_w-36,3),
                            14,ui.ON_MUTED,leading=18)
            _text(draw,(x+18,y+card_h-34),
                  f"+{int(quest.get('reward_coins',0) or 0):,} COINS  •  +{int(quest.get('reward_shards',0) or 0):,} SHARDS",
                  13,ui.MYTHIC,True,True)
    return image.convert("RGB")


@_localized_banner
def render_bond_archive_banner(entries, page, total_pages, query="", phone_mode=False,
                               selected=None):
    """Render independent desktop split-view and phone portrait Bond experiences."""
    entries = list(entries or [])
    selected = selected if isinstance(selected, dict) else None
    if phone_mode:
        width, height = 1200, 1800
    else:
        width, height = 1200, 850
    title = selected.get("name") if selected else "BOND EXPLORER"
    image = _base(
        width, height, "ASTRIX BOND ARCHIVE", title,
        "Canon factions and ASTRIX cross-world themes • archive lore, not combat bonuses",
        chips=[(f"BONDS  {len(entries)}", ui.SECONDARY),
               (f"PAGE  {page+1}/{max(1,total_pages)}", ui.PRIMARY)] +
              ([(f"SEARCH  {query[:24]}", ui.SUCCESS)] if query else []),
        phone_mode=phone_mode,
    )
    draw = ImageDraw.Draw(image, "RGBA")

    def detail(box, compact=False):
        x1, y1, x2, y2 = box
        w, h = x2-x1, y2-y1
        ui.corner_frame(draw, box, accent=ui.CYAN, corner=18)
        pad = 30 if phone_mode else 22
        section_size = 20 if phone_mode else 15
        name_size = 38 if phone_mode else 29
        body_size = 25 if phone_mode else 17
        _section_title(draw, x1+pad, y1+24,
                       f"BOND DETAIL  /  {str(selected.get('category') or 'ASTRIX BOND').upper()}",
                       ui.SECONDARY, section_size)
        name_lines = _wrap(draw, selected.get("name") or "Unnamed Bond",
                           _font(name_size, True), w-pad*2, 2)
        name_y = _draw_lines(draw, x1+pad, y1+75, name_lines, name_size,
                             ui.ON_SURFACE, True, leading=name_size+8)
        theme_y = max(y1+190, name_y+38)
        _section_title(draw, x1+pad, theme_y, "SHARED THEME", ui.PRIMARY, section_size)
        theme = _catalog_banner_text(selected.get("theme") or "A newly catalogued connection.")
        theme_end = _draw_lines(
            draw, x1+pad, theme_y+42,
            _wrap(draw, theme, _font(body_size), w-pad*2, 5 if phone_mode else 4),
            body_size, ui.ON_MUTED, leading=body_size+10,
        )
        members_y = max(theme_y+210, theme_end+46)
        _section_title(draw, x1+pad, members_y, "BOND MEMBERS", ui.SECONDARY, section_size)
        members = selected.get("members") or []
        if phone_mode:
            cols, gap = 2, 18
            tile_w = (w-pad*2-gap)//cols
            tile_h = 100
            rows = max(1, (len(members)+cols-1)//cols)
            for i, member in enumerate(members[:10]):
                col, row = i % cols, i // cols
                xx = x1+pad+col*(tile_w+gap)
                yy = members_y+54+row*(tile_h+12)
                ui.rounded_card(draw, (xx,yy,xx+tile_w,yy+tile_h), radius=14,
                                fill=ui.SURFACE_CARD, outline=ui.OUTLINE)
                _text(draw, (xx+18,yy+14), str(member.get("game") or "—").upper(),
                      19, ui.SECONDARY, True, True)
                _draw_lines(draw, xx+18, yy+46,
                            _wrap(draw, member.get("name") or "Unknown",
                                  _font(25,True), tile_w-36, 2),
                            25, ui.ON_SURFACE, True, leading=30)
            effect_y = min(y2-180, members_y+54+rows*(tile_h+12)+24)
            if effect_y < members_y+54+rows*(tile_h+12):
                effect_y = y2-180
            effect_size, effect_lines = 22, 3
        else:
            row_h = 54
            max_members = max(1, min(8, (y2-members_y-150)//row_h))
            for i, member in enumerate(members[:max_members]):
                yy = members_y+38+i*row_h
                game = str(member.get("game") or "—").upper()
                name = str(member.get("name") or "Unknown")
                _text(draw, (x1+pad, yy), game, 12, ui.SECONDARY, True, True)
                _text(draw, (x1+pad+62, yy),
                      _fit_text(draw, name, _font(17,True), w-pad*2-70),
                      17, ui.ON_SURFACE, True)
                if i < min(len(members),max_members)-1:
                    draw.line((x1+pad,yy+row_h-7,x2-pad,yy+row_h-7),
                              fill=ui.OUTLINE_SUBTLE,width=1)
            effect_y = max(members_y+70,y2-150)
            effect_size, effect_lines = 15, 3
        _section_title(draw, x1+pad, effect_y, "SUPPORTED ARCHIVE EFFECT",
                       ui.MYTHIC, section_size)
        effect = _catalog_banner_text(
            selected.get("effect") or "No additional archive effect recorded."
        )
        _draw_lines(draw, x1+pad, effect_y+42,
                    _wrap(draw,effect,_font(effect_size),w-pad*2,effect_lines),
                    effect_size,ui.ON_MUTED,leading=effect_size+9)

    if phone_mode:
        if selected:
            # Phone detail is a dedicated portrait screen; the archive list is hidden.
            detail((34, CONTENT_TOP, width-34, height-30))
        else:
            # Phone archive is a single-column, touch-friendly vertical list.
            card_x, card_w, card_h, gap = 34, width-68, 760, 18
            for i, entry in enumerate(entries[:2]):
                x, y = card_x, CONTENT_TOP+i*(card_h+gap)
                accent = ui.MYTHIC if selected and entry.get("name")==selected.get("name") else ui.CYAN
                ui.corner_frame(draw,(x,y,x+card_w,y+card_h),accent=accent,corner=18)
                pad = 30
                _section_title(draw,x+pad,y+24,
                               str(entry.get("category") or "ASTRIX BOND").upper(),
                               ui.SECONDARY,20)
                _draw_lines(draw,x+pad,y+82,
                            _wrap(draw,entry.get("name") or "Unnamed Bond",
                                  _font(38,True),card_w-pad*2,2),
                            38,ui.ON_SURFACE,True,leading=46)
                _section_title(draw,x+pad,y+190,"SHARED THEME",ui.PRIMARY,20)
                theme = _catalog_banner_text(entry.get("theme") or "")
                theme_end = _draw_lines(draw,x+pad,y+232,
                            _wrap(draw,theme,_font(25),card_w-pad*2,3),
                            25,ui.ON_MUTED,leading=34)
                members_y = max(y+360,theme_end+38)
                _section_title(draw,x+pad,members_y,"CONNECTED CHARACTERS",ui.SECONDARY,20)
                members = entry.get("members") or []
                cols, tile_gap = 2, 14
                tile_w = (card_w-pad*2-tile_gap)//cols
                for j, member in enumerate(members[:6]):
                    col,row=j%cols,j//cols
                    xx=x+pad+col*(tile_w+tile_gap)
                    yy=members_y+48+row*112
                    ui.rounded_card(draw,(xx,yy,xx+tile_w,yy+98),radius=14,
                                    fill=ui.SURFACE_CARD,outline=ui.OUTLINE)
                    _text(draw,(xx+16,yy+12),str(member.get("game") or "—").upper(),
                          18,ui.SECONDARY,True,True)
                    _draw_lines(draw,xx+16,yy+42,
                                _wrap(draw,member.get("name") or "Unknown",
                                      _font(24,True),tile_w-32,2),
                                24,ui.ON_SURFACE,True,leading=29)
                effect_y = y+card_h-116
                _section_title(draw,x+pad,effect_y,"ARCHIVE EFFECT",ui.MYTHIC,18)
                _draw_lines(draw,x+pad,effect_y+38,
                            _wrap(draw,_catalog_banner_text(entry.get("effect") or ""),
                                  _font(21),card_w-pad*2,2),
                            21,ui.ON_MUTED,leading=28)
            if not entries:
                _placeholder(draw,(card_x,CONTENT_TOP,width-card_x,height-34),
                             "NO BONDS MATCH THIS SEARCH")
        return image.convert("RGB")

    # Desktop: retain the archive grid and persistent detail panel side by side.
    left_x, card_w, card_h, card_gap = 38, 362, 294, 14
    for i, entry in enumerate(entries[:4]):
        col,row=i%2,i//2
        x=left_x+col*(card_w+24)
        y=CONTENT_TOP+row*(card_h+card_gap)
        is_selected=bool(selected and entry.get("name")==selected.get("name"))
        ui.corner_frame(draw,(x,y,x+card_w,y+card_h),
                        accent=ui.MYTHIC if is_selected else ui.CYAN,corner=14)
        _section_title(draw,x+14,y+13,
                       str(entry.get("category") or "ASTRIX BOND").upper(),
                       ui.MYTHIC if is_selected else ui.SECONDARY)
        _draw_lines(draw,x+16,y+45,
                    _wrap(draw,entry.get("name") or "Unnamed Bond",
                          _font(19,True),card_w-32,2),
                    19,ui.ON_SURFACE,True,leading=24)
        theme=_catalog_banner_text(entry.get("theme") or "")
        _draw_lines(draw,x+16,y+99,_wrap(draw,theme,_font(14),card_w-32,2),
                    14,ui.ON_MUTED,leading=19)
        _section_title(draw,x+16,y+151,"BOND MEMBERS",ui.PRIMARY)
        for j,member in enumerate((entry.get("members") or [])[:4]):
            yy=y+180+j*25
            _text(draw,(x+17,yy),
                  f"{str(member.get('game') or '—').upper()}  /  {_fit_text(draw,member.get('name') or 'Unknown',_font(13,True),card_w-100)}",
                  13,ui.ON_SURFACE,True)
        _text(draw,(x+16,y+card_h-26),
              f"{len(entry.get('members') or [])} MEMBERS  •  {'SELECTED' if is_selected else 'INSPECT BELOW'}",
              11,ui.MYTHIC if is_selected else ui.ON_SUBTLE,True,True)

    detail_box=(804,CONTENT_TOP,1162,height-30)
    if selected:
        detail(detail_box,compact=True)
    else:
        x1,y1,x2,y2=detail_box
        ui.corner_frame(draw,detail_box,accent=ui.OUTLINE,corner=16)
        _section_title(draw,x1+20,y1+22,"BOND DETAIL",ui.SECONDARY)
        _draw_lines(draw,x1+20,y1+76,
                    _wrap(draw,"Select a Bond from the menu below to inspect its members, shared theme and archive effect.",
                          _font(17),x2-x1-40,7),17,ui.ON_MUTED,leading=25)
        _section_title(draw,x1+20,y1+270,"ARCHIVE NOTES",ui.PRIMARY)
        _draw_lines(draw,x1+20,y1+310,
                    _wrap(draw,"Canon Factions represent same-world groups. Cross-World Themes are ASTRIX-original connections, not official crossovers.",
                          _font(15),x2-x1-40,8),15,ui.ON_SUBTLE,leading=22)
    return image.convert("RGB")


# --- Build / Weapon Stitch pages ------------------------------------------------

@_localized_banner
def render_build_page(data: dict, tab: int = 0, art_path: str | None = None,
                      weapon_mode: bool = False, phone_mode: bool = False,
                      build_data_mode: bool = False):
    """Render the four Stitch Build screens with the caller-selected art source and identity."""
    d = data if isinstance(data, dict) else {}
    tab = max(0, min(3, int(tab)))
    name = str(d.get("name") or "Character")
    game = str(d.get("game_name") or d.get("game") or "UNKNOWN").upper()
    role = str(d.get("role") or "Role pending")
    weapon = d.get("signature") or d.get("primary") or {}
    weapon_name = str(weapon.get("name") or "No verified weapon fit") if isinstance(weapon, dict) else "No verified weapon fit"
    score = weapon.get("score") if isinstance(weapon, dict) else None
    score_label = f"{score}/100" if score is not None else "NOT SCORED"
    focus = d.get("focus") or d.get("stat_priority") or []
    if isinstance(focus, str):
        focus = [focus]
    chips = [(game, ui.SECONDARY), (role.upper(), ui.PRIMARY)]
    if weapon_mode:
        eyebrow, title = "WEAPON ARCHIVE", "ARMAMENT RESONANCE"
        subtitle = _banner_text("Compatibility-locked weapon ranking • ASTRIX design score")
        chips.append((_banner_text(str(d.get("weapon_class") or "FAMILY UNVERIFIED").upper()), ui.SUCCESS))
        if score is not None:
            chips.append((f"{_banner_text('TOP FIT')}  {score_label}", ui.MYTHIC))
    else:
        title = name.upper()
        if build_data_mode:
            eyebrow = "GAME BUILD DATA"
            subtitle = "Uploaded per-game artwork • source-specific build references"
        else:
            eyebrow = ("BUILD OVERVIEW", "BUILD EQUIPMENT", "BUILD SYNERGY", "BUILD ADVANCED")[tab]
            subtitle = ("Museum Build Archive • ASTRIX Multiverse Museum" if tab == 0 else
                        "Weapon compatibility • equipment affinity • stat priorities" if tab == 1 else
                        "Team role blueprint • synergy • cross-game bonds" if tab == 2 else
                        "Combat loop • skill order • scoring methodology")
        chips.append((f"{_banner_text('PAGE')}  0{tab+1}/04", ui.SECONDARY))
    if phone_mode:
        return _render_build_phone_page(d, tab, art_path, weapon_mode, eyebrow, title, subtitle, chips)

    image = _base(1200, 850, eyebrow, title, subtitle, chips=chips)
    draw = ImageDraw.Draw(image, "RGBA")
    top, bottom = CONTENT_TOP, 814

    def panel(box, heading, accent=ui.PRIMARY):
        _panel(draw, box, heading, accent)
        return box[0] + 22, box[1] + 54, box[2] - box[0] - 44

    def catalog_text(value):
        """Translate generated build prose and offline catalog descriptions."""
        locale = _BANNER_LOCALE.get()
        source = str(value or "")
        translated = translate_catalog_description(locale, source)
        return build_catalog_text(locale, translated or source)

    def body(x, y, width, value, size=17, color=None, max_lines=5, bold=False):
        shown = _banner_text(value or "Not indexed yet")
        lines = _wrap(draw, shown, _font(size, bold), width, max_lines)
        return _draw_lines(draw, x, y, lines, size, color or ui.ON_MUTED, bold, leading=int(size*1.42))

    if weapon_mode:
        # Dedicated weapon archive: signature/primary hero + ranked alternatives + score breakdown.
        hero = (38, top, 1162, 365)
        x, y, w = panel(hero, "BEST COMPATIBLE WEAPON", ui.MYTHIC)
        art_box = (x, y+4, x+235, hero[3]-22)
        if not _paste_art(image, art_path, art_box):
            _placeholder(draw, art_box, "CHARACTER ART")
        tx, tw = x+260, w-(x+260)
        body(tx, y+4, tw, weapon_name, 28, ui.ON_SURFACE, 2, True)
        body(tx, y+88, tw, f"{score_label}  •  {str(weapon.get('tier') or 'ASTRIX FIT').upper() if isinstance(weapon, dict) else 'UNRANKED'}", 22, ui.MYTHIC, 1, True)
        body(tx, y+132, tw, catalog_text(weapon.get("reason", "Weapon family or candidate has not been verified.")) if isinstance(weapon, dict) else "No compatible candidate is indexed.", 17, ui.ON_MUTED, 4)
        _stat_row(draw, tx, y+236, tw, "sword", "WEAPON FAMILY", d.get("weapon_class") or "Unverified", ui.SECONDARY, size=19, height=42)
        left = (38, 390, 716, 814)
        right = (738, 390, 1162, 814)
        x, y, w = panel(left, "RANKED ALTERNATIVES", ui.SECONDARY)
        alternatives = d.get("alternatives") or []
        ranked = [weapon] if isinstance(weapon, dict) and weapon else []
        ranked += [a for a in alternatives if isinstance(a, dict)]
        if not ranked:
            body(x, y, w, "No verified compatible weapon candidates are available.", 17, max_lines=5)
        for i, item in enumerate(ranked[:6]):
            yy = y+i*54
            _text(draw, (x, yy), f"{i+1:02d}", 15, ui.SECONDARY, True, True)
            _text(draw, (x+42, yy), _fit_text(draw, item.get("name","Unknown"), _font(17,True), w-150), 17, ui.ON_SURFACE, True)
            _text_right(draw, x+w, yy, f"{item.get('score','—')}/100", 16, ui.MYTHIC, True, True)
            reason = str(item.get("reason") or "")
            if reason:
                body(x+42, yy+23, w-50, catalog_text(reason), 13, ui.ON_SUBTLE, 1)
            if i < min(5,len(ranked)-1):
                draw.line((x, yy+48, x+w, yy+48), fill=ui.OUTLINE_SUBTLE, width=1)
        x, y, w = panel(right, "FIT SCORE BREAKDOWN", ui.PRIMARY)
        components = weapon.get("components", {}) if isinstance(weapon, dict) else {}
        for i,(key,label) in enumerate((("stat_fit","STATS"),("passive_fit","EFFECT"),("condition_uptime","UPTIME"),("role_fit","ROLE"),("flexibility","FLEX"))):
            val = components.get(key) if isinstance(components,dict) else None
            _stat_row(draw,x,y+i*62,w,"gem",label, f"{val}/100" if val is not None else "NOT SCORED", ui.SECONDARY, size=18,height=48)
        return image.convert("RGB")

    if tab == 0:
        # Stitch overview: portrait-led identity + build snapshot + clear navigation.
        portrait = (38, top, 430, bottom)
        x,y,w = panel(portrait, "CHARACTER PROFILE", ui.SECONDARY)
        art_box=(x,y+2,portrait[2]-18,bottom-76)
        if not _paste_art(image, art_path, art_box):
            _placeholder(draw, art_box, "CHARACTER ARTWORK")
        _text_center(draw,(portrait[0]+portrait[2])//2,bottom-56,role.upper(),15,ui.SECONDARY,True,True)
        right=(450,top,1162,520)
        x,y,w=panel(right,"RECOMMENDED BUILD",ui.MYTHIC)
        body(x,y,w,name,25,ui.ON_SURFACE,1,True)
        body(x,y+48,w,f"{game}  •  {role}",16,ui.SECONDARY,1,True)
        body(x,y+92,w,weapon_name,21,ui.ON_SURFACE,2,True)
        body(x,y+150,w,catalog_text(weapon.get("reason","A verified weapon fit is not available yet.")) if isinstance(weapon,dict) else "No verified weapon fit.",16,ui.ON_MUTED,3)
        _stat_row(draw,x,y+244,w,"star","WEAPON FIT",score_label,ui.MYTHIC,size=21,height=48)
        snap=(450,540,1162,814)
        x,y,w=panel(snap,"BUILD SNAPSHOT",ui.PRIMARY)
        focus_text="  •  ".join(str(v).replace("_"," ").title() for v in focus[:4]) if focus else "Not indexed"
        _stat_row(draw,x,y,w,"shield","WEAPON FAMILY",d.get("weapon_class") or "Unverified",ui.SECONDARY,size=17,height=42)
        _stat_row(draw,x,y+48,w,"gem","GAMEPLAY FOCUS",focus_text,ui.PRIMARY,size=16,height=42)
        body(x,y+112,w,"EQUIPMENT  →  SYNERGY  →  ADVANCED",14,ui.SECONDARY,1,True)
    elif tab == 1:
        left=(38,top,570,814); right=(590,top,1162,814)
        x,y,w=panel(left,"WEAPON RANKING",ui.MYTHIC)
        if not _paste_art(image,art_path,(x,y+4,x+150,top+300)):
            _placeholder(draw,(x,y+4,x+150,top+300),"CHARACTER ART")
        tx=x+174; tw=w-174
        body(tx,y+4,tw,weapon_name,22,ui.ON_SURFACE,3,True)
        body(tx,y+86,tw,score_label,25,ui.MYTHIC,1,True)
        body(tx,y+132,tw,catalog_text(weapon.get("reason","No verified weapon-fit rationale.")) if isinstance(weapon,dict) else "No verified weapon fit.",15,ui.ON_MUTED,5)
        alternatives=d.get("alternatives") or []
        yy=top+330
        _section_title(draw,x,yy,"ALTERNATIVE WEAPONS",ui.SECONDARY)
        for i,item in enumerate([a for a in alternatives if isinstance(a,dict)][:5]):
            ry=yy+30+i*58
            _text(draw,(x,ry),f"0{i+1}",14,ui.SECONDARY,True,True)
            _text(draw,(x+38,ry),_fit_text(draw,item.get("name","Unknown"),_font(16,True),w-150),16,ui.ON_SURFACE,True)
            _text_right(draw,x+w,ry,f"{item.get('score','—')}/100",15,ui.MYTHIC,True,True)
            body(x+38,ry+22,w-40,catalog_text(item.get("reason","")),13,ui.ON_SUBTLE,1)
        x,y,w=panel(right,"EQUIPMENT AFFINITY & STAT PRIORITY",ui.SECONDARY)
        body(x,y,w,catalog_text(d.get("equipment_affinity","No equipment affinity has been curated yet.")),15,ui.ON_MUTED,3)
        cursor=y+78
        equipment_sets=d.get("equipment_sets") or []
        catalog_sets=d.get("catalog_reference_equipment_sets") or []
        shown_sets=[]
        for item in list(equipment_sets)+list(catalog_sets):
            label=(item.get("name") or item.get("set") or "") if isinstance(item,dict) else str(item)
            if label and label not in shown_sets:
                shown_sets.append(label)
        if shown_sets:
            _section_title(draw,x,cursor,"CURATED / CATALOG EQUIPMENT SETS",ui.PRIMARY)
            cursor+=30
            for index,label in enumerate(shown_sets[:3]):
                body(x+4,cursor+index*36,w-8,f"{index+1}. {label}",15,ui.ON_SURFACE,2,True)
            cursor+=min(3,len(shown_sets))*38+8
        main_stats=d.get("main_stats") or {}
        if isinstance(main_stats,dict) and main_stats:
            _section_title(draw,x,cursor,"MAIN STAT PRIORITY",ui.PRIMARY)
            cursor+=28
            for index,(slot,value) in enumerate(list(main_stats.items())[:3]):
                _stat_row(draw,x,cursor+index*40,w,"gem",str(slot),str(value),ui.SECONDARY,size=15,height=36)
            cursor+=min(3,len(main_stats))*40+8
        stats=d.get("substat_priority") or d.get("stat_priority") or []
        if isinstance(stats,str): stats=[stats]
        if stats:
            _section_title(draw,x,cursor,"SUBSTAT / STAT PRIORITY",ui.PRIMARY)
            cursor+=28
            for index,value in enumerate(stats[:4]):
                _stat_row(draw,x,cursor+index*34,w,"gem",f"{_banner_text('PRIORITY')} {index+1}",value,ui.SECONDARY,size=14,height=32)
            cursor+=min(4,len(stats))*34+6
        catalog_weapons=d.get("catalog_reference_weapons") or []
        if catalog_weapons and cursor < 690:
            _section_title(draw,x,cursor,"SOURCE WEAPON REFERENCES",ui.SECONDARY)
            body(x,cursor+28,w," • ".join(str(v) for v in catalog_weapons[:4]),13,ui.ON_MUTED,2)
    elif tab == 2:
        left=(38,top,770,814); right=(790,top,1162,814)
        x,y,w=panel(left,"TEAM SYNERGY BLUEPRINT",ui.CYAN)
        _text(draw,(x,y),"01  CORE CHARACTER",15,ui.SECONDARY,True,True)
        body(x+26,y+30,w-26,name,22,ui.ON_SURFACE,1,True)
        cursor=y+82
        recommended_team=d.get("recommended_team") or []
        if recommended_team:
            _section_title(draw,x,cursor,"CURATED RECOMMENDED TEAM",ui.PRIMARY)
            cursor+=28
            for index,member in enumerate(recommended_team[:4]):
                label=(member.get("name") or "Unknown member") if isinstance(member,dict) else str(member)
                body(x+6,cursor,w-12,f"{index+1}. {label}",16,ui.ON_SURFACE,1,True)
                cursor+=38
        synergies=d.get("team_synergy") or []
        if isinstance(synergies,str): synergies=[synergies]
        if synergies and cursor < 590:
            _section_title(draw,x,cursor,"ASTRIX SYNERGY LOGIC",ui.PRIMARY)
            cursor+=26
            for i,line in enumerate(synergies[:2]):
                body(x+8,cursor+i*48,w-16,f"0{i+1}  {catalog_text(line)}",14,ui.ON_MUTED,2)
            cursor+=min(2,len(synergies))*48+6
        elif not recommended_team:
            body(x+8,cursor,w-16,"No character-specific team pairing has been curated. This panel shows role logic only; it does not invent teammate names.",15,ui.ON_MUTED,4)
        alternative_teams=d.get("alternative_teams") or []
        if alternative_teams and cursor < 620:
            _section_title(draw,x,cursor,"ALTERNATIVE TEAMS",ui.SECONDARY)
            cursor+=24
            for index,team in enumerate(alternative_teams[:2]):
                label=(team.get("name") or team.get("members") or "Alternative team") if isinstance(team,dict) else str(team)
                body(x+6,cursor+index*30,w-12,f"{index+1}. {label}",13,ui.ON_SURFACE,1,True)
            cursor+=min(2,len(alternative_teams))*30
        if cursor < 700:
            _section_title(draw,x,cursor,"ROLE",ui.SECONDARY)
            body(x+8,cursor+28,w-16,role,18,ui.ON_SURFACE,1,True)
        x,y,w=panel(right,"CROSS-GAME BONDS",ui.CYAN)
        bonds=[b for b in (d.get("bonds") or []) if isinstance(b,dict)]
        if not bonds:
            body(x,y,w,_banner_text("No Cross-Game Bond is recorded for this character."),16,ui.ON_MUTED,5)
        for i,b in enumerate(bonds[:5]):
            yy=y+i*125
            body(x,yy,w,b.get("name","ASTRIX BOND"),17,ui.SECONDARY,1,True)
            body(x,yy+28,w,b.get("partner") or catalog_text(b.get("description")) or "Partner not indexed",16,ui.ON_SURFACE,2)
            body(x,yy+70,w,catalog_text(b.get("theme") or b.get("effect") or "Collection / lore connection"),13,ui.ON_SUBTLE,2)
    else:
        left=(38,top,770,814); right=(790,top,1162,814)
        x,y,w=panel(left,"COMBAT LOOP & SKILL PRIORITY",ui.MYTHIC)
        body(x,y,w,_banner_text("ROTATION / COMBAT LOOP"),14,ui.SECONDARY,1,True)
        body(x,y+34,w,catalog_text(d.get("combat_loop","Combat loop has not been curated yet.")),19,ui.ON_SURFACE,5,True)
        _section_title(draw,x,y+190,"SKILL PRIORITY",ui.PRIMARY)
        body(x,y+226,w,catalog_text(d.get("skill_priority","Skill priority has not been curated yet.")),18,ui.ON_SURFACE,4)
        _section_title(draw,x,y+380,"EQUIPMENT AFFINITY",ui.SECONDARY)
        body(x,y+416,w,catalog_text(d.get("equipment_affinity","No equipment affinity has been curated yet.")),16,ui.ON_MUTED,5)
        x,y,w=panel(right,"WEAPON FIT METHODOLOGY",ui.PRIMARY)
        components=weapon.get("components",{}) if isinstance(weapon,dict) else {}
        for i,(key,label) in enumerate((("stat_fit","STATS"),("passive_fit","EFFECT"),("condition_uptime","UPTIME"),("role_fit","ROLE"),("flexibility","FLEX"))):
            val=components.get(key) if isinstance(components,dict) else None
            _stat_row(draw,x,y+i*66,w,"gem",label,f"{val}/100" if val is not None else "NOT SCORED",ui.SECONDARY,size=18,height=50)
        body(x,y+355,w,_banner_text("ASTRIX design score only. It is not a source-game damage or DPS simulation."),14,ui.ON_SUBTLE,3)
    return image.convert("RGB")


def _wrap_preserving_lines(draw, value, font, max_width: int, max_lines: int) -> list[str]:
    """Wrap each supplied row independently so grids and scanner tables stay legible."""
    raw = _banner_text(value)
    paragraphs = raw.splitlines() or [raw]
    lines: list[str] = []
    truncated = False
    for index, paragraph in enumerate(paragraphs):
        if not paragraph.strip():
            if lines and len(lines) < max_lines:
                lines.append("")
            continue
        remaining = max_lines - len(lines)
        if remaining <= 0:
            truncated = True
            break
        wrapped = _wrap(draw, paragraph, font, max_width, remaining)
        lines.extend(wrapped)
        if len(wrapped) >= remaining and index < len(paragraphs) - 1:
            truncated = True
            break
    if truncated and lines:
        last = lines[-1]
        while last and draw.textlength(last + "…", font=font) > max_width:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return lines[:max_lines]

def _wrap_complete(draw, value, font, max_width: int) -> list[str]:
    """Wrap all content without dropping words or adding an ellipsis."""
    raw = _banner_text(value)
    if any(ord(char) > 127 for char in raw):
        try:
            font_name = font.getname()[1]
        except Exception:
            font_name = ""
        font = _display_font(raw, getattr(font, "size", NAME_TEXT_PX), "Bold" in font_name)
    result = []
    for paragraph in (raw.splitlines() or [raw]):
        if not paragraph.strip():
            result.append("")
            continue
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if draw.textlength(candidate, font=font) <= max_width:
                line = candidate
                continue
            if line:
                result.append(line)
                line = ""
            # Split only an individually over-wide token, never discard its tail.
            token = ""
            for char in word:
                candidate = token + char
                if token and draw.textlength(candidate, font=font) > max_width:
                    result.append(token)
                    token = char
                else:
                    token = candidate
            line = token
        if line:
            result.append(line)
    return result or [""]


def _fit_wrapped_block(draw, value, max_width: int, max_height: int,
                       start_size: int, *, bold: bool = False,
                       min_size: int = 11) -> tuple[list[str], int, int]:
    """Choose a readable font size that keeps every wrapped line inside a box."""
    size = max(min_size, int(start_size))
    while True:
        font = _font(size, bold)
        lines = _wrap_complete(draw, value, font, max_width)
        leading = max(size + 3, int(size * 1.34))
        if len(lines) * leading <= max_height or size <= min_size:
            return lines, size, leading
        size -= 1


@_localized_banner
def render_activity_banner(game: str, difficulty: str = "MEDIUM",
                           mode: str = "SCORE RUN", title: str = "",
                           subtitle: str = "", prompt: str = "",
                           detail: str = "", metrics=None,
                           phone_mode: bool = False, _locale: str | None = None):
    """Render the Discord-native adaptation of the matching ASTRIX Stitch screen.

    The paired desktop/phone HTML files under ASTRIX_STITCH_UI/arcade are
    the source specifications. Discord uses native buttons/selects for actions
    and this renderer for the corresponding visual screen.
    """
    import re

    raw_key = str(game or "hub").lower()
    is_intro = raw_key.startswith("intro_")
    is_results = raw_key.startswith("results_")
    result_game_key = raw_key.removeprefix("results_") if is_results else ""
    game_key = "results" if is_results else raw_key.removeprefix("intro_")
    game_titles = {
        "memory": "Astral Paradox",
        "cipher": "Astral Cipher",
        "expedition": "Geode: Fracture Protocol",
        "raid": "Astral Raid",
    }
    game_descriptions = {
        "memory": "PARADOX · TEMPORAL LOGIC",
        "cipher": "CIPHER · MULTI-LAYER ANALYSIS",
        "expedition": "FRACTURE · CRYSTAL ENGINEERING",
        "raid": "RAID · MULTI-PHASE COMBAT",
    }
    accents = {
        "memory": ui.PRIMARY, "cipher": ui.SECONDARY,
        "expedition": ui.SECONDARY, "raid": ui.PRIMARY,
        "hub": ui.PRIMARY, "difficulty": ui.SECONDARY,
        "results": ui.SUCCESS, "statistics": ui.SECONDARY,
    }
    accent = accents.get(game_key, ui.PRIMARY)
    # Match the Stitch artboards: ~436px phone content (460px canvas)
    # and a wide 1200x770 desktop banner.
    width, height = (460, 960) if phone_mode else (1200, 770)
    # Phone banners must grow with the actual prompt instead of shrinking text
    # into an unreadable block or silently appending an ellipsis. Keep a stable
    # 460px width, measure every wrapped line, and allocate the required height.
    phone_prompt_panel_h = 470
    phone_detail_panel_h = 260
    phone_intro_first_h = 360
    phone_results_first_h = 330
    if phone_mode and game_key not in {"hub", "difficulty", "statistics"}:
        measure_image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        measure_draw = ImageDraw.Draw(measure_image)
        measure_margin = 30
        measure_text_width = width - measure_margin * 2 - 36
        if is_intro:
            first_lines = _wrap_preserving_lines(
                measure_draw, prompt, _font(15, True), measure_text_width, 10000
            )
            detail_lines_measure = _wrap_preserving_lines(
                measure_draw, detail, _font(15), measure_text_width, 10000
            )
            phone_intro_first_h = max(360, 220 + len(first_lines) * 21 + 28)
            phone_detail_panel_h = max(260, 50 + len(detail_lines_measure) * 21 + 28)
            height = max(960, 202 + phone_intro_first_h + 14 + phone_detail_panel_h + 30)
        elif game_key == "results":
            first_lines = _wrap_preserving_lines(
                measure_draw, prompt, _font(15, True), measure_text_width, 10000
            )
            detail_lines_measure = _wrap_preserving_lines(
                measure_draw, detail, _font(18), measure_text_width, 10000
            )
            phone_results_first_h = max(330, 190 + len(first_lines) * 21 + 28)
            phone_detail_panel_h = max(260, 50 + len(detail_lines_measure) * 25 + 28)
            height = max(960, 202 + phone_results_first_h + 14 + phone_detail_panel_h + 30)
        else:
            prompt_lines_measure = _wrap_preserving_lines(
                measure_draw, prompt, _font(15, True), measure_text_width, 10000
            )
            detail_lines_measure = _wrap_preserving_lines(
                measure_draw, detail, _font(18), measure_text_width, 10000
            )
            phone_prompt_panel_h = max(470, 170 + len(prompt_lines_measure) * 21 + 28)
            phone_detail_panel_h = max(260, 50 + len(detail_lines_measure) * 25 + 28)
            height = max(960, 202 + phone_prompt_panel_h + 14 + phone_detail_panel_h + 30)
    if not phone_mode and game_key not in {"hub", "difficulty", "statistics"}:
        # Keep the normal PC artboard at 1200x770, but grow it vertically when
        # a generated briefing, prompt, or result cannot fit at readable sizes.
        measure_image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        measure_draw = ImageDraw.Draw(measure_image)
        measure_margin, measure_gap, measure_top = 38, 18, 178
        measure_inner_w = width - measure_margin * 2
        if is_intro:
            left_w = int((measure_inner_w - measure_gap) * .58)
            first_lines = _wrap_preserving_lines(
                measure_draw, prompt, _font(18, True), left_w - 36, 10000
            )
            second_w = measure_inner_w - left_w - measure_gap
            second_lines = _wrap_preserving_lines(
                measure_draw, detail, _font(17), second_w - 36, 10000
            )
            first_h = max(558, 268 + len(first_lines) * 25 + 24)
            second_h = max(558, 50 + len(second_lines) * 23 + 24)
            height = max(770, measure_top + max(first_h, second_h) + 34)
        elif game_key == "results":
            left_w = int((measure_inner_w - measure_gap) * .52)
            first_lines = _wrap_preserving_lines(
                measure_draw, prompt, _font(17, True), left_w - 36, 10000
            )
            second_w = measure_inner_w - left_w - measure_gap
            second_lines = _wrap_preserving_lines(
                measure_draw, detail, _font(17), second_w - 36, 10000
            )
            first_h = max(558, 238 + len(first_lines) * 24 + 24)
            second_h = max(558, 50 + len(second_lines) * 23 + 24)
            height = max(770, measure_top + max(first_h, second_h) + 34)
        else:
            left_w = int((measure_inner_w - measure_gap) * .57)
            # Measure at the smallest permitted PC font so the later fitted
            # block can never need more vertical space than this canvas reserves.
            prompt_lines_measure = _wrap_preserving_lines(
                measure_draw, prompt, _font(12, True), left_w - 36, 10000
            )
            second_w = measure_inner_w - left_w - measure_gap
            detail_lines_measure = _wrap_preserving_lines(
                measure_draw, detail, _font(12), second_w - 36, 10000
            )
            prompt_h = max(558, 170 + len(prompt_lines_measure) * 16 + 16)
            detail_h = max(558, 50 + len(detail_lines_measure) * 23 + 24)
            height = max(770, measure_top + max(prompt_h, detail_h) + 34)
    metric_values = [str(x) for x in (metrics or []) if str(x).strip()]
    chip_labels = [str(mode).upper()]
    if difficulty and str(difficulty).upper() not in {"ALL", "SELECT", "BRIEFING"}:
        chip_labels.append(str(difficulty).upper())
    chip_labels.extend(metric_values)
    chip_colors = [accent, ui.SECONDARY, ui.ON_MUTED, ui.ON_MUTED]
    chips = [(label, chip_colors[index % len(chip_colors)])
             for index, label in enumerate(chip_labels[:4])]
    locale = _locale or _BANNER_LOCALE.get() or "en"
    activity_copy = {
        "vi": {
            "ACTIVITIES HUB": "SẢNH TRÒ CHƠI",
            "SELECT DIFFICULTY": "CHỌN ĐỘ KHÓ",
            "PLAYER STATISTICS": "THỐNG KÊ NGƯỜI CHƠI",
            "CHALLENGE RESULTS": "KẾT QUẢ THỬ THÁCH",
            "GAME BRIEFING": "GIỚI THIỆU TRÒ CHƠI",
            "TOTAL AP": "AP HÔM NAY",
            "DAILY ATTEMPTS": "LƯỢT NHẬN ĐIỂM CÒN LẠI",
            "SELECT GAME · THEN CHOOSE DIFFICULTY": "CHỌN GAME · SAU ĐÓ CHỌN ĐỘ KHÓ",
            "SELECT THIS DIFFICULTY": "CHỌN ĐỘ KHÓ NÀY",
            "MISSION BRIEFING": "TÓM TẮT NHIỆM VỤ",
            "RULES / REWARD INTELLIGENCE": "LUẬT CHƠI / PHẦN THƯỞNG",
            "LIFETIME AP": "TỔNG AP TÍCH LŨY",
            "SPENDABLE AP": "AP CÓ THỂ TIÊU",
            "GAME RECORDS": "HỒ SƠ TRÒ CHƠI",
            "PER-GAME RECORDS": "THÀNH TÍCH TỪNG GAME",
            "RUN RESULT": "KẾT QUẢ LƯỢT CHƠI",
            "REWARD / SESSION SUMMARY": "PHẦN THƯỞNG / TỔNG KẾT",
            "CONSTELLATION SEQUENCE": "CHUỖI CHÒM SAO",
            "RECALL / MATCHING LOGIC": "GHI NHỚ / QUY LUẬT GHÉP",
            "ENCRYPTED TRANSMISSION": "TÍN HIỆU MÃ HÓA",
            "DECRYPTION INTELLIGENCE": "DỮ LIỆU GIẢI MÃ",
            "GEODE SCANNER READOUT": "KẾT QUẢ QUÉT GEODE",
            "SECTOR ANALYSIS": "PHÂN TÍCH KHU VỰC",
            "TACTICAL ENCOUNTER": "GIAO TRANH CHIẾN THUẬT",
            "WARDEN INTELLIGENCE": "DỮ LIỆU HỘ VỆ",
            "THREE-TURN TACTICAL RUN": "TRẬN ĐẤU CHIẾN THUẬT 3 LƯỢT",
            "SCANNER ACTIVE · FOUR SECTORS": "MÁY QUÉT ĐANG HOẠT ĐỘNG · 4 KHU VỰC",
            "ARCHIVE ENCRYPTION ACTIVE": "MÃ HÓA LƯU TRỮ ĐANG HOẠT ĐỘNG",
            "MEMORY SEQUENCE ACTIVE": "CHUỖI GHI NHỚ ĐANG HOẠT ĐỘNG",
            "PARADOX · TEMPORAL LOGIC": "NGHỊCH LÝ · LOGIC THỜI GIAN",
            "CIPHER · MULTI-LAYER ANALYSIS": "MẬT MÃ · GIẢI MÃ NHIỀU LỚP",
            "FRACTURE · CRYSTAL ENGINEERING": "FRACTURE · KỸ THUẬT TINH THỂ",
            "RAID · MULTI-PHASE COMBAT": "ĐỘT KÍCH · CHIẾN ĐẤU NHIỀU PHA",
        },
        "ja": {
            "ACTIVITIES HUB": "アクティビティハブ",
            "SELECT DIFFICULTY": "難易度選択",
            "PLAYER STATISTICS": "プレイヤー統計",
            "CHALLENGE RESULTS": "チャレンジ結果",
            "GAME BRIEFING": "ゲーム説明",
            "TOTAL AP": "本日のAP",
            "DAILY ATTEMPTS": "残りスコア挑戦",
            "SELECT GAME · THEN CHOOSE DIFFICULTY": "ゲームを選択 · 難易度を選択",
            "SELECT THIS DIFFICULTY": "この難易度を選択",
            "MISSION BRIEFING": "ミッション概要",
            "RULES / REWARD INTELLIGENCE": "ルール / 報酬情報",
            "LIFETIME AP": "累計AP",
            "SPENDABLE AP": "使用可能AP",
            "GAME RECORDS": "ゲーム記録",
            "PER-GAME RECORDS": "ゲーム別記録",
            "RUN RESULT": "プレイ結果",
            "REWARD / SESSION SUMMARY": "報酬 / セッション概要",
            "CONSTELLATION SEQUENCE": "星座シーケンス",
            "RECALL / MATCHING LOGIC": "記憶 / パターン照合",
            "ENCRYPTED TRANSMISSION": "暗号化通信",
            "DECRYPTION INTELLIGENCE": "解読情報",
            "GEODE SCANNER READOUT": "ジオードスキャン結果",
            "SECTOR ANALYSIS": "セクター分析",
            "TACTICAL ENCOUNTER": "戦術戦闘",
            "WARDEN INTELLIGENCE": "守護者情報",
            "THREE-TURN TACTICAL RUN": "3ターン戦術戦",
            "SCANNER ACTIVE · FOUR SECTORS": "スキャナー稼働中 · 4セクター",
            "ARCHIVE ENCRYPTION ACTIVE": "アーカイブ暗号化中",
            "MEMORY SEQUENCE ACTIVE": "記憶シーケンス稼働中",
            "PARADOX · TEMPORAL LOGIC": "パラドックス · 時間論理",
            "CIPHER · MULTI-LAYER ANALYSIS": "暗号 · 多層解析",
            "FRACTURE · CRYSTAL ENGINEERING": "フラクチャー · 結晶工学",
            "RAID · MULTI-PHASE COMBAT": "レイド · 複数フェーズ戦闘",
        },
        "zh-CN": {
            "ACTIVITIES HUB": "活动大厅",
            "SELECT DIFFICULTY": "选择难度",
            "PLAYER STATISTICS": "玩家统计",
            "CHALLENGE RESULTS": "挑战结果",
            "GAME BRIEFING": "游戏介绍",
            "TOTAL AP": "今日 AP",
            "DAILY ATTEMPTS": "剩余计分次数",
            "SELECT GAME · THEN CHOOSE DIFFICULTY": "选择游戏 · 再选择难度",
            "SELECT THIS DIFFICULTY": "选择此难度",
            "MISSION BRIEFING": "任务简报",
            "RULES / REWARD INTELLIGENCE": "规则 / 奖励信息",
            "LIFETIME AP": "累计 AP",
            "SPENDABLE AP": "可消费 AP",
            "GAME RECORDS": "游戏记录",
            "PER-GAME RECORDS": "单项游戏记录",
            "RUN RESULT": "本局结果",
            "REWARD / SESSION SUMMARY": "奖励 / 本局总结",
            "CONSTELLATION SEQUENCE": "星座序列",
            "RECALL / MATCHING LOGIC": "记忆 / 图案匹配",
            "ENCRYPTED TRANSMISSION": "加密传输",
            "DECRYPTION INTELLIGENCE": "解密情报",
            "GEODE SCANNER READOUT": "晶石扫描读数",
            "SECTOR ANALYSIS": "区域分析",
            "TACTICAL ENCOUNTER": "战术遭遇",
            "WARDEN INTELLIGENCE": "守卫情报",
            "THREE-TURN TACTICAL RUN": "三回合战术挑战",
            "SCANNER ACTIVE · FOUR SECTORS": "扫描器运行中 · 四个区域",
            "ARCHIVE ENCRYPTION ACTIVE": "档案加密已启动",
            "MEMORY SEQUENCE ACTIVE": "记忆序列已启动",
            "PARADOX · TEMPORAL LOGIC": "悖论 · 时间逻辑",
            "CIPHER · MULTI-LAYER ANALYSIS": "密码 · 多层分析",
            "FRACTURE · CRYSTAL ENGINEERING": "裂隙协议 · 晶体工程",
            "RAID · MULTI-PHASE COMBAT": "突袭 · 多阶段战斗",
        },
        "hi": {
            "ACTIVITIES HUB": "गतिविधि केंद्र",
            "SELECT DIFFICULTY": "कठिनाई चुनें",
            "PLAYER STATISTICS": "खिलाड़ी आँकड़े",
            "CHALLENGE RESULTS": "चुनौती परिणाम",
            "GAME BRIEFING": "गेम परिचय",
            "TOTAL AP": "आज के AP",
            "DAILY ATTEMPTS": "शेष स्कोर प्रयास",
            "SELECT GAME · THEN CHOOSE DIFFICULTY": "गेम चुनें · फिर कठिनाई चुनें",
            "SELECT THIS DIFFICULTY": "यह कठिनाई चुनें",
            "MISSION BRIEFING": "मिशन विवरण",
            "RULES / REWARD INTELLIGENCE": "नियम / पुरस्कार जानकारी",
            "LIFETIME AP": "कुल अर्जित AP",
            "SPENDABLE AP": "खर्च योग्य AP",
            "GAME RECORDS": "गेम रिकॉर्ड",
            "PER-GAME RECORDS": "प्रत्येक गेम के रिकॉर्ड",
            "RUN RESULT": "रन परिणाम",
            "REWARD / SESSION SUMMARY": "पुरस्कार / सत्र सारांश",
            "CONSTELLATION SEQUENCE": "तारामंडल क्रम",
            "RECALL / MATCHING LOGIC": "याद / मिलान तर्क",
            "ENCRYPTED TRANSMISSION": "एन्क्रिप्टेड संदेश",
            "DECRYPTION INTELLIGENCE": "डिक्रिप्शन जानकारी",
            "GEODE SCANNER READOUT": "जियोड स्कैनर रीडिंग",
            "SECTOR ANALYSIS": "क्षेत्र विश्लेषण",
            "TACTICAL ENCOUNTER": "रणनीतिक मुठभेड़",
            "WARDEN INTELLIGENCE": "रक्षक जानकारी",
            "THREE-TURN TACTICAL RUN": "तीन चरणों का रणनीतिक मुकाबला",
            "SCANNER ACTIVE · FOUR SECTORS": "स्कैनर सक्रिय · चार क्षेत्र",
            "ARCHIVE ENCRYPTION ACTIVE": "आर्काइव एन्क्रिप्शन सक्रिय",
            "MEMORY SEQUENCE ACTIVE": "मेमोरी क्रम सक्रिय",
            "PARADOX · TEMPORAL LOGIC": "पैराडॉक्स · समय तर्क",
            "CIPHER · MULTI-LAYER ANALYSIS": "सिफर · बहु-स्तरीय विश्लेषण",
            "FRACTURE · CRYSTAL ENGINEERING": "फ्रैक्चर · क्रिस्टल इंजीनियरिंग",
            "RAID · MULTI-PHASE COMBAT": "रेड · बहु-चरणीय युद्ध",
        },
        "ko": {
            "ACTIVITIES HUB": "활동 허브",
            "SELECT DIFFICULTY": "난이도 선택",
            "PLAYER STATISTICS": "플레이어 통계",
            "CHALLENGE RESULTS": "도전 결과",
            "GAME BRIEFING": "게임 안내",
            "TOTAL AP": "오늘의 AP",
            "DAILY ATTEMPTS": "남은 점수 도전",
            "SELECT GAME · THEN CHOOSE DIFFICULTY": "게임 선택 · 난이도 선택",
            "SELECT THIS DIFFICULTY": "이 난이도 선택",
            "MISSION BRIEFING": "미션 브리핑",
            "RULES / REWARD INTELLIGENCE": "규칙 / 보상 정보",
            "LIFETIME AP": "누적 AP",
            "SPENDABLE AP": "사용 가능 AP",
            "GAME RECORDS": "게임 기록",
            "PER-GAME RECORDS": "게임별 기록",
            "RUN RESULT": "플레이 결과",
            "REWARD / SESSION SUMMARY": "보상 / 세션 요약",
            "CONSTELLATION SEQUENCE": "별자리 순서",
            "RECALL / MATCHING LOGIC": "기억 / 패턴 일치",
            "ENCRYPTED TRANSMISSION": "암호화 전송",
            "DECRYPTION INTELLIGENCE": "복호화 정보",
            "GEODE SCANNER READOUT": "지오드 스캐너 판독",
            "SECTOR ANALYSIS": "구역 분석",
            "TACTICAL ENCOUNTER": "전술 조우",
            "WARDEN INTELLIGENCE": "수호자 정보",
            "THREE-TURN TACTICAL RUN": "3턴 전술 전투",
            "SCANNER ACTIVE · FOUR SECTORS": "스캐너 작동 중 · 4개 구역",
            "ARCHIVE ENCRYPTION ACTIVE": "아카이브 암호화 작동 중",
            "MEMORY SEQUENCE ACTIVE": "기억 시퀀스 작동 중",
            "PARADOX · TEMPORAL LOGIC": "패러독스 · 시간 논리",
            "CIPHER · MULTI-LAYER ANALYSIS": "암호 · 다층 분석",
            "FRACTURE · CRYSTAL ENGINEERING": "프랙처 · 수정 공학",
            "RAID · MULTI-PHASE COMBAT": "레이드 · 다중 페이즈 전투",
        },
    }
    def copy(value):
        return activity_copy.get(locale, {}).get(value, ui_text(locale, value))
    difficulty_labels = {
        "en": ("INITIATE", "ADEPT", "EXPERT", "MASTER", "NIGHTMARE", "IMPOSSIBLE"),
        "vi": ("NHẬP MÔN", "THUẦN THỤC", "CHUYÊN GIA", "BẬC THẦY", "ÁC MỘNG", "BẤT KHẢ THI"),
        "ja": ("入門", "熟練", "エキスパート", "マスター", "悪夢", "不可能"),
        "zh-CN": ("入门", "熟练", "专家", "大师", "噩梦", "不可能"),
        "hi": ("प्रारंभिक", "कुशल", "विशेषज्ञ", "मास्टर", "दुःस्वप्न", "असंभव"),
        "ko": ("입문", "숙련", "전문가", "마스터", "악몽", "불가능"),
    }.get(locale, ("INITIATE", "ADEPT", "EXPERT", "MASTER", "NIGHTMARE", "IMPOSSIBLE"))
    difficulty_descriptions = {
        "en": ("3 encounters · core mechanics", "4 encounters · layered clues", "5 encounters · interacting rules", "6 encounters · multi-step inference", "7 encounters · deep constraint chains", "8 encounters · full-system mastery"),
        "vi": ("3 màn · cơ chế nền tảng", "4 màn · manh mối nhiều lớp", "5 màn · quy tắc tương tác", "6 màn · suy luận nhiều bước", "7 màn · chuỗi ràng buộc sâu", "8 màn · làm chủ toàn hệ thống"),
        "ja": ("3戦 · 基本メカニクス", "4戦 · 多層の手掛かり", "5戦 · 相互作用するルール", "6戦 · 多段階推論", "7戦 · 深い制約の連鎖", "8戦 · システム全体の熟達"),
        "zh-CN": ("3个遭遇 · 基础机制", "4个遭遇 · 多层线索", "5个遭遇 · 规则交互", "6个遭遇 · 多步骤推理", "7个遭遇 · 深层约束链", "8个遭遇 · 全系统精通"),
        "hi": ("3 मुकाबले · मूल यांत्रिकी", "4 मुकाबले · परतदार संकेत", "5 मुकाबले · परस्पर नियम", "6 मुकाबले · बहु-चरणीय तर्क", "7 मुकाबले · गहरी बाधा श्रृंखलाएँ", "8 मुकाबले · पूर्ण प्रणाली में महारत"),
        "ko": ("3개 조우 · 기본 메커니즘", "4개 조우 · 다층 단서", "5개 조우 · 상호작용 규칙", "6개 조우 · 다단계 추론", "7개 조우 · 복잡한 제약 연쇄", "8개 조우 · 전체 시스템 숙달"),
    }.get(locale, ("3 encounters · core mechanics", "4 encounters · layered clues", "5 encounters · interacting rules", "6 encounters · multi-step inference", "7 encounters · deep constraint chains", "8 encounters · full-system mastery"))
    heading = title or game_titles.get(game_key, game_key.replace("_", " ").title())
    eyebrow = "ASTRAL ARCADE"
    if game_key == "hub":
        heading = title or "Astral Arcade"
        eyebrow = "ASTRAL ARCADE"
    elif game_key == "difficulty":
        eyebrow = copy("SELECT DIFFICULTY")
    elif game_key == "statistics":
        eyebrow = copy("PLAYER STATISTICS")
    elif game_key == "results":
        eyebrow = copy("CHALLENGE RESULTS")
    elif is_intro:
        eyebrow = copy("GAME BRIEFING")
    elif game_key in game_titles:
        eyebrow = copy(game_descriptions[game_key])
    image = _base(
        width, height, eyebrow, heading,
        subtitle or "Private challenge · Only you can see this",
        chips=chips, phone_mode=phone_mode,
    )
    draw = ImageDraw.Draw(image, "RGBA")
    margin = 30 if phone_mode else 38
    top = 202 if phone_mode else 178
    gap = 14 if phone_mode else 18
    inner_w = width - margin * 2

    def panel(box, label, body, color, size=None, max_lines=None):
        _panel(draw, box, label, accent=color, fill=ui.SURFACE_LOW)
        x0, y0, x1, y1 = box
        body = str(body or "—")
        font_size = size or (19 if phone_mode else 18)
        available_h = max(20, y1 - y0 - 64)
        lines, font_size, leading = _fit_wrapped_block(
            draw, body, x1 - x0 - 38, available_h, font_size,
            min_size=11 if phone_mode else 12,
        )
        _draw_lines(draw, x0 + 20, y0 + 50, lines, font_size,
                    ui.ON_SURFACE, leading=leading)

    def metric_card(box, label, value, color):
        x0, y0, x1, y1 = box
        draw.rounded_rectangle(box, radius=13, fill=ui.SURFACE_CARD,
                               outline=(*color, 150), width=2)
        _text(draw, (x0+14, y0+11), label, 13 if phone_mode else 12,
              ui.ON_MUTED, True, True)
        _text(draw, (x0+14, y0+34), value, 22 if phone_mode else 21,
              color, True, True)

    if game_key == "hub":
        # Stitch Hub: AP/attempt summary followed by four game cards.
        metric_values = metric_values[:2] or ["0 AP", "4 GAMES"]
        summary_h = 76 if phone_mode else 82
        summary_gap = 10 if phone_mode else 16
        card_w = (inner_w - summary_gap) // 2
        metric_card((margin, top, margin+card_w, top+summary_h),
                    copy("TOTAL AP"), metric_values[0], ui.PRIMARY)
        metric_card((margin+card_w+summary_gap, top, width-margin, top+summary_h),
                    copy("DAILY ATTEMPTS"), metric_values[1], ui.SECONDARY)
        labels = [
            ("memory", "◷", "ASTRAL PARADOX"),
            ("cipher", "⌘", "ASTRAL CIPHER"),
            ("expedition", "◇", "GEODE: FRACTURE PROTOCOL"),
            ("raid", "⚔", "ASTRAL RAID"),
        ]
        start_y = top + summary_h + gap
        if phone_mode:
            # Phone uses four stacked, compact game cards as specified by Stitch.
            card_gap = 10
            card_h = (height - start_y - 34 - card_gap * 3) // 4
            for idx, (key, symbol, label) in enumerate(labels):
                y = start_y + idx * (card_h + card_gap)
                color = accents[key]
                box = (margin, y, width - margin, y + card_h)
                _panel(draw, box, label, accent=color, fill=ui.SURFACE_CARD)
                art_box = (box[0] + 10, y + 12, box[0] + 170, y + 102)
                _paste_arcade_art(image, _arcade_art_path(key, True), art_box, radius=10)
                tx = box[0] + 184
                lines = _wrap_preserving_lines(draw, copy(game_descriptions[key]), _font(13, True), box[2] - tx - 14, 3)
                _draw_lines(draw, tx, y + 34, lines, 13, ui.ON_SURFACE, True, leading=17)
                _text(draw, (tx, y + card_h - 31),
                      f"UP TO { {'memory': 30, 'cipher': 30, 'expedition': 20, 'raid': 20}[key] } AP",
                      11, color, True, True)
        else:
            card_gap = 16
            card_w = (inner_w-card_gap)//2
            card_h = (height-start_y-34-card_gap)//2
            for idx, (key, symbol, label) in enumerate(labels):
                col, row = idx%2, idx//2
                x = margin+col*(card_w+card_gap)
                y = start_y+row*(card_h+card_gap)
                color = accents[key]
                box = (x,y,x+card_w,y+card_h)
                _panel(draw, box, label, accent=color, fill=ui.SURFACE_CARD)
                art_box = (x + 16, y + 42, x + 236, y + 166)
                _paste_arcade_art(image, _arcade_art_path(key, False), art_box, radius=12)
                tx = x + 256
                desc_lines = _wrap_preserving_lines(draw, copy(game_descriptions[key]), _font(19, True), card_w - 274, 2)
                _draw_lines(draw, tx, y + card_h // 2 - 22, desc_lines, 19, ui.ON_SURFACE, True, leading=24)
                _text(draw, (tx,y+card_h//2+34),
                      f"UP TO { {'memory': 30, 'cipher': 30, 'expedition': 20, 'raid': 20}[key] } AP  ·  {ui_text(locale, 'Available').upper()}", 13, color, True, True)
                _text(draw, (tx,y+card_h-38),
                      ui_text(locale, "ASTRAL ARCADE"), 12, ui.ON_SUBTLE, True, True)
        return image.convert("RGB")

    if game_key == "difficulty":
        max_ap = 0
        for value in metric_values:
            match = re.search(r"(\\d+)\\s*AP", value, re.I)
            if match:
                max_ap = int(match.group(1))
                break
        tiers = [
            (difficulty_labels[0], 50, max_ap // 2, ui.SUCCESS, difficulty_descriptions[0]),
            (difficulty_labels[1], 75, (max_ap * 3 + 3) // 4, ui.SECONDARY, difficulty_descriptions[1]),
            (difficulty_labels[2], 100, max_ap, ui.RARE, difficulty_descriptions[2]),
            (difficulty_labels[3], 100, max_ap, ui.LEGENDARY, difficulty_descriptions[3]),
            (difficulty_labels[4], 100, max_ap, ui.EPIC, difficulty_descriptions[4]),
            (difficulty_labels[5], 100, max_ap, ui.PRIMARY, difficulty_descriptions[5]),
        ]
        if phone_mode:
            card_h = 108
            for idx, (name, pct, ap, color, desc) in enumerate(tiers):
                y = top + idx * (card_h + gap)
                box = (margin, y, width - margin, y + card_h)
                _panel(draw, box, name, accent=color, fill=ui.SURFACE_CARD)
                _text(draw, (box[0] + 18, box[1] + 37), f"{pct}%", 25, color, True, True)
                _text_right(draw, box[2] - 18, box[1] + 39, f"{ap} AP", 20, ui.ON_SURFACE, True, True)
                lines = _wrap_preserving_lines(draw, desc, _font(12), box[2] - box[0] - 36, 1)
                _draw_lines(draw, box[0] + 18, box[1] + 66, lines, 12, ui.ON_MUTED, leading=15)
                _text_right(draw, box[2] - 18, box[3] - 19,
                            ui_text(locale, copy("SELECT THIS DIFFICULTY")), 9, color, True, True)
        else:
            card_gap = 14
            card_w = (inner_w - card_gap * 2) // 3
            card_h = (height - top - 38 - card_gap) // 2
            for idx, (name, pct, ap, color, desc) in enumerate(tiers):
                col, row = idx % 3, idx // 3
                x = margin + col * (card_w + card_gap)
                y = top + row * (card_h + card_gap)
                box = (x, y, x + card_w, y + card_h)
                _panel(draw, box, name, accent=color, fill=ui.SURFACE_CARD)
                _text_center(draw, x + card_w // 2, box[1] + 66, f"{pct}%", 34, color, True, True)
                _text_center(draw, x + card_w // 2, box[1] + 112, f"{ap} AP", 23, ui.ON_SURFACE, True, True)
                lines = _wrap_preserving_lines(draw, desc, _font(14), card_w - 36, 3)
                _draw_lines(draw, x + 18, box[1] + 152, lines, 14, ui.ON_MUTED, leading=19)
                _text_center(draw, x + card_w // 2, box[3] - 26,
                             ui_text(locale, copy("SELECT THIS DIFFICULTY")), 10, color, True, True)
        return image.convert("RGB")

    if is_intro:
        brief = prompt or game_descriptions.get(game_key, "")
        if phone_mode:
            first=(margin,top,width-margin,top+phone_intro_first_h)
            second=(margin,top+phone_intro_first_h+gap,width-margin,height-32)
        else:
            left_w=int((inner_w-gap)*.58)
            first=(margin,top,margin+left_w,height-34)
            second=(margin+left_w+gap,top,width-margin,height-34)
        panel(first, copy("MISSION BRIEFING"), "", accent,
              16 if phone_mode else 20, 4 if phone_mode else 9)
        art_path = _arcade_art_path(game_key, phone_mode, "brief")
        if phone_mode:
            _paste_arcade_art(image, art_path, (first[0] + 12, first[1] + 46, first[2] - 12, first[1] + 204), radius=12)
            text_y = first[1] + 220
            brief_lines, text_size, leading = _fit_wrapped_block(
                draw, brief, first[2] - first[0] - 36, first[3] - text_y - 16,
                15, bold=True, min_size=11,
            )
            _draw_lines(draw, first[0] + 18, text_y, brief_lines, text_size,
                        ui.ON_SURFACE, True, leading=leading)
        else:
            _paste_arcade_art(image, art_path, (first[0] + 14, first[1] + 48, first[2] - 14, first[1] + 248), radius=12)
            text_y = first[1] + 268
            brief_lines, text_size, leading = _fit_wrapped_block(
                draw, brief, first[2] - first[0] - 36, first[3] - text_y - 16,
                18, bold=True, min_size=12,
            )
            _draw_lines(draw, first[0] + 18, text_y, brief_lines, text_size,
                        ui.ON_SURFACE, True, leading=leading)
        panel(second, copy("RULES / REWARD INTELLIGENCE"), detail, ui.SECONDARY,
              15 if phone_mode else 17, 10000)
        return image.convert("RGB")

    if game_key == "statistics":
        if phone_mode:
            summary_h=100
            metric_card((margin,top,width-margin,top+summary_h),
                        "LIFETIME / SPENDABLE AP",
                        metric_values[0] if metric_values else "—",
                        ui.PRIMARY)
            box=(margin,top+summary_h+gap,width-margin,height-30)
            panel(box,copy("GAME RECORDS"),prompt,ui.SECONDARY,17,22)
        else:
            half=(inner_w-gap)//2
            metric_card((margin,top,margin+half,top+96),copy("LIFETIME AP"),
                        metric_values[0] if metric_values else "—",ui.PRIMARY)
            metric_card((margin+half+gap,top,width-margin,top+96),copy("SPENDABLE AP"),
                        metric_values[1] if len(metric_values)>1 else "—",ui.SECONDARY)
            panel((margin,top+112,width-margin,height-34),
                  copy("PER-GAME RECORDS"),prompt,ui.SECONDARY,17,18)
        return image.convert("RGB")

    if game_key == "results":
        if phone_mode:
            first=(margin,top,width-margin,top+phone_results_first_h)
            second=(margin,top+phone_results_first_h+gap,width-margin,height-32)
        else:
            left_w=int((inner_w-gap)*.52)
            first=(margin,top,margin+left_w,height-34)
            second=(margin+left_w+gap,top,width-margin,height-34)
        panel(first,copy("RUN RESULT"),"",ui.SUCCESS,21 if phone_mode else 19,10000)
        result_art = _arcade_art_path(result_game_key, phone_mode, "active")
        if phone_mode:
            _paste_arcade_art(image, result_art, (first[0] + 14, first[1] + 48, first[2] - 14, first[1] + 174), radius=12)
            text_y = first[1] + 190
            result_lines, text_size, leading = _fit_wrapped_block(
                draw, prompt, first[2] - first[0] - 32, first[3] - text_y - 14,
                15, bold=True, min_size=11,
            )
            _draw_lines(draw, first[0] + 16, text_y, result_lines, text_size,
                        ui.ON_SURFACE, True, leading=leading)
        else:
            _paste_arcade_art(image, result_art, (first[0] + 14, first[1] + 48, first[2] - 14, first[1] + 220), radius=12)
            text_y = first[1] + 238
            result_lines, text_size, leading = _fit_wrapped_block(
                draw, prompt, first[2] - first[0] - 36, first[3] - text_y - 14,
                17, bold=True, min_size=12,
            )
            _draw_lines(draw, first[0] + 18, text_y, result_lines, text_size,
                        ui.ON_SURFACE, True, leading=leading)
        panel(second,copy("REWARD / SESSION SUMMARY"),detail,ui.SECONDARY,
              18 if phone_mode else 17,10000)
        return image.convert("RGB")

    # Game-specific active screens: retain the distinct Stitch identity while
    # keeping the actual puzzle/scanner/encounter content live and readable.
    if phone_mode:
        prompt_box=(margin,top,width-margin,top+phone_prompt_panel_h)
        detail_box=(margin,top+phone_prompt_panel_h+gap,width-margin,height-30)
    else:
        left_w=int((inner_w-gap)*.57)
        prompt_box=(margin,top,margin+left_w,height-34)
        detail_box=(margin+left_w+gap,top,width-margin,height-34)
    game_headings={
        "memory":(copy("TEMPORAL ORDER AUDIT"),copy("CAUSAL CONSTRAINTS")),
        "cipher":(copy("ENCRYPTED TRANSMISSION"),copy("DECRYPTION INTELLIGENCE")),
        "expedition":(copy("CRYSTAL LATTICE"),copy("ENERGY ROUTING ANALYSIS")),
        "raid":(copy("TACTICAL ENCOUNTER"),copy("WARDEN INTELLIGENCE")),
    }
    left_label,right_label=game_headings.get(game_key,("MISSION / CHALLENGE","INTELLIGENCE"))
    panel(prompt_box,left_label,"",accent,21 if phone_mode else 19,16)
    art_state = "active"
    if game_key == "raid" and re.search(r"(phase\s*(?:ii|2|three|3)|overdrive|phase transition)", str(prompt), re.I):
        art_state = "phase"
    elif game_key == "expedition" and re.search(r"(failure|overload|critical node|recovery)", str(prompt), re.I):
        art_state = "failure"
    art_path = _arcade_art_path(game_key, phone_mode, art_state)
    if phone_mode:
        _paste_arcade_art(image, art_path,
                          (prompt_box[0] + 14, prompt_box[1] + 48,
                           prompt_box[2] - 14, prompt_box[1] + 154),
                          radius=12)
        text_y = prompt_box[1] + 170
        text_width = prompt_box[2] - prompt_box[0] - 36
        available_h = prompt_box[3] - text_y - 16
        # Keep a readable minimum size; the canvas was expanded above to fit
        # every line. A high line ceiling prevents the old 200-line ellipsis.
        prompt_lines, prompt_size, leading = _fit_wrapped_block(
            draw, prompt, text_width, available_h, 15, bold=True, min_size=11,
        )
        _draw_lines(draw, prompt_box[0] + 18, text_y,
                    prompt_lines, prompt_size, ui.ON_SURFACE, True, leading=leading)
    else:
        _paste_arcade_art(image, art_path,
                          (prompt_box[0] + 14, prompt_box[1] + 48,
                           prompt_box[2] - 14, prompt_box[1] + 154),
                          radius=12)
        text_y = prompt_box[1] + 170
        text_width = prompt_box[2] - prompt_box[0] - 36
        available_h = prompt_box[3] - text_y - 16
        prompt_lines, prompt_size, leading = _fit_wrapped_block(
            draw, prompt, text_width, available_h, 18, bold=True, min_size=12,
        )
        _draw_lines(draw, prompt_box[0] + 18, text_y,
                    prompt_lines, prompt_size, ui.ON_SURFACE, True, leading=leading)
    panel(detail_box,right_label,detail,ui.SECONDARY,
          18 if phone_mode else 17,10000)
    if game_key=="raid":
        _text_right(draw,prompt_box[2]-18,top+14,
                         copy("TACTICAL PHASE ACTIVE"),12,accent,True,True)
    elif game_key=="expedition":
        _text_right(draw,prompt_box[2]-18,top+14,
                         copy("CRYSTAL LATTICE ACTIVE"),12,accent,True,True)
    elif game_key=="cipher":
        _text_right(draw,prompt_box[2]-18,top+14,
                         copy("ARCHIVE ENCRYPTION ACTIVE"),12,accent,True,True)
    elif game_key=="memory":
        _text_right(draw,prompt_box[2]-18,top+14,
                         copy("TIMELINE ANALYSIS ACTIVE"),12,accent,True,True)
    return image.convert("RGB")
