"""Shared Stitch-derived visual primitives for ASTRIX Discord panels.

The HTML files in ASTRIX_STITCH_UI are design references. Discord cannot render
those pages as live HTML, so this module exposes the same visual language to the
Pillow renderers used by the bot.
"""
from __future__ import annotations

from PIL import ImageDraw

SURFACE = (11, 14, 20)
SURFACE_LOW = (17, 22, 34)
SURFACE_CARD = (22, 28, 44)
SURFACE_ELEVATED = (30, 38, 59)
SURFACE_SLOT = (13, 17, 26)
OUTLINE = (39, 49, 73)
OUTLINE_SUBTLE = (29, 37, 56)
PRIMARY = (230, 184, 92)
SECONDARY = (92, 225, 230)
ON_SURFACE = (241, 245, 249)
ON_MUTED = (148, 163, 184)
ON_SUBTLE = (138, 153, 176)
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
