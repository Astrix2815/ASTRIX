"""ASTRIX's shared visual language for Discord-generated panels.

The look follows the "ASTRIX Discord UI System" design: deep navy surface with a
faint dot grid, a gradient accent line on top, mono eyebrow labels, display
titles and bordered "card" chips. Panel files are versioned so deployed
instances regenerate assets after a UI update.
"""
from __future__ import annotations

import functools
import os
import random
import unicodedata

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from museum import stitch_ui as _stitch_ui

gradient_bar = _stitch_ui.gradient_bar

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(_ROOT, "assets", "ui")
FONT_DIR = os.path.join(_ROOT, "assets", "fonts")
_SIZE = (1200, 440)
_ASSET_VERSION = "v10-script-aware-noto-sans"

# One source of truth for every Pillow-rendered Discord panel.
SURFACE = _stitch_ui.SURFACE
SURFACE_LOW = _stitch_ui.SURFACE_LOW
SURFACE_CARD = _stitch_ui.SURFACE_CARD
SURFACE_ELEVATED = _stitch_ui.SURFACE_ELEVATED
SURFACE_SLOT = _stitch_ui.SURFACE_SLOT
OUTLINE = _stitch_ui.OUTLINE
OUTLINE_SUBTLE = _stitch_ui.OUTLINE_SUBTLE
PRIMARY = _stitch_ui.PRIMARY
SECONDARY = _stitch_ui.SECONDARY
ON_SURFACE = _stitch_ui.ON_SURFACE
ON_MUTED = _stitch_ui.ON_MUTED
ON_SUBTLE = _stitch_ui.ON_SUBTLE
RARITY_MYTHIC = _stitch_ui.MYTHIC
RARITY_LEGENDARY = _stitch_ui.LEGENDARY
RARITY_EPIC = _stitch_ui.EPIC
RARITY_RARE = _stitch_ui.RARE
STATUS_OK = _stitch_ui.SUCCESS

# key -> (accent, 3-stop top gradient, eyebrow, title, subtitle)
_THEMES = {
    "profile": (PRIMARY, (PRIMARY, SECONDARY, PRIMARY), "CURATOR PROFILE", "YOUR MULTIVERSE JOURNEY"),
    "index": (SECONDARY, (SECONDARY, RARITY_EPIC, PRIMARY), "ARCHIVE INDEX", "MULTIVERSE CATALOG"),
    "museum": (PRIMARY, (SECONDARY, PRIMARY, SECONDARY), "MULTIVERSE MUSEUM", "CURATE  /  DISPLAY  /  ASCEND"),
    "unlock": (PRIMARY, (PRIMARY, STATUS_OK, SECONDARY), "UNLOCKED COLLECTION", "EVERY DISCOVERY HAS A PLACE"),
    "team": (SECONDARY, (SECONDARY, PRIMARY, SECONDARY), "ACTIVE TEAM", "BUILD YOUR MULTIVERSE LINEUP"),
    "shop": (PRIMARY, (PRIMARY, RARITY_LEGENDARY, PRIMARY), "ASTRAL EXCHANGE", "UPGRADE YOUR COLLECTION"),
    "pull": (RARITY_EPIC, (RARITY_EPIC, SECONDARY, PRIMARY), "ASTRAL SUMMON", "CALL FORTH YOUR NEXT DISCOVERY"),
}

_FONT_FILES = {
    (False, False): "DejaVuSans.ttf",
    (True, False): "DejaVuSans-Bold.ttf",
    (False, True): "DejaVuSansMono.ttf",
    (True, True): "DejaVuSansMono-Bold.ttf",
}
_SYSTEM_FONTS = {
    # Noto CJK must precede bundled DejaVu: DejaVu has no CJK glyphs, and
    # Pillow does not automatically fall back when a glyph is missing.
    (False, False): (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ),
    (True, False): (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ),
    (False, True): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "C:/Windows/Fonts/consola.ttf",
    ),
    (True, True): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "C:/Windows/Fonts/consolab.ttf",
    ),
}


