"""Generate the ASTRIX UI artwork (original, procedurally drawn).

Run:  python tools/make_ui_assets.py
Output: assets/ui/banner_<name>.png (1000x280) and assets/ui/emblem_<name>.png (256x256)
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "ui")
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
BG_TOP, BG_BOT = (14, 15, 27), (30, 26, 52)

BANNERS = {
    "help": ("FIELD GUIDE", "Every command, every world", (155, 123, 255)),
    "shop": ("ASTRAL SHOP", "Passes, boosts and relics", (212, 175, 55)),
    "profile": ("CURATOR PROFILE", "Your identity across the multiverse", (85, 200, 232)),
    "achievements": ("HALL OF MILESTONES", "Titles earned, legends written", (240, 160, 48)),
}
EMBLEMS = {"index": (8, (155, 123, 255)), "unlock": (6, (85, 200, 232)), "museum": (4, (212, 175, 55))}


def font(size, bold=False, serif=False):
  name = ("DejaVuSerif-Bold.ttf" if serif else ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"))
  return ImageFont.truetype(FONT_DIR + name, size)


def gradient(w, h):
  img = Image.new("RGB", (w, h))
  d = ImageDraw.Draw(img)
  for y in range(h):
    t = y / (h - 1)
    d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
  return img


def stars(img, seed, n=90):
  rnd = random.Random(seed)
  d = ImageDraw.Draw(img, "RGBA")
  for _ in range(n):
    x, y, r = rnd.randrange(img.width), rnd.randrange(img.height), rnd.choice((1, 1, 1, 2))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 230, 255, rnd.randrange(40, 150)))


def astrolabe(img, cx, cy, radius, color):
  glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
  g = ImageDraw.Draw(glow)
  for i, f in enumerate((1.0, 0.78, 0.56, 0.34)):
    r = int(radius * f)
    g.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color + (170 - i * 30,), width=2 if i else 3)
  for k in range(12):
    a = k * math.pi / 6
    g.line([cx + math.cos(a) * radius * 0.34, cy + math.sin(a) * radius * 0.34,
            cx + math.cos(a) * radius, cy + math.sin(a) * radius], fill=color + (70,), width=1)
  g.polygon([(cx, cy - 16), (cx + 11, cy), (cx, cy + 16), (cx - 11, cy)], fill=color + (230,))
  blur = glow.filter(ImageFilter.GaussianBlur(5))
  img.paste(blur, (0, 0), blur)
  img.paste(glow, (0, 0), glow)


def frame(img, color):
  d = ImageDraw.Draw(img, "RGBA")
  w, h = img.size
  d.rectangle([8, 8, w - 9, h - 9], outline=color + (150,), width=2)
  for sx, sy in ((8, 8), (w - 9, 8), (8, h - 9), (w - 9, h - 9)):
    dx, dy = (1 if sx < w / 2 else -1), (1 if sy < h / 2 else -1)
    d.line([sx, sy, sx + 34 * dx, sy], fill=color + (255,), width=4)
    d.line([sx, sy, sx, sy + 34 * dy], fill=color + (255,), width=4)


def banner(name, title, sub, color):
  w, h = 1000, 280
  img = gradient(w, h).convert("RGBA")
  stars(img, hash(name) & 0xFFFF)
  astrolabe(img, w - 190, h // 2, 120, color)
  frame(img, color)
  d = ImageDraw.Draw(img)
  d.text((56, 70), "✦ ASTRIX", font=font(20, True), fill=color + (255,))
  d.text((56, 104), title, font=font(52, serif=True), fill=(244, 241, 255))
  d.line([56, 180, 330, 180], fill=color + (255,), width=3)
  d.polygon([(330, 174), (340, 180), (330, 186), (320, 180)], fill=color + (255,))
  d.text((56, 196), sub, font=font(22), fill=(167, 169, 194))
  img.convert("RGB").save(os.path.join(OUT, f"banner_{name}.png"), optimize=True)


def emblem(name, nodes, color):
  s = 256
  img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
  d = ImageDraw.Draw(img)
  d.rounded_rectangle([4, 4, s - 5, s - 5], radius=44, fill=(20, 21, 38, 255), outline=color + (255,), width=4)
  c = s // 2
  d.ellipse([c - 82, c - 82, c + 82, c + 82], outline=color + (200,), width=3)
  d.ellipse([c - 52, c - 52, c + 52, c + 52], outline=color + (120,), width=2)
  for k in range(nodes):
    a = k * 2 * math.pi / nodes - math.pi / 2
    x, y = c + math.cos(a) * 82, c + math.sin(a) * 82
    d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=color + (255,))
    d.line([c + math.cos(a) * 52, c + math.sin(a) * 52, x, y], fill=color + (110,), width=2)
  d.polygon([(c, c - 26), (c + 18, c), (c, c + 26), (c - 18, c)], fill=color + (255,))
  img.save(os.path.join(OUT, f"emblem_{name}.png"), optimize=True)


if __name__ == "__main__":
  os.makedirs(OUT, exist_ok=True)
  for n, (t, s, c) in BANNERS.items():
    banner(n, t, s, c)
  for n, (k, c) in EMBLEMS.items():
    emblem(n, k, c)
  print("ok", sorted(os.listdir(OUT)))
