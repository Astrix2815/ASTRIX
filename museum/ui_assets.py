"""ASTRIX's shared visual language for Discord-generated panels.

Panel files are versioned so deployed instances regenerate assets after a UI update.
"""
from __future__ import annotations

import math
import os
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

_ROOT = os.path.dirname(os.path.dirname(__file__))
ASSET_DIR = os.path.join(_ROOT, "assets", "ui")
_SIZE = (1200, 440)
_ASSET_VERSION = "v6"
_THEMES = {
    "profile": ((16, 17, 29), (28, 25, 48), (155, 123, 255), "CURATOR PROFILE", "YOUR MULTIVERSE JOURNEY"),
    "index": ((16, 17, 29), (22, 32, 48), (85, 200, 232), "MULTIVERSE CODEX", "EXPLORE THE ASTRIX ARCHIVE"),
    "museum": ((16, 17, 29), (31, 24, 45), (155, 123, 255), "MULTIVERSE MUSEUM", "CURATE  /  DISPLAY  /  ASCEND"),
    "unlock": ((16, 17, 29), (23, 29, 47), (85, 200, 232), "PERSONAL COLLECTION", "EVERY DISCOVERY HAS A PLACE"),
    "team": ((16, 17, 29), (21, 35, 43), (93, 205, 184), "TEAM CONFIGURATION", "BUILD YOUR MULTIVERSE LINEUP"),
    "shop": ((16, 17, 29), (37, 29, 39), (224, 174, 112), "ASTRAL EXCHANGE", "UPGRADE YOUR COLLECTION"),
    "pull": ((16, 17, 29), (32, 25, 48), (155, 123, 255), "ASTRAL SUMMON", "CALL FORTH YOUR NEXT DISCOVERY"),
}


def _font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _build_background(key: str, theme: tuple) -> Image.Image:
    start, end, accent, title, subtitle = theme
    image = Image.new("RGB", _SIZE)
    pixels = image.load()
    for y in range(_SIZE[1]):
        for x in range(_SIZE[0]):
            t = min(1.0, max(0.0, (x / _SIZE[0]) * .66 + (y / _SIZE[1]) * .34))
            wave = (math.sin((x + y * .7) / 125) + 1) * 1.5
            pixels[x, y] = tuple(max(0, min(255, int(start[i] * (1-t) + end[i] * t + wave))) for i in range(3))

    # Soft accent bloom, kept behind the typography.
    glow = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((760, -240, 1390, 390), fill=(*accent, 42))
    gd.ellipse((900, -100, 1260, 260), fill=(*accent, 24))
    glow = glow.filter(ImageFilter.GaussianBlur(55))
    image = Image.alpha_composite(image.convert("RGBA"), glow)
    draw = ImageDraw.Draw(image, "RGBA")

    # Fine star field and restrained orbital geometry.
    rng = random.Random(f"astrix-{_ASSET_VERSION}-{key}")
    for _ in range(115):
        x, y = rng.randrange(50, 1150), rng.randrange(35, 405)
        radius = rng.choice((1, 1, 1, 2))
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(222, 232, 255, rng.randrange(28, 105)))
    draw.rounded_rectangle((28, 24, 1172, 416), radius=28, outline=(*accent, 95), width=2)
    draw.rounded_rectangle((52, 52, 58, 386), radius=3, fill=(*accent, 210))
    draw.ellipse((915, 40, 1275, 400), outline=(*accent, 60), width=2)
    draw.ellipse((965, 90, 1225, 350), outline=(*accent, 42), width=2)
    draw.polygon(((1095, 125), (1165, 220), (1095, 315), (1025, 220)), outline=(*accent, 135), fill=(*accent, 15))
    draw.ellipse((1084, 209, 1106, 231), fill=(*accent, 220))
    draw.text((92, 78), "A S T R I X   /   MULTIVERSE ARCHIVE", font=_font(22, True), fill=(*accent, 245))
    draw.text((90, 126), title, font=_font(43, True), fill=(247, 247, 255, 255))
    draw.text((94, 190), subtitle, font=_font(23), fill=(191, 202, 226, 255))
    return image.convert("RGB")


def ensure_ui_assets() -> dict[str, str]:
    os.makedirs(ASSET_DIR, exist_ok=True)
    paths = {}
    for key, theme in _THEMES.items():
        path = os.path.join(ASSET_DIR, f"{key}_panel_{_ASSET_VERSION}.png")
        paths[key] = path
        if not os.path.isfile(path):
            _build_background(key, theme).save(path, format="PNG", optimize=True)
    return paths


def render_panel_image(
    kind: str,
    headline: str = "",
    subtitle: str = "",
    metrics: tuple[str, ...] | list[str] = (),
    width: int = 960,
) -> Image.Image:
    paths = ensure_ui_assets()
    key = kind if kind in paths else "index"
    image = Image.open(paths[key]).convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")
    accent = _THEMES[key][2]

    # Headline and subtitle sit on a translucent glass panel, not over the artwork.
    if headline:
        draw.rounded_rectangle((84, 242, 1116, 300), radius=14, fill=(5, 9, 22, 190), outline=(*accent, 90), width=1)
        draw.text((104, 256), str(headline)[:66], font=_font(30, True), fill=(249, 248, 255, 255))
    if subtitle:
        draw.text((96, 311), str(subtitle)[:104], font=_font(20), fill=(197, 207, 229, 255))

    labels = [str(value)[:30] for value in metrics[:4] if value]
    if labels:
        gap = 12
        left, right = 94, 1106
        chip_w = (right - left - gap * (len(labels) - 1)) // len(labels)
        for index, label in enumerate(labels):
            x = left + index * (chip_w + gap)
            draw.rounded_rectangle((x, 354, x + chip_w, 397), radius=12, fill=(8, 13, 29, 225), outline=(*accent, 150), width=1)
            draw.text((x + 13, 367), label, font=_font(18, True), fill=(241, 243, 255, 255))

    if width != image.width:
        height = int(image.height * width / image.width)
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    return image
