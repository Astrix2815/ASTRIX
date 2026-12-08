"""Generated visual panels for ASTRIX's Discord collection interfaces.

The PNG templates are created locally on first use, then reused by the bot.
"""
from __future__ import annotations

import os
import random
from PIL import Image, ImageDraw, ImageFont

_ROOT = os.path.dirname(os.path.dirname(__file__))
ASSET_DIR = os.path.join(_ROOT, "assets", "ui")
_SIZE = (1200, 420)
_THEMES = {
    "profile": ((12, 16, 35), (31, 24, 66), (151, 111, 255), "CURATOR PROFILE", "YOUR MULTIVERSE JOURNEY"),
    "index": ((9, 20, 35), (17, 48, 70), (77, 205, 226), "MULTIVERSE CODEX", "EXPLORE THE ASTRIX ARCHIVE"),
    "museum": ((25, 15, 35), (54, 27, 65), (211, 167, 255), "MULTIVERSE MUSEUM", "CURATE • DISPLAY • ASCEND"),
    "unlock": ((10, 17, 31), (29, 35, 65), (112, 164, 255), "PERSONAL COLLECTION", "TRACK EVERY DISCOVERY"),
}


def _font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def ensure_ui_assets() -> dict[str, str]:
    os.makedirs(ASSET_DIR, exist_ok=True)
    paths = {}
    for key, (start, end, accent, title, subtitle) in _THEMES.items():
        path = os.path.join(ASSET_DIR, f"{key}_panel.png")
        paths[key] = path
        if os.path.isfile(path):
            continue
        image = Image.new("RGB", _SIZE)
        pixels = image.load()
        for y in range(_SIZE[1]):
            for x in range(_SIZE[0]):
                t = min(1.0, max(0.0, (x / _SIZE[0]) * 0.62 + (y / _SIZE[1]) * 0.38))
                pixels[x, y] = tuple(int(start[i] * (1 - t) + end[i] * t) for i in range(3))
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rounded_rectangle((38, 34, 1162, 386), radius=30, outline=(*accent, 105), width=2)
        draw.rounded_rectangle((62, 74, 72, 346), radius=5, fill=(*accent, 190))
        for bounds, alpha in [((-250, -250, 1370, 350), 48), ((835, -190, 1310, 285), 32), ((910, -115, 1240, 215), 25)]:
            draw.ellipse(bounds, outline=(*accent, alpha), width=3 if alpha == 48 else 2)
        rng = random.Random(key)
        for _ in range(95):
            x, y = rng.randrange(90, 1125), rng.randrange(45, 375)
            radius = rng.choice((1, 1, 2, 2, 3))
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(220, 230, 255, rng.randrange(35, 115)))
        cx, cy = 1000, 195
        draw.ellipse((cx-100, cy-100, cx+100, cy+100), outline=(*accent, 95), width=3)
        draw.ellipse((cx-72, cy-72, cx+72, cy+72), outline=(*accent, 65), width=2)
        draw.polygon(((cx, cy-60), (cx+48, cy), (cx, cy+60), (cx-48, cy)), outline=(*accent, 200), fill=(*accent, 18))
        draw.ellipse((cx-12, cy-12, cx+12, cy+12), fill=(*accent, 225))
        draw.text((112, 105), "A S T R I X   /   ARCHIVE SYSTEM", font=_font(20, True), fill=(*accent, 235))
        draw.text((108, 145), title, font=_font(48, True), fill=(246, 245, 255, 255))
        draw.text((112, 218), subtitle, font=_font(21), fill=(186, 194, 220, 255))
        image.save(path, format="PNG", optimize=True)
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
    if headline:
        text = str(headline)[:58]
        draw.rounded_rectangle((104, 252, 1090, 290), radius=10, fill=(8, 10, 24, 170))
        draw.text((116, 258), text, font=_font(23, True), fill=(248, 247, 255, 255))
    if subtitle:
        draw.text((112, 295), str(subtitle)[:90], font=_font(15), fill=(197, 204, 226, 255))
    labels = [str(value)[:28] for value in metrics[:4] if value]
    if labels:
        gap = 12
        available = 960
        chip_w = max(150, min(available // len(labels) - gap, 280))
        x = 112
        for label in labels:
            draw.rounded_rectangle((x, 326, x + chip_w, 365), radius=11, fill=(13, 17, 36, 220), outline=(*accent, 170), width=2)
            draw.text((x + 12, 338), label, font=_font(15, True), fill=(239, 240, 255, 255))
            x += chip_w + gap
            if x + chip_w > 1100:
                break
    if width != image.width:
        height = int(image.height * width / image.width)
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    return image
