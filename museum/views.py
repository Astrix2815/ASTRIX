def _render_clean_team_banner(banner_entries: list[dict]) -> bytes:
  from PIL import Image, ImageDraw, ImageOps

  card_w, card_h = 330, 445
  gap = 18
  pad_x, pad_y = 22, 22
  total_w = pad_x * 2 + card_w * 4 + gap * 3
  total_h = pad_y * 2 + card_h

  canvas = Image.new("RGBA", (total_w, total_h), (17, 16, 24, 255))
  draw = ImageDraw.Draw(canvas)

  f_badge = _load_pil_font(16, bold=True)
  f_title = _load_pil_font(23, bold=True)
  f_sub = _load_pil_font(17, bold=True)
  f_body = _load_pil_font(16, bold=False)

  rarity_colors = {
      "Mythic": (255, 196, 61, 255),
      "Legendary": (113, 104, 232, 255),
      "Epic": (122, 184, 255, 255),
      "Rare": (94, 226, 178, 255),
      "Common": (156, 166, 188, 255),
  }

  for idx in range(4):
    entry = banner_entries[idx] if idx < len(banner_entries) else {"empty": True}
    x0 = pad_x + idx * (card_w + gap)
    y0 = pad_y
    x1 = x0 + card_w
    y1 = y0 + card_h

    is_empty = bool(entry.get("empty"))
    rarity = entry.get("rarity", "Common")
    accent = rarity_colors.get(rarity, rarity_colors["Common"])

    if is_empty:
      draw.rounded_rectangle(
          [x0, y0, x1, y1],
          radius=16,
          fill=(24, 23, 33, 255),
          outline=(46, 45, 64, 255),
          width=2,
      )
      plus_txt = "+"
      slot_txt = f"Slot {idx + 1} • Empty"
      p_box = draw.textbbox((0, 0), plus_txt, font=f_title)
      s_box = draw.textbbox((0, 0), slot_txt, font=f_sub)
      draw.text(
          (x0 + (card_w - (p_box[2] - p_box[0])) // 2, y0 + card_h // 2 - 28),
          plus_txt,
          fill=(110, 114, 138, 255),
          font=f_title,
      )
      draw.text(
          (x0 + (card_w - (s_box[2] - s_box[0])) // 2, y0 + card_h // 2 + 8),
          slot_txt,
          fill=(128, 132, 156, 255),
          font=f_sub,
      )
      continue

    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=16,
        fill=(28, 25, 37, 255),
        outline=accent,
        width=2,
    )

    art_pad = 12
    art_x0 = x0 + art_pad
    art_y0 = y0 + art_pad
    art_w = card_w - art_pad * 2
    art_h = 260

    art_placed = False
    img_path = entry.get("image_path")
    if img_path and os.path.isfile(img_path):
      try:
        with Image.open(img_path) as src:
          rgb_src = src.convert("RGB")
          fitted = ImageOps.fit(
              rgb_src,
              (art_w, art_h),
              method=Image.Resampling.LANCZOS,
              centering=(0.5, 0.2),
          )
          mask = Image.new("L", (art_w, art_h), 0)
          ImageDraw.Draw(mask).rounded_rectangle(
              [0, 0, art_w, art_h], radius=12, fill=255
          )
          canvas.paste(fitted, (art_x0, art_y0), mask)
          art_placed = True
      except Exception:
        art_placed = False

    if not art_placed:
      draw.rounded_rectangle(
          [art_x0, art_y0, art_x0 + art_w, art_y0 + art_h],
          radius=12,
          fill=(38, 36, 52, 255),
      )

    badge_txt = f"SLOT {idx + 1} • {entry.get('game', 'HSR')}"
    b_box = draw.textbbox((0, 0), badge_txt, font=f_badge)
    bw = b_box[2] - b_box[0] + 16
    bh = b_box[3] - b_box[1] + 10
    draw.rounded_rectangle(
        [art_x0 + 8, art_y0 + 8, art_x0 + 8 + bw, art_y0 + 8 + bh],
        radius=7,
        fill=(17, 16, 24, 230),
    )
    draw.text(
        (art_x0 + 16, art_y0 + 12),
        badge_txt,
        fill=accent,
        font=f_badge,
    )

    cur_y = art_y0 + art_h + 12
    max_txt_w = card_w - 26

    for nl in _wrap_text_to_width(
        draw, entry.get("name", ""), f_title, max_txt_w, max_lines=1
    ):
      draw.text((x0 + 13, cur_y), nl, fill=(217, 214, 229, 255), font=f_title)
      cur_y += 28

    arm_name = (entry.get("armament") or "").strip()
    if arm_name:
      for al in _wrap_text_to_width(
          draw, f"⚔ {arm_name}", f_sub, max_txt_w, max_lines=1
      ):
        draw.text((x0 + 13, cur_y), al, fill=(142, 214, 255, 255), font=f_sub)
        cur_y += 23

    ab_desc = (entry.get("ability_desc") or "").strip()
    if ab_desc:
      rem_h = max(0, (y1 - 12) - cur_y)
      max_desc_lines = max(1, min(4, rem_h // 21))
      for dl in _wrap_text_to_width(
          draw, ab_desc, f_body, max_txt_w, max_lines=max_desc_lines
      ):
        draw.text(
            (x0 + 13, cur_y), dl, fill=(186, 184, 206, 255), font=f_body
        )
        cur_y += 21

  out = io.BytesIO()
  canvas.convert("RGB").save(out, format="PNG", optimize=True)
  return out.getvalue()
