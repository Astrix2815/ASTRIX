# ==================== CUSTOM ALIAS LISTENER & COMMANDS ====================

  @commands.Cog.listener()
  async def on_message(self, message: discord.Message):
    if message.author.bot or not message.guild:
      return
    if getattr(message, "_alias_rewritten", False):
      return
    prefixes = ("a ", "A ")
    matched = next((p for p in prefixes if message.content.startswith(p)), None)
    if not matched:
      return
    rest = message.content[len(matched) :].lstrip()
    if not rest:
      return
    parts = rest.split(maxsplit=1)
    cmd_word = parts[0].lower()
    tail = f" {parts[1]}" if len(parts) > 1 else ""

    data = self._load_saves()
    g_map = data.get("_cmd_aliases", {}).get(str(message.guild.id), {})
    target = g_map.get(cmd_word)
    if target:
      message.content = f"{matched}{target}{tail}"
      message._alias_rewritten = True
      await self.bot.process_commands(message)

  @commands.hybrid_command(
      name="alias",
      aliases=["cmdalias"],
      description="Create or manage custom command shortcuts for this server",
  )
  async def alias_cmd(
      self,
      ctx: commands.Context,
      action: str = "",
      arg1: str = "",
      *,
      arg2: str = "",
  ):
    if not ctx.guild:
      return await ctx.send("❌ Command shortcuts only work inside a server.")

    data = self._load_saves()
    all_aliases = data.setdefault("_cmd_aliases", {})
    g_map: dict[str, str] = all_aliases.setdefault(str(ctx.guild.id), {})
    act = action.strip().lower()

    if not act or act == "list":
      if not g_map:
        return await ctx.send(
            "📭 No custom command shortcuts set yet.\n"
            "• Add one: `a alias set <command> <shortcut>` (e.g. `a alias set"
            " progress pro`)\n"
            "• Remove: `a alias del <shortcut>`"
        )
      lines = [f"• `a {v}` → `a {k}`" for k, v in sorted(g_map.items())]
      embed = discord.Embed(
          title="⌨️ Server Custom Command Shortcuts",
          description="\n".join(lines),
          color=discord.Color.blurple(),
      )
      return await ctx.send(embed=embed)

    if (
        not ctx.author.guild_permissions.manage_guild
        and not await self.bot.is_owner(ctx.author)
    ):
      return await ctx.send(
          "❌ You need **Manage Server** permission to edit command shortcuts."
      )

    first = arg1.strip().lower()
    second = arg2.strip().lower()

    if act in ("set", "add"):
      if not first or not second:
        return await ctx.send(
            "❌ Usage: `a alias set <command> <shortcut>` (e.g. `a alias set"
            " progress pro`)."
        )

      first_base = first.split()[0]
      second_base = second.split()[0]

      if self.bot.get_command(first_base) and not self.bot.get_command(
          second_base
      ):
        tgt, sc = first, second
      elif self.bot.get_command(second_base) and not self.bot.get_command(
          first_base
      ):
        tgt, sc = second, first
      else:
        tgt, sc = first, second

      if self.bot.get_command(sc.split()[0]):
        return await ctx.send(
            f"❌ `a {sc}` already exists as a built-in command! Pick another"
            " shortcut."
        )
      if not self.bot.get_command(tgt.split()[0]):
        return await ctx.send(
            f"❌ Target command `a {tgt.split()[0]}` does not exist."
        )

      g_map[sc] = tgt
      await self._save_data(data)
      return await ctx.send(f"✅ Shortcut saved: **`a {tgt}`** → **`a {sc}`**!")

    if act in ("del", "delete", "remove"):
      key_to_del = (
          first
          if first in g_map
          else next((k for k, v in g_map.items() if v == first), "")
      )
      if not key_to_del:
        return await ctx.send(f"❌ Shortcut `{first}` not found.")
      del g_map[key_to_del]
      await self._save_data(data)
      return await ctx.send(f"🗑️ Removed shortcut **`a {key_to_del}`**.")

    return await ctx.send(
        "❌ Valid actions: `list`, `set <command> <shortcut>`, `del <shortcut>`."
    )
