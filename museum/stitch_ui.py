"""Shared Stitch-derived visual primitives for ASTRIX Discord panels.

The HTML files in ASTRIX_STITCH_UI are design references. Discord cannot render
those pages as live HTML, so this module exposes the same visual language to the
Pillow renderers used by the bot.
"""
from __future__ import annotations

from PIL import ImageDraw

SURFACE = (16, 17, 27)
SURFACE_LOW = (25, 27, 43)
SURFACE_CARD = (25, 27, 43)
SURFACE_ELEVATED = (32, 34, 56)
SURFACE_SLOT = (20, 22, 36)
OUTLINE = (44, 47, 74)
OUTLINE_SUBTLE = (35, 38, 61)
PRIMARY = (155, 123, 255)
SECONDARY = (85, 200, 232)
CYAN = SECONDARY  # Backwards-compatible accent used by the Build Synergy renderer.
ON_SURFACE = (243, 241, 255)
ON_MUTED = (167, 169, 194)
ON_SUBTLE = (118, 121, 150)
MYTHIC = (245, 196, 81)
LEGENDARY = (242, 140, 82)
EPIC = (167, 139, 250)
RARE = (96, 165, 250)
SUCCESS = (52, 211, 153)

def gradient_bar(draw: ImageDraw.ImageDraw, width: int, y: int,
                 stops: tuple[tuple[int, int, int], ...],
                 height: int = 4, inset: int = 0) -> None:
    """Draw the thin multicolor accent used by every Stitch screen."""
    span = max(1, width - inset * 2 - 1)
    for x in range(inset, width - inset):
        t = (x - inset) / span
        scaled = t * (len(stops) - 1)
        idx = min(int(scaled), len(stops) - 2)
        local = scaled - idx
        color = tuple(round(stops[idx][c] + (stops[idx + 1][c] - stops[idx][c]) * local)
                      for c in range(3))
        draw.line((x, y, x, y + height - 1), fill=(*color, 230))

def rounded_card(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
                 radius: int = 16, fill: tuple[int, int, int] = SURFACE_CARD,
                 outline: tuple[int, int, int] = OUTLINE, width: int = 2) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


# --- Banner layout primitives (title strip, framed panels, icons, portrait ring) ---

def diamond(draw: ImageDraw.ImageDraw, center: tuple[int, int], radius: int,
            fill=PRIMARY, outline=None) -> None:
    """Small diamond marker used before section titles and on title strips."""
    cx, cy = center
    draw.polygon([(cx, cy - radius), (cx + radius, cy), (cx, cy + radius), (cx - radius, cy)],
                 fill=fill, outline=outline)


def corner_frame(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
                 accent=PRIMARY, fill=SURFACE_LOW, border=OUTLINE,
                 corner: int = 16, accent_width: int = 2) -> None:
    """Thin bordered panel with short L-shaped accents on each corner."""
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=6, fill=fill, outline=border, width=1)
    w = accent_width
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        draw.line((cx, cy, cx + dx * corner, cy), fill=accent, width=w)
        draw.line((cx, cy, cx, cy + dy * corner), fill=accent, width=w)


def icon(draw: ImageDraw.ImageDraw, kind: str, center: tuple[int, int],
         radius: int = 9, color=PRIMARY) -> None:
    """Simple vector glyphs (fonts in slim images have no emoji)."""
    import math
    cx, cy = center
    r = radius
    if kind == "coin":
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=2)
        draw.ellipse((cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2), fill=color)
    elif kind == "shard":
        diamond(draw, center, r, fill=color)
    elif kind == "gem":
        pts = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
               for a in range(30, 390, 60)]
        draw.polygon(pts, outline=color, width=2)
        draw.polygon([(cx, cy - r // 2), (cx + r // 2, cy), (cx, cy + r // 2), (cx - r // 2, cy)],
                     fill=color)
    elif kind == "star":
        pts = []
        for k in range(10):
            rr = r if k % 2 == 0 else r * 0.45
            a = math.radians(-90 + k * 36)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        draw.polygon(pts, fill=color)
    elif kind == "flame":
        draw.ellipse((cx - r * 0.7, cy - r * 0.1, cx + r * 0.7, cy + r), fill=color)
        draw.polygon([(cx - r * 0.7, cy + r * 0.4), (cx, cy - r), (cx + r * 0.7, cy + r * 0.4)],
                     fill=color)
    elif kind == "level":
        for off in (-r // 2, r // 3):
            draw.line((cx - r, cy + off + r // 2, cx, cy + off - r // 2, cx + r, cy + off + r // 2),
                      fill=color, width=2)
    elif kind == "spark":
        draw.polygon([(cx, cy - r), (cx + r * 0.25, cy - r * 0.25), (cx + r, cy),
                      (cx + r * 0.25, cy + r * 0.25), (cx, cy + r), (cx - r * 0.25, cy + r * 0.25),
                      (cx - r, cy), (cx - r * 0.25, cy - r * 0.25)], fill=color)
    elif kind == "pick":
        draw.line((cx - r, cy + r, cx + r * 0.4, cy - r * 0.4), fill=color, width=3)
        draw.arc((cx - r * 0.4, cy - r * 1.4, cx + r * 1.4, cy + r * 0.4), 200, 340,
                 fill=color, width=3)
    elif kind == "book":
        draw.rectangle((cx - r, cy - r * 0.8, cx + r, cy + r * 0.8), outline=color, width=2)
        draw.line((cx, cy - r * 0.8, cx, cy + r * 0.8), fill=color, width=2)
    else:  # "dot" and unknown kinds
        draw.ellipse((cx - r * 0.6, cy - r * 0.6, cx + r * 0.6, cy + r * 0.6), fill=color)


def glow_ring(image, center: tuple[int, int], radius: int,
              color=PRIMARY, inner=SECONDARY, glow: int = 18) -> None:
    """Glowing double ring around a circular portrait (drawn before the portrait)."""
    from PIL import Image, ImageFilter
    cx, cy = center
    pad = glow * 3
    size = (radius + pad) * 2
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = size // 2
    d.ellipse((c - radius - 6, c - radius - 6, c + radius + 6, c + radius + 6),
              outline=(*color, 200), width=10)
    layer = layer.filter(ImageFilter.GaussianBlur(glow / 2))
    d = ImageDraw.Draw(layer)
    d.ellipse((c - radius - 4, c - radius - 4, c + radius + 4, c + radius + 4),
              outline=(*color, 255), width=3)
    d.ellipse((c - radius - 12, c - radius - 12, c + radius + 12, c + radius + 12),
              outline=(*inner, 150), width=1)
    image.alpha_composite(layer, (cx - c, cy - c))