def _text_script(value: str) -> str:
    """Return the writing system that needs a dedicated glyph-complete font."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    codepoints = [ord(char) for char in text]
    if any(0x0900 <= cp <= 0x097F for cp in codepoints):
        return "devanagari"
    # Include Japanese Hiragana/Katakana and Hangul as well as Han ideographs.
    if any(
        0x2E80 <= cp <= 0x2FFF or 0x3000 <= cp <= 0x30FF
        or 0x31F0 <= cp <= 0x31FF or 0x3100 <= cp <= 0x312F
        or 0x3130 <= cp <= 0x318F or 0x3190 <= cp <= 0x31EF
        or 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF
        or 0xA960 <= cp <= 0xA97F or 0xAC00 <= cp <= 0xD7AF
        or 0xD7B0 <= cp <= 0xD7FF or 0xF900 <= cp <= 0xFAFF
        or 0x20000 <= cp <= 0x3134F for cp in codepoints
    ):
        return "cjk"
    return "latin"


@functools.lru_cache(maxsize=64)
def load_font(size: int, bold: bool = False, mono: bool = False):
    """Load a TrueType font.

    Prefer system Noto CJK fonts for proportional text so every screen can
    render CJK glyphs. Bundled DejaVu fonts remain a portable fallback.
    """
    key = (bool(bold), bool(mono))
    # For proportional UI text, try the system's full-Unicode Noto CJK font
    # before bundled DejaVu. DejaVu remains a fallback on developer machines
    # without Noto installed. Monospace labels remain DejaVu for visual rhythm.
    bundled = os.path.join(FONT_DIR, _FONT_FILES[key])
    candidates = [bundled, *_SYSTEM_FONTS[key]]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


def font_for_text(value: str, size: int, bold: bool = False, mono: bool = False):
    """Use Noto Sans for CJK/Hindi and the matching Sans family for Latin UI."""
    script = _text_script(value)
    if script == "devanagari":
        filename = "NotoSansDevanagari-Bold.ttf" if bold else "NotoSansDevanagari-Regular.ttf"
        candidates = (
            os.path.join(FONT_DIR, filename),
            f"/usr/share/fonts/truetype/noto/{filename}",
            f"/usr/share/fonts/opentype/noto/{filename}",
        )
    elif script == "cjk":
        filename = "NotoSansCJK-Bold.ttc" if bold else "NotoSansCJK-Regular.ttc"
        candidates = (
            os.path.join(FONT_DIR, filename),
            f"/usr/share/fonts/opentype/noto/{filename}",
            f"/usr/share/fonts/truetype/noto/{filename}",
        )
    else:
        return load_font(size, bold, mono)
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return load_font(size, bold, mono)


def _display_font_for_text(value: str, size: int, bold: bool = False, mono: bool = False):
    return font_for_text(value, size, bold, mono)


def _lerp(a, b, t: float):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _gradient_color(stops, t: float):
    t = min(1.0, max(0.0, t))
    seg = t * (len(stops) - 1)
    idx = min(int(seg), len(stops) - 2)
    return _lerp(stops[idx], stops[idx + 1], seg - idx)


def _build_background(key: str, theme: tuple, language: str = "en") -> Image.Image:
    from museum.i18n import ui_text
    accent, stops, eyebrow, subtitle = theme
    eyebrow, subtitle = ui_text(language, eyebrow), ui_text(language, subtitle)
    width, height = _SIZE
    image = Image.new("RGBA", _SIZE, (*SURFACE, 255))

    # Soft accent bloom behind the artwork side, kept away from the type.
    glow = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((780, -230, 1380, 370), fill=(*accent, 34))
    gd.ellipse((940, -80, 1250, 230), fill=(*accent, 20))
    glow = glow.filter(ImageFilter.GaussianBlur(52))
    image = Image.alpha_composite(image, glow)

    draw = ImageDraw.Draw(image, "RGBA")

    # Dot grid (the "astral grid").
    for gx in range(30, width - 20, 20):
        for gy in range(30, height - 20, 20):
            draw.point((gx, gy), fill=(*SECONDARY, 38))

    # Fine star field.
    rng = random.Random(f"astrix-{_ASSET_VERSION}-{key}")
    for _ in range(70):
        x, y = rng.randrange(640, 1160), rng.randrange(40, 400)
        radius = rng.choice((1, 1, 2))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(222, 232, 255, rng.randrange(30, 110)))

    # Panel frame.
    draw.rounded_rectangle((28, 24, width - 28, height - 24), radius=22, outline=(*OUTLINE, 255), width=2)

    # Gradient accent line along the top edge (design: from-x via-y to-z).
    gradient_bar(draw, width, 25, stops, height=4, inset=48)

    # Orbital geometry and diamond emblem on the right.
    draw.ellipse((915, 40, 1275, 400), outline=(*accent, 52), width=2)
    draw.ellipse((975, 100, 1215, 340), outline=(*accent, 40), width=2)
    diamond = ((1095, 130), (1160, 220), (1095, 310), (1030, 220))
    draw.line([*diamond, diamond[0]], fill=(*accent, 150), width=2)
    draw.ellipse((1085, 210, 1105, 230), fill=(*accent, 230))

    # Eyebrow, title and rarity legend.
    draw.text((92, 74), f"ASTRIX // {eyebrow}", font=_display_font_for_text(f"ASTRIX // {eyebrow}", 19, True, True), fill=(*accent, 255))
    draw.text((90, 112), subtitle, font=_display_font_for_text(subtitle, 40, True), fill=(*ON_SURFACE, 255))
    legend_x = 94
    for label, color in (
        ("MYTHIC", RARITY_MYTHIC),
        ("LEGEND", RARITY_LEGENDARY),
        ("EPIC", RARITY_EPIC),
        ("RARE", RARITY_RARE),
    ):
        draw.ellipse((legend_x, 184, legend_x + 10, 194), fill=(*color, 255))
        label = ui_text(language, label)
        legend_font = _display_font_for_text(label, 14, False, True)
        draw.text((legend_x + 16, 179), label, font=legend_font, fill=(*ON_MUTED, 255))
        legend_x += 16 + int(draw.textlength(label, font=legend_font)) + 24
    return image.convert("RGB")


_BASE_CACHE: dict[tuple[str, str], Image.Image] = {}


def ensure_ui_assets() -> dict[str, str]:
    """Make sure every versioned panel PNG exists on disk and return their paths."""
    os.makedirs(ASSET_DIR, exist_ok=True)
    paths = {}
    for key, theme in _THEMES.items():
        path = os.path.join(ASSET_DIR, f"{key}_panel_{_ASSET_VERSION}.png")
        paths[key] = path
        if not os.path.isfile(path):
            image = _build_background(key, theme)
            _BASE_CACHE[(key, "en")] = image
            tmp = f"{path}.tmp"
            image.save(tmp, format="PNG")
            os.replace(tmp, path)
    return paths


def _get_base(key: str, language: str = "en") -> Image.Image:
    """Return a cached panel background for the requested language."""
    from museum.i18n import normalize_language
    language = normalize_language(language)
    cache_key = (key, language)
    cached = _BASE_CACHE.get(cache_key)
    if cached is None:
        if language == "en":
            paths = ensure_ui_assets()
            try:
                with Image.open(paths[key]) as src:
                    cached = src.convert("RGB")
            except Exception:
                cached = _build_background(key, _THEMES[key], language)
        else:
            cached = _build_background(key, _THEMES[key], language)
        _BASE_CACHE[cache_key] = cached
    return cached.copy()


def render_panel_image(
    kind: str,
    headline: str = "",
    subtitle: str = "",
    metrics: tuple[str, ...] | list[str] = (),
    width: int = 960,
    language: str = "en",
) -> Image.Image:
    from museum.i18n import normalize_language, ui_text
    language = normalize_language(language)
    headline = unicodedata.normalize("NFKC", ui_text(language, headline))
    subtitle = unicodedata.normalize("NFKC", ui_text(language, subtitle))
    metrics = [unicodedata.normalize("NFKC", ui_text(language, str(value))) for value in metrics]
    key = kind if kind in _THEMES else "index"
    image = _get_base(key, language)
    draw = ImageDraw.Draw(image, "RGBA")
    accent = _THEMES[key][0]

    # Headline sits on an elevated card with an accent tick, not over the artwork.
    if headline:
        draw.rounded_rectangle((84, 226, 1116, 292), radius=14, fill=(*SURFACE_CARD, 240), outline=(*OUTLINE, 255), width=1)
        draw.rounded_rectangle((84, 238, 89, 280), radius=2, fill=(*accent, 255))
        draw.text((108, 244), str(headline)[:66], font=_display_font_for_text(str(headline)[:66], 30, True), fill=(*ON_SURFACE, 255))
    if subtitle:
        draw.text((96, 304), str(subtitle)[:104], font=_display_font_for_text(str(subtitle)[:104], 19), fill=(*ON_MUTED, 255))

    labels = [str(value)[:30] for value in metrics[:4] if value]
    if labels:
        gap = 12
        left, right = 94, 1106
        chip_w = (right - left - gap * (len(labels) - 1)) // len(labels)
        font = _display_font_for_text(" ".join(labels), 17, True, True)
        for index, label in enumerate(labels):
            x = left + index * (chip_w + gap)
            draw.rounded_rectangle((x, 350, x + chip_w, 394), radius=12, fill=(*SURFACE_CARD, 255), outline=(*OUTLINE, 255), width=1)
            draw.ellipse((x + 12, 367, x + 20, 375), fill=(*accent, 255))
            draw.text((x + 28, 362), label, font=font, fill=(*ON_SURFACE, 255))

    if width != image.width:
        height = int(image.height * width / image.width)
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    return image
