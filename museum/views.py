class PullBannerView(discord.ui.View):

  SINGLE_COST = 250
  PITY_CAP = 10

  def __init__(
      self,
      cog=None,
      user_id: int | str = 0,
      results: list[dict | str] | None = None,
      title: str = "✨ Astral Pull Showcase",
      description: str = "",
  ):
    super().__init__(timeout=300)
    self.cog = cog
    self.uid = str(user_id)
    self.results = list(results or [])
    self.title = title
    self.description = description
    self.show_banner = True

  async def _check_owner(self, interaction: discord.Interaction) -> bool:
    if self.uid and self.uid != "0" and str(interaction.user.id) != self.uid:
      await interaction.response.send_message(
          "❌ This pull banner belongs to another curator.", ephemeral=True
      )
      return False
    return True

  def _normalized_entries(self) -> list[dict]:
    pool = getattr(self.cog, "artifact_pool", {}) or {} if self.cog else {}
    raw_base = (
        (getattr(self.cog, "github_raw", "") or "").strip().rstrip("/")
        if self.cog
        else ""
    )
    if not raw_base:
      raw_base = (
          f"https://raw.githubusercontent.com/{GITHUB_OWNER_REPO}/{GITHUB_BRANCH}"
      )

    out = []
    for entry in self.results:
      if isinstance(entry, str):
        clean_name = re.sub(r"\s*\(.*?\)\s*$", "", entry).strip()
        raw_name = clean_name if clean_name in pool else entry
        info = pool.get(raw_name, {})
        name = raw_name or entry
        tag = ""
      elif isinstance(entry, dict):
        name = entry.get("name") or entry.get("item") or "Unknown"
        info = {**pool.get(name, {}), **entry}
        tag = str(info.get("tag") or "")
      else:
        continue

      game = str(info.get("game") or "HSR")
      sec = str(info.get("section") or "").lower()
      loc = info.get("local_image") or _find_image_file_by_stems(name, game)
      img_url = info.get("image_url")
      if not img_url and name:
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        folder = (
            "images/hsr/lightcone"
            if (game.lower() == "hsr" and ("cone" in sec or "weapon" in sec))
            else f"images/{game.lower()}/character"
        )
        img_url = f"{raw_base}/{folder}/{quote(f'{slug}.png')}"

      rarity = info.get("rarity", "Common")
      emoji = info.get("emoji") or TIER_CONFIG.get(rarity, TIER_CONFIG["Common"])["emoji"]

      out.append({
          "name": name,
          "game": game,
          "rarity": rarity,
          "emoji": emoji,
          "tag": tag,
          "local_image": loc,
          "image_url": img_url,
      })
    return out

  def build_payload(self) -> tuple[discord.Embed, list[discord.File]]:
    entries = self._normalized_entries()
    desc_parts = []
    if self.description:
      desc_parts.append(self.description)
    if entries:
      summary = []
      for it in entries[:10]:
        em = it.get("emoji") or TIER_CONFIG.get(
            it.get("rarity", "Common"), TIER_CONFIG["Common"]
        )["emoji"]
        tag_str = f" `{it['tag']}`" if it.get("tag") else ""
        summary.append(f"{em} **{it['name']}** `[{it['game']}]`{tag_str}")
      desc_parts.append("\n".join(summary))

    embed = discord.Embed(
        title=self.title,
        description=(
            "\n\n".join(desc_parts)
            if desc_parts
            else (
                "*No items yet.* Use `a pull 1`, `a pull 10`, `a pull 50`, or"
                " `a pull <1-100>` (250 Coins/pull)."
            )
        ),
        color=discord.Color.gold(),
    )
    files: list[discord.File] = []
    if self.show_banner and entries:
      try:
        png_bytes = _render_pull_showcase(entries, self.title)
        files.append(
            discord.File(io.BytesIO(png_bytes), filename="pull_banner.png")
        )
        embed.set_image(url="attachment://pull_banner.png")
      except Exception:
        pass
    return embed, files

  @discord.ui.button(
      label="Toggle Banner", style=discord.ButtonStyle.secondary, emoji="🖼️"
  )
  async def btn_toggle_banner(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not await self._check_owner(interaction):
      return
    if not interaction.response.is_done():
      await interaction.response.defer()
    self.show_banner = not self.show_banner
    emb, fls = await asyncio.to_thread(self.build_payload)
    await interaction.message.edit(embed=emb, attachments=fls, view=self)
