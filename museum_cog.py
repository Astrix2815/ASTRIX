"theherta": (
        "The Herta",
        ["Into the Unreachable Veil", "Today Is Another Peaceful Day"],
        ["Scholar Lost in Erudition", "Izumo Gensei and Takama Divine Realm"],
        "Genius Society Member #83 who stacks Interpretation across waves to unleash devastating Enhanced Skills.",
    ),
    "tribbie": (
        "Tribbie",
        ["If Time Were a Flower", "Dance! Dance! Dance!"],
        ["Poet of Mourning Collapse", "Bone Collection's Serene Demesne"],
        "Messenger of Janusopolis whose tri-fold zone grants All-Type RES PEN and triggers frequent follow-up bombardments.",
    ),
    "waveflair": (
        "Aventurine • Waveflair",
        ["Inherently Unjust Destiny", "Trend of the Universal Market"],
        ["Knight of Purity Palace", "Broken Keel"],
        "Sun-drenched coastal Preservation variant fortifying allies with layered wager shields and counter-attacks.",
    ),
    "yaoguang": (
        "Yaoguang",
        ["When She Decided to See", "Mushy Shroomy's Adventures"],
        ["Diviner of Distant Reach", "Tengoku@Livestream"],
        "Xianzhou Yuque Seer Strategist whose Bountiful Luck zone supercharges Elation Punchlines and RES PEN.",
    ),
    "yunli": (
        "Yunli",
        ["Dance at Sunset", "On the Fall of an Aeon"],
        ["The Wind-Soaring Valorous", "Duran, Dynasty of Running Wolves"],
        "Zhuming sword prodigy who parries incoming strikes with Intuitive: Cull counter-slashes.",
    ),
    "zhongli": (
        "Zhongli",
        ["Vortex Vanquisher", "Black Tassel"],
        ["Tenacity of the Millelith", "Archaic Petra"],
        "Consultant of Wangsheng Funeral Parlor whose Jade Shield grants near-invulnerability and universal RES shred.",
    ),
    "furina": (
        "Furina",
        ["Splendor of Tranquil Waters", "Fleuve Cendre Ferryman"],
        ["Golden Troupe", "Marechaussee Hunter"],
        "Regina of All Waters whose Salon Solitaire and Fanfare stacks convert team HP fluctuations into massive DMG bonuses.",
    ),
    "neuvillette": (
        "Neuvillette",
        ["Tome of the Eternal Flow", "Prototype Amber"],
        ["Marechaussee Hunter", "Heart of Depth"],
        "Iudex of Fontaine who absorbs Sourcewater Droplets to unleash continuous, sweeping Equitable Judgment hydro torrents.",
    ),
    "arlecchino": (
        "Arlecchino",
        ["Crimson Moon's Semblance", "White Tassel"],
        ["Fragment of Harmonic Whimsy", "Gladiator's Finale"],
        "Fourth of the Fatui Harbingers who converts Bond of Life into scorching Masque of the Red Death normal attacks.",
    ),
    "mavuika": (
        "Mavuika",
        ["A Thousand Blazing Suns", "Serpent Spine"],
        ["Obsidian Codex", "Scroll of the Hero of Cinder City"],
        "Pyro Archon of Natlan who fuels Fighting Spirit through Nightsoul bursts to unleash blazing Flamestrider slashes.",
    ),
    "miyabi": (
        "Hoshimi Miyabi",
        ["Hailstorm Shrine", "Fusion Compiler"],
        ["Branch & Blade Song", "Woodpecker Electro"],
        "Chief of Hollow Special Operations Section 6 wielding Tailless in Frostburn-powered Shimotsuki stances.",
    ),
    "camellya": (
        "Camellya",
        ["Red Spring", "Emerald of Genesis"],
        ["Havoc Eclipse", "Moonlit Clouds"],
        "Black Shores Bloom Bearer spinning in crimson vines to unleash devastating Ephemeral Havoc bursts.",
    ),
    "shorekeeper": (
        "The Shorekeeper",
        ["Stellar Symphony", "Variation"],
        ["Rejuvenating Glow", "Fallacy of No Return"],
        "Guardian of the Black Shores whose Stellarealm heals allies and elevates team-wide CRIT Rate and CRIT DMG.",
    ),
}

# ==================== HELPERS ====================
def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _safe_add_fields(embed: discord.Embed, title: str, lines: list[str], inline: bool = False):
    """Automatically splits field values into <=980 char chunks so Discord never throws HTTP 400 (50035)."""
    if not lines:
        embed.add_field(name=title, value="*None*", inline=inline)
        return
    chunks, buf = [], ""
    for line in lines:
        if len(buf) + len(line) + 1 > 980:
            chunks.append(buf)
            buf = line
        else:
            buf = f"{buf}\n{line}" if buf else line
    if buf:
        chunks.append(buf)
    for i, chunk in enumerate(chunks):
        embed.add_field(name=title if i == 0 else f"{title} ({i + 1})", value=chunk, inline=inline)


def _infer_rarity(slug: str, raw_rarity=None) -> str:
    s = slug.lower()
    for tier in reversed(TIER_ORDER):
        if s in POPULARITY_TIERS.get(tier, set()):
            return tier
    if isinstance(raw_rarity, int) or (isinstance(raw_rarity, str) and raw_rarity.isdigit()):
        r = int(raw_rarity)
        return "Legendary" if r >= 5 else "Epic"
    return "Rare"


# ==================== INTERACTIVE INDEX VIEW (ORIGINAL UI) ====================
class IndexSearchModal(discord.ui.Modal, title="Search Museum Index"):
    query = discord.ui.TextInput(
        label="Search by Name or Character",
        placeholder="e.g. Why Does the Ocean Sing, Sunday, Firefly...",
        required=True,
        max_length=60,
    )

    def __init__(self, view: "MuseumIndexView"):
        super().__init__()
        self.index_view = view

    async def on_submit(self, interaction: discord.Interaction):
        q = self.query.value.strip().lower()
        entries = self.index_view.get_filtered()
        idx = next(
            (i for i, e in enumerate(entries) if q in e["name"].lower() or q in e.get("subtitle", "").lower()),
            None,
        )
        if idx is None:
            return await interaction.response.send_message(
                f"🔍 No entry matching **`{self.query.value}`** found in current filter.",
                ephemeral=True,
            )
        self.index_view.page = idx // self.index_view.per_page
        self.index_view.cursor = idx % self.index_view.per_page
        self.index_view.show_detail = False
        self.index_view._rebuild_controls()
        await interaction.response.edit_message(embed=self.index_view.build_embed(), view=self.index_view)


class IndexSelect(discord.ui.Select):
    def __init__(self, parent_view: "MuseumIndexView"):
        self.parent_view = parent_view
        options = [
            discord.SelectOption(label="Tier: ALL", value="TIER:ALL", emoji="🌈"),
            discord.SelectOption(label="Tier: Mythic", value="TIER:Mythic", emoji="🔴"),
            discord.SelectOption(label="Tier: Legendary", value="TIER:Legendary", emoji="🟡"),
            discord.SelectOption(label="Tier: Epic", value="TIER:Epic", emoji="🟣"),
            discord.SelectOption(label="Tier: Rare", value="TIER:Rare", emoji="🔵"),
            discord.SelectOption(label="Tier: Uncommon", value="TIER:Uncommon", emoji="🟢"),
            discord.SelectOption(label="Tier: Common", value="TIER:Common", emoji="⚪"),
        ]
        entries = parent_view.get_filtered()
        start = parent_view.page * parent_view.per_page
        for i, item in enumerate(entries[start : start + parent_view.per_page]):
            cfg = TIER_CONFIG[item["rarity"]]
            options.append(
                discord.SelectOption(
                    label=f"{item['name']} [{item['game']}]"[:100],
                    value=f"ENTRY:{i}",
                    description=(item.get("subtitle") or item["rarity"])[:100],
                    emoji=cfg["emoji"],
                    default=(i == parent_view.cursor),
                )
            )
        super().__init__(
            placeholder="Pick a Tier or entry below...",
            min_values=1,
            max_values=1,
            options=options[:25],
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.parent_view.user_id:
            return await interaction.response.send_message("This menu belongs to someone else.", ephemeral=True)
        val = self.values[0]
        if val.startswith("TIER:"):
            self.parent_view.tier_filter = val.split(":", 1)[1]
            self.parent_view.page = 0
            self.parent_view.cursor = 0
            self.parent_view.show_detail = False
        elif val.startswith("ENTRY:"):
            self.parent_view.cursor = int(val.split(":", 1)[1])
            self.parent_view.show_detail = False
        self.parent_view._rebuild_controls()
        await interaction.response.edit_message(embed=self.parent_view.build_embed(), view=self.parent_view)


class MuseumIndexView(discord.ui.View):
    SECTIONS = [
        ("Weapons & Light Cones", "⚔️"),
        ("Artifacts & Relics", "🛡️"),
        ("Characters", "👤"),
    ]
    GAMES = ["ALL", "HSR", "GI", "WUWA", "ZZZ", "AE"]

    def __init__(self, cog: "MuseumGame", user_id: int):
        super().__init__(timeout=180)
        self.cog = cog
        self.user_id = user_id
        self.sec_idx = 0
        self.game_idx = 0
        self.tier_filter = "ALL"
        self.page = 0
        self.cursor = 0
        self.per_page = 12
        self.show_detail = False
        self._rebuild_controls()

    def _rebuild_controls(self):
        self.clear_items()
        self.add_item(IndexSelect(self))

        # Row 1: Sections | Search | Game: ALL
        b_sec = discord.ui.Button(label="Sections", emoji="📚", style=discord.ButtonStyle.secondary, row=1)
        b_sec.callback = self.on_sections
        self.add_item(b_sec)

        b_search = discord.ui.Button(label="Search", emoji="🔍", style=discord.ButtonStyle.success, row=1)
        b_search.callback = self.on_search
        self.add_item(b_search)

        b_game = discord.ui.Button(
            label=f"Game: {self.GAMES[self.game_idx]}",
            emoji="🌐",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        b_game.callback = self.on_game
        self.add_item(b_game)

        # Row 2: Prev | Next | View
        b_prev = discord.ui.Button(label="Prev", emoji="◀️", style=discord.ButtonStyle.secondary, row=2)
        b_prev.callback = self.on_prev
        self.add_item(b_prev)

        b_next = discord.ui.Button(label="Next", emoji="▶️", style=discord.ButtonStyle.secondary, row=2)
        b_next.callback = self.on_next
        self.add_item(b_next)

        b_view = discord.ui.Button(
            label="Back" if self.show_detail else "View",
            emoji="🖼️",
            style=discord.ButtonStyle.primary,
            row=2,
        )
        b_view.callback = self.on_view
        self.add_item(b_view)

    def get_filtered(self) -> list[dict]:
        sec_name, _ = self.SECTIONS[self.sec_idx]
        g_filter = self.GAMES[self.game_idx]
        items = [v for v in self.cog.index_entries if v["section"] == sec_name]
        if g_filter != "ALL":
            items = [v for v in items if v["game"] == g_filter]
        if self.tier_filter != "ALL":
            items = [v for v in items if v["rarity"] == self.tier_filter]
        items.sort(key=lambda x: x["name"], reverse=True)
        return items

    def build_embed(self) -> discord.Embed:
        sec_name, sec_emoji = self.SECTIONS[self.sec_idx]
        g_label = self.GAMES[self.game_idx]
        t_label = self.tier_filter
        entries = self.get_filtered()
        total = len(entries)
        total_pages = max(1, (total + self.per_page - 1) // self.per_page)
        self.page = min(self.page, total_pages - 1)

        if total == 0:
            embed = discord.Embed(
                title=f"{sec_emoji} {sec_name} [{g_label} | {t_label}]",
                description="No entries match this filter.",
                color=discord.Color.dark_grey(),
            )
            embed.set_footer(text="Supports .png & .webp in images/<game>/ • Tiers: ⚪ → 🔴")
            return embed

        start = self.page * self.per_page
        slice_items = entries[start : start + self.per_page]
        self.cursor = min(self.cursor, len(slice_items) - 1)

        if self.show_detail:
            item = slice_items[self.cursor]
            cfg = TIER_CONFIG[item["rarity"]]
            embed = discord.Embed(
                title=f"{cfg['emoji']} {item['name']} [{item['game']}]",
                description=(
                    f"*{item.get('lore') or cfg['lore']}*\n\n"
                    f"**Section:** `{item['section']}`\n"
                    f"**Associated:** *{item.get('subtitle', 'Universal')}*"
                ),
                color=cfg["color"],
            )
            embed.add_field(name="Tier", value=f"**{item['rarity']}**", inline=True)
            embed.add_field(name="Coin Multiplier", value=f"**x{cfg['value_bonus']:.2f}**", inline=True)
            if item.get("artifact_key"):
                embed.add_field(name="Restore Command", value=f"`a restore {item['artifact_key']}`", inline=False)
            if item.get("image_url"):
                embed.set_image(url=item["image_url"])
            embed.set_footer(text="Supports .png & .webp in images/<game>/ • Tiers: ⚪ → 🔴")
            return embed

        lines = []
        for idx, it in enumerate(slice_items):
            cfg = TIER_CONFIG[it["rarity"]]
            ptr = "👉" if idx == self.cursor else "•"
            sub = f" — *{it['subtitle']}*" if it.get("subtitle") else ""
            lines.append(f"{ptr} {cfg['emoji']} **{it['name']}** `[{it['game']}]`{sub}")

        embed = discord.Embed(
            title=f"{sec_emoji} {sec_name} [{g_label} | {t_label}]",
            description=(
                f"Total: **{total}** • Game: `{g_label}` • Tier: `{t_label}` • Page **{self.page + 1}/{total_pages}**\n"
                f"Pick a Tier or entry below and press **View**, or press 🔍 **Search** to jump by name."
            ),
            color=discord.Color.gold(),
        )
        _safe_add_fields(embed, f"📜 Entries ({start + 1}–{start + len(slice_items)} of {total})", lines)
        embed.set_footer(text="Supports .png & .webp in images/<game>/ • Tiers: ⚪ → 🔴")
        return embed

    async def _check_owner(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This menu belongs to someone else.", ephemeral=True)
            return False
        return True

    async def on_sections(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        self.sec_idx = (self.sec_idx + 1) % len(self.SECTIONS)
        self.page = 0
        self.cursor = 0
        self.show_detail = False
        self._rebuild_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_search(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        await interaction.response.send_modal(IndexSearchModal(self))

    async def on_game(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        self.game_idx = (self.game_idx + 1) % len(self.GAMES)
        self.page = 0
        self.cursor = 0
        self.show_detail = False
        self._rebuild_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_prev(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        total_pages = max(1, (len(self.get_filtered()) + self.per_page - 1) // self.per_page)
        self.page = (self.page - 1) % total_pages
        self.cursor = 0
        self.show_detail = False
        self._rebuild_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_next(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        total_pages = max(1, (len(self.get_filtered()) + self.per_page - 1) // self.per_page)
        self.page = (self.page + 1) % total_pages
        self.cursor = 0
        self.show_detail = False
        self._rebuild_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_view(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        self.show_detail = not self.show_detail
        self._rebuild_controls()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==================== PAGINATED ACHIEVEMENTS VIEW (FIXES >1024 CHAR ERROR) ====================
class AchievementsView(discord.ui.View):
    def __init__(self, user_id: int, unlocked: list[str], equipped_title: str | None):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.unlocked = set(unlocked)
        self.equipped_title = equipped_title
        self.page = 0
        self.per_page = 6  # 6 per page -> always under ~650 chars, never hits 1024 limit
        self.total_pages = (len(ACHIEVEMENTS) + self.per_page - 1) // self.per_page

    def build_embed(self) -> discord.Embed:
        start = self.page * self.per_page
        chunk = ACHIEVEMENTS[start : start + self.per_page]
        lines = []
        for ach in chunk:
            is_done = ach["id"] in self.unlocked
            status = "✅" if is_done else "🔒"
            eq = " **[EQUIPPED]**" if self.equipped_title == ach["title"] else ""
            lines.append(
                f"{status} {ach['icon']} **{ach['name']}** — Title: `{ach['title']}`{eq}\n"
                f"┗ *{ach['desc']}* | Buff: **{ach['buff_text']}** (`+{ach['reward_coins']:,}🪙`)"
            )

        embed = discord.Embed(
            title=f"🏆 Museum Achievements & Titles ({len(self.unlocked)}/{len(ACHIEVEMENTS)})",
            description="Equip any unlocked title with `a title <title_name>` to activate its passive stat buff!",
            color=discord.Color.gold(),
        )
        _safe_add_fields(embed, f"Page {self.page + 1}/{self.total_pages}", lines)
        return embed

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("This menu belongs to someone else.", ephemeral=True)
        self.page = (self.page - 1) % self.total_pages
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("This menu belongs to someone else.", ephemeral=True)
        self.page = (self.page + 1) % self.total_pages
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==================== MAIN COG: MuseumGame ====================
class MuseumGame(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.save_file = "museum_saves.json"
        self.github_token = os.getenv("GITHUB_TOKEN") or os.getenv("astrix_save")
        self.github_repo = os.getenv("GITHUB_REPO", "")
        self.github_raw = os.getenv("GITHUB_RAW_BASE", "").rstrip("/")
        self.event_channel_id = int(os.getenv("EVENT_CHANNEL_ID", "0"))

        self.artifact_pool: dict[str, dict] = {}
        self.index_entries: list[dict] = []
        self._registry_synced = False

        self._sync_character_registry(force=True)
        self.auto_geode_event_task.start()

    def cog_unload(self):
        self.auto_geode_event_task.cancel()

    # -------------------- DATA PERSISTENCE --------------------
    def _load_saves(self) -> dict:
        if os.path.exists(self.save_file):
            try:
                with open(self.save_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {}

    async def _save_data(self, data: dict):
        with open(self.save_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        if self.github_token and self.github_repo:
            url = f"https://api.github.com/repos/{self.github_repo}/contents/{self.save_file}"
            headers = {
                "Authorization": f"token {self.github_token}",
                "Accept": "application/vnd.github.v3+json",
            }
            try:
                async with aiohttp.ClientSession() as session:
                    sha = None
                    async with session.get(url, headers=headers) as resp:
                        if resp.status == 200:
                            sha = (await resp.json()).get("sha")
                    encoded = base64.b64encode(json.dumps(data, indent=2).encode("utf-8")).decode("utf-8")
                    payload = {"message": "Update museum_saves.json", "content": encoded}
                    if sha:
                        payload["sha"] = sha
                    async with session.put(url, headers=headers, json=payload) as _:
                        pass
            except Exception as e:
                print(f"[GitHub Sync Error]: {e}")

    def _get_player(self, uid: str, data: dict) -> dict:
        if uid not in data or not isinstance(data[uid], dict):
            data[uid] = {
                "started": False,
                "coins": 500,
                "museum_lv": 1,
                "dig_lv": 1,
                "fragments": {},
                "completed": [],
                "displayed": [],
                "stones": {"rough": 1, "astral": 0, "primordial": 0},
                "achievements": [],
                "equipped_title": None,
                "expedition_end": None,
                "expeditions_claimed": 0,
                "stones_cracked": 0,
                "streak": 0,
                "last_daily": None,
                "last_income_claim": datetime.now().isoformat(),
            }
        p = data[uid]
        p.setdefault("stones", {"rough": 0, "astral": 0, "primordial": 0})
        p.setdefault("achievements", [])
        p.setdefault("equipped_title", None)
        p.setdefault("expeditions_claimed", 0)
        p.setdefault("stones_cracked", 0)
        return p

    # -------------------- REGISTRY & IMAGE DISCOVERY --------------------
    def _resolve_image_url(self, game_folder: str, slug: str) -> str | None:
        for ext in ("png", "webp", "jpg"):
            local_path = os.path.join("images", game_folder, f"{slug}.{ext}")
            if os.path.exists(local_path) and self.github_raw:
                return f"{self.github_raw}/images/{game_folder}/{slug}.{ext}"
        if self.github_raw:
            return f"{self.github_raw}/images/{game_folder}/{slug}.png"
        return None

    def _sync_character_registry(self, force: bool = False):
        if self._registry_synced and not force:
            return
        self.artifact_pool.clear()
        self.index_entries.clear()

        weapons_seen: dict[str, dict] = {}
        sets_seen: dict[str, dict] = {}

        # 1. Seed from KNOWN_CHAR_DATA
        for slug, (cname, wpns, sets, lore) in KNOWN_CHAR_DATA.items():
            game = "GI" if slug in ("furina", "neuvillette", "arlecchino", "mavuika", "zhongli") else (
                "ZZZ" if slug == "miyabi" else ("WUWA" if slug in ("camellya", "shorekeeper") else "HSR")
            )
            rarity = _infer_rarity(slug)
            img = self._resolve_image_url(game.lower(), slug)

            self.index_entries.append({
                "name": cname,
                "game": game,
                "section": "Characters",
                "rarity": rarity,
                "subtitle": ", ".join(wpns[:1]),
                "lore": lore,
                "image_url": img,
                "artifact_key": None,
            })

            for idx, w in enumerate(wpns):
                w_rarity = rarity if idx == 0 else ("Epic" if rarity in ("Mythic", "Legendary") else "Rare")
                if w not in weapons_seen:
                    weapons_seen[w] = {
                        "name": w,
                        "game": game,
                        "section": "Weapons & Light Cones",
                        "rarity": w_rarity,
                        "owners": [cname],
                        "lore": f"Signature / recommended armament for {cname}.",
                        "image_url": self._resolve_image_url(game.lower(), _slugify(w)),
                        "artifact_key": w,
                    }
                elif cname not in weapons_seen[w]["owners"]:
                    weapons_seen[w]["owners"].append(cname)

            for s in sets:
                s_rarity = "Legendary" if rarity == "Mythic" else "Epic"
                if s not in sets_seen:
                    sets_seen[s] = {
                        "name": s,
                        "game": game,
                        "section": "Artifacts & Relics",
                        "rarity": s_rarity,
                        "owners": [cname],
                        "lore": f"Relic / Artifact set equipped by {cname}.",
                        "image_url": self._resolve_image_url(game.lower(), _slugify(s)),
                        "artifact_key": s,
                    }
                elif cname not in sets_seen[s]["owners"]:
                    sets_seen[s]["owners"].append(cname)

        # 2. Scan any local *.json character files in repo via glob
        for path in glob.glob("**/*.json", recursive=True):
            base = os.path.basename(path).lower()
            if base in ("museum_saves.json", "package.json", "tsconfig.json"):
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                records = raw if isinstance(raw, list) else (list(raw.values()) if isinstance(raw, dict) else [])
                for rec in records:
                    if not isinstance(rec, dict) or "name" not in rec:
                        continue
                    cname = str(rec["name"])
                    g_code = str(rec.get("game", "HSR")).upper()
                    c_slug = _slugify(cname)
                    rarity = _infer_rarity(c_slug, rec.get("rarity"))

                    if not any(e["name"] == cname and e["section"] == "Characters" for e in self.index_entries):
                        self.index_entries.append({
                            "name": cname,
                            "game": g_code,
                            "section": "Characters",
                            "rarity": rarity,
                            "subtitle": f"{rec.get('element', '')} {rec.get('path', '')}".strip(),
                            "lore": rec.get("title", f"Playable character from {g_code}."),
                            "image_url": rec.get("image") or self._resolve_image_url(g_code.lower(), c_slug),
                            "artifact_key": None,
                        })

                    for idx, w in enumerate(rec.get("weapons", [])):
                        wname = w["name"] if isinstance(w, dict) else str(w)
                        w_rarity = rarity if idx == 0 else "Epic"
                        if wname not in weapons_seen:
                            weapons_seen[wname] = {
                                "name": wname,
                                "game": g_code,
                                "section": "Weapons & Light Cones",
                                "rarity": w_rarity,
                                "owners": [cname],
                                "lore": f"Recommended armament for {cname}.",
                                "image_url": self._resolve_image_url(g_code.lower(), _slugify(wname)),
                                "artifact_key": wname,
                            }
                        elif cname not in weapons_seen[wname]["owners"]:
                            weapons_seen[wname]["owners"].append(cname)

                    for s in rec.get("sets", []):
                        sname = s["name"] if isinstance(s, dict) else str(s)
                        if not sname:
                            continue
                        if sname not in sets_seen:
                            sets_seen[sname] = {
                                "name": sname,
                                "game": g_code,
                                "section": "Artifacts & Relics",
                                "rarity": "Epic",
                                "owners": [cname],
                                "lore": f"Relic / Artifact set from {g_code}.",
                                "image_url": self._resolve_image_url(g_code.lower(), _slugify(sname)),
                                "artifact_key": sname,
                            }
                        elif cname not in sets_seen[sname]["owners"]:
                            sets_seen[sname]["owners"].append(cname)
            except Exception:
                continue

        for wname, info in weapons_seen.items():
            info["subtitle"] = ", ".join(info["owners"])
            self.index_entries.append(info)
            self.artifact_pool[wname] = info

        for sname, info in sets_seen.items():
            info["subtitle"] = ", ".join(info["owners"])
            self.index_entries.append(info)
            self.artifact_pool[sname] = info

        self._registry_synced = True

    # -------------------- ACTIVE TITLE BUFF & ACHIEVEMENT CHECKS --------------------
    def _get_title_buff(self, player: dict) -> tuple[str | None, float]:
        eq = player.get("equipped_title")
        if eq and eq in TITLE_TO_ACH:
            ach = TITLE_TO_ACH[eq]
            if ach["id"] in player.get("achievements", []):
                return ach["buff_type"], float(ach["buff_val"])
        return None, 0.0

    def _evaluate_achievements(self, player: dict) -> list[str]:
        unlocked = set(player.get("achievements", []))
        newly_unlocked = []

        def unlock(aid: str):
            if aid not in unlocked and aid in ACHIEVEMENT_MAP:
                unlocked.add(aid)
                ach = ACHIEVEMENT_MAP[aid]
                player["coins"] += ach["reward_coins"]
                if not player.get("equipped_title"):
                    player["equipped_title"] = ach["title"]
                newly_unlocked.append(
                    f"🏆 **{ach['name']}** (`{ach['title']}`) — +{ach['reward_coins']:,} Coins"
                )

        completed = player.get("completed", [])
        mythic_cnt = sum(
            1 for k in completed if self.artifact_pool.get(k, {}).get("rarity") == "Mythic"
        )
        legendary_cnt = sum(
            1 for k in completed if self.artifact_pool.get(k, {}).get("rarity") == "Legendary"
        )

        if player.get("started"):
            unlock("novice_curator")
        if len(completed) >= 1:
            unlock("first_restoration")
        if len(completed) >= 10:
            unlock("collector_10")
        if len(completed) >= 30:
            unlock("collector_30")
        if legendary_cnt >= 1:
            unlock("legendary_owner")
        if mythic_cnt >= 1:
            unlock("mythic_owner")
        if mythic_cnt >= 5:
            unlock("mythic_5")
        if player.get("expeditions_claimed", 0) >= 10:
            unlock("expedition_10")
        if player.get("streak", 0) >= 7:
            unlock("streak_7")
        if player.get("coins", 0) >= 10000:
            unlock("tycoon_10k")
        if player.get("stones_cracked", 0) >= 10:
            unlock("geode_breaker")

        player["achievements"] = list(unlocked)
        return newly_unlocked

    # -------------------- HOURLY AUTO ARCHAEOLOGICAL GEODE EVENT --------------------
    @tasks.loop(hours=2)
    async def auto_geode_event_task(self):
        data = self._load_saves()
        if self._get_active_event(data):
            return
        if random.random() < 0.45:
            ev_name = random.choice(AUTO_EVENT_NAMES)
            msg = await self.set_global_event(multiplier=2.0, hours=1.0, name=ev_name)
            channel = self.bot.get_channel(self.event_channel_id) if self.event_channel_id else None
            if not channel:
                for g in self.bot.guilds:
                    if g.system_channel and g.system_channel.permissions_for(g.me).send_messages:
                        channel = g.system_channel
                        break
            if channel:
                embed = discord.Embed(
                    title=f"🌋 ARCHAEOLOGICAL GEODE EVENT: {ev_name}!",
                    description=(
                        f"{msg}\n"
                        "• **Primordial Relic Core** (`🌟`) is now unlocked in `a geode` & `a crack`!\n"
                        "• **100% Geode Stone drop** on every expedition claim (`a claim`)!"
                    ),
                    color=discord.Color.orange(),
                )
                await channel.send(embed=embed)

    @auto_geode_event_task.before_loop
    async def _before_auto_event(self):
        await self.bot.wait_until_ready()

    # -------------------- GLOBAL EVENT & GOD-MODE METHODS --------------------
    def _get_active_event(self, data: dict) -> dict | None:
        """Return active global event dict if not expired, else None."""
        ev = data.get("_global_event")
        if not isinstance(ev, dict):
            return None
        ends_at_str = ev.get("ends_at")
        if not ends_at_str:
            return None
        ends_at = datetime.fromisoformat(ends_at_str)
        if datetime.now() >= ends_at:
            return None
        rem = ends_at - datetime.now()
        hrs, rem_sec = divmod(int(rem.total_seconds()), 3600)
        mins, _ = divmod(rem_sec, 60)
        return {
            "name": ev.get("name", "Multiverse Fever"),
            "multiplier": float(ev.get("multiplier", 2.0)),
            "time_left": f"{hrs}h {mins}m",
        }

    async def set_global_event(
        self, multiplier: float, hours: float, name: str = "Multiverse Fever"
    ) -> str:
        data = self._load_saves()
        if multiplier <= 1.0 or hours <= 0:
            data.pop("_global_event", None)
            await self._save_data(data)
            return "🛑 **Global Event Ended.** Drop rates and Coin income returned to normal."

        ends_at = datetime.now() + timedelta(hours=hours)
        data["_global_event"] = {
            "name": name,
            "multiplier": round(multiplier, 2),
            "ends_at": ends_at.isoformat(),
        }
        await self._save_data(data)
        return (
            f"🎉 **Global Event Started: `{name}`!**\n"
            f"• **Bonus:** **x{multiplier:.2f}** Museum Coin Income & Rare+ Drop Luck\n"
            f"• **Duration:** **{hours:g} hour(s)**"
        )

    async def grant_full_unlock(self, uid: str) -> str:
        self._sync_character_registry(force=True)
        data = self._load_saves()
        player = self._get_player(uid, data)

        player["started"] = True
        player["coins"] += 999999
        player["museum_lv"] = max(player["museum_lv"], 20)
        player["dig_lv"] = max(player["dig_lv"], 20)
        player["fragments"] = {}
        player["completed"] = list(self.artifact_pool.keys())
        player["achievements"] = [a["id"] for a in ACHIEVEMENTS]
        player["equipped_title"] = "Mythic Chosen"

        max_slots = player["museum_lv"] + 2
        sorted_best = sorted(
            player["completed"],
            key=lambda n: TIER_ORDER.index(
                self.artifact_pool.get(n, {}).get("rarity", "Common")
            ),
            reverse=True,
        )
        player["displayed"] = sorted_best[:max_slots]

        await self._save_data(data)
        return (
            "👑 **Owner Full-Unlock Complete!**\n"
            f"• **Unlocked Items:** {len(player['completed'])} /"
            f" {len(self.artifact_pool)} (100%)\n"
            f"• **Achievements:** {len(player['achievements'])} /"
            f" {len(ACHIEVEMENTS)} (100%)\n"
            f"• **Museum & Excavation:** Lv.{player['museum_lv']} /"
            f" Lv.{player['dig_lv']}\n"
            f"• **Balance:** {player['coins']:,} Coins"
        )

    @commands.command(name="admin_unlock_all", hidden=True)
    @commands.is_owner()
    async def admin_unlock_all_cmd(
        self, ctx: commands.Context, user: discord.Member = None
    ):
        target = user or ctx.author
        summary = await self.grant_full_unlock(str(target.id))
        await ctx.send(f"Target: {target.mention}\n{summary}", delete_after=15)

    @commands.command(name="admin_event", hidden=True)
    @commands.is_owner()
    async def admin_event_cmd(
        self,
        ctx: commands.Context,
        multiplier: float = 2.0,
        hours: float = 24.0,
        *,
        name: str = "Multiverse Fever",
    ):
        msg = await self.set_global_event(multiplier, hours, name)
        await ctx.send(msg)

    # -------------------- PLAYER COMMANDS --------------------
    @commands.hybrid_command(name="start", description="Activate your Multiverse Museum profile")
    async def start_cmd(self, ctx: commands.Context):
        data = self._load_saves()
        player = self._get_player(str(ctx.author.id), data)
        if player["started"]:
            return await ctx.send("🏛️ Your Museum is already active! Use `a museum` or `a dig` to play.")
        player["started"] = True
        notes = self._evaluate_achievements(player)
        await self._save_data(data)
        await ctx.send(
            "🏛️ **Welcome to the Multiverse Museum!** You received **500 Coins** and **1x 🪨 Rough Geode Stone**.\n"
            + ("\n".join(notes) if notes else "")
        )

    @commands.hybrid_command(name="index", description="Browse Weapons, Light Cones, Artifacts & Characters")
    async def index_cmd(self, ctx: commands.Context):
        self._sync_character_registry()
        view = MuseumIndexView(self, ctx.author.id)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.hybrid_command(name="ach", aliases=["achievements"], description="View all 12 Museum Achievements & Title Buffs")
    async def ach_cmd(self, ctx: commands.Context):
        data = self._load_saves()
        player = self._get_player(str(ctx.author.id), data)
        self._evaluate_achievements(player)
        await self._save_data(data)
        view = AchievementsView(ctx.author.id, player["achievements"], player.get("equipped_title"))
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.hybrid_command(name="title", description="Equip an unlocked Achievement Title for stat buffs")
    async def title_cmd(self, ctx: commands.Context, *, title_name: str = ""):
        data = self._load_saves()
        player = self._get_player(str(ctx.author.id), data)
        unlocked_titles = [
            ACHIEVEMENT_MAP[aid]["title"]
            for aid in player.get("achievements", [])
            if aid in ACHIEVEMENT_MAP
        ]
        if not unlocked_titles:
            return await ctx.send("🔒 You haven't unlocked any Titles yet! Check `a ach`.")

        if not title_name:
            idx = (
                (unlocked_titles.index(player["equipped_title"]) + 1) % len(unlocked_titles)
                if player.get("equipped_title") in unlocked_titles
                else 0
            )
            chosen = unlocked_titles[idx]
        else:
            chosen = next((t for t in unlocked_titles if title_name.lower() in t.lower()), None)
            if not chosen:
                return await ctx.send(f"❌ Title **`{title_name}`** not unlocked. Unlocked: `{', '.join(unlocked_titles)}`")

        player["equipped_title"] = chosen
        ach = TITLE_TO_ACH[chosen]
        await self._save_data(data)
        await ctx.send(f"🎖️ Equipped Title **`{chosen}`** — Active Buff: **{ach['buff_text']}**")

    @commands.hybrid_command(name="geode", aliases=["stones"], description="View your Geode Stones & buy stones for gacha pulls")
    async def geode_cmd(self, ctx: commands.Context, buy_tier: str = ""):
        data = self._load_saves()
        player = self._get_player(str(ctx.author.id), data)
        ev = self._get_active_event(data)

        if buy_tier:
            key = buy_tier.strip().lower()
            if key not in GEODE_STONES:
                return await ctx.send("❌ Valid stones: `rough`, `astral`, `primordial`.")
            st = GEODE_STONES[key]
            if st["event_only"] and not ev:
                return await ctx.send("🔒 **Primordial Relic Core** can only be purchased during an active Geode Event!")
            if player["coins"] < st["cost"]:
                return await ctx.send(f"❌ You need **{st['cost']:,} Coins** (Balance: **{player['coins']:,}**).")
            player["coins"] -= st["cost"]
            player["stones"][key] = player["stones"].get(key, 0) + 1
            await self._save_data(data)
            return await ctx.send(
                f"🛍️ Purchased **1x {st['emoji']} {st['name']}** for **{st['cost']:,} Coins**! Crack it with `a crack {key}`."
            )

        embed = discord.Embed(
            title="💎 Archaeological Geode Gacha & Stone Inventory",
            description=(
                f"Your Stones: 🪨 Rough: **{player['stones'].get('rough', 0)}** | "
                f"💎 Astral: **{player['stones'].get('astral', 0)}** | "
                f"🌟 Primordial: **{player['stones'].get('primordial', 0)}**\n"
                "Buy with `a geode <rough|astral|primordial>` • Crack open with `a crack <type>`"
            ),
            color=discord.Color.purple(),
        )
        for k, st in GEODE_STONES.items():
            lock_tag = " **[EVENT ONLY]**" if st["event_only"] and not ev else ""
            embed.add_field(
                name=f"{st['emoji']} {st['name']} — {st['cost']:,} Coins{lock_tag}",
                value=st["desc"],
                inline=False,
            )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="crack", description="Crack open a Geode Stone for guaranteed Rare+ fragments or full 3/3 relics")
    async def crack_cmd(self, ctx: commands.Context, stone_type: str = ""):
        self._sync_character_registry()
        data = self._load_saves()
        player = self._get_player(str(ctx.author.id), data)
        ev = self._get_active_event(data)

        key = stone_type.strip().lower()
        if not key:
            for cand in ("primordial", "astral", "rough"):
                if player["stones"].get(cand, 0) > 0:
                    key = cand
                    break

        if key not in GEODE_STONES or player["stones"].get(key, 0) <= 0:
            return await ctx.send("❌ You don't have that Geode Stone! Check `a geode`.")

        st = GEODE_STONES[key]
        player["stones"][key] -= 1
        player["stones_cracked"] = player.get("stones_cracked", 0) + 1

        min_idx = TIER_ORDER.index(st["min_tier"])
        allowed_tiers = TIER_ORDER[min_idx:]
        weights = [TIER_CONFIG[t]["weight"] for t in allowed_tiers]
        if ev:
            weights = [w * (ev["multiplier"] if t in ("Legendary", "Mythic") else 1.0) for t, w in zip(allowed_tiers, weights)]

        chosen_tier = random.choices(allowed_tiers, weights=weights, k=1)[0]
        pool = [k for k, v in self.artifact_pool.items() if v["rarity"] == chosen_tier]
        if not pool:
            pool = list(self.artifact_pool.keys())
        item_name = random.choice(pool)
        item = self.artifact_pool[item_name]
        cfg = TIER_CONFIG[item["rarity"]]

        if random.random() < st["full_item_chance"]:
            if item_name not in player["completed"]:
                player["completed"].append(item_name)
                result_line = f"✨ **JACKPOT! Full 3/3 Restoration:** **{item_name}** `[{item['game']}]`!"
            else:
                refund = int(st["cost"] * 0.8)
                player["coins"] += refund
                result_line = f"✨ Duplicate full relic **{item_name}** -> Refunded **+{refund:,} Coins**!"
        else:
            frags = st["bonus_fragments"]
            player["fragments"][item_name] = player["fragments"].get(item_name, 0) + frags
            cur = player["fragments"][item_name]
            result_line = f"🧩 Extracted **+{frags}x [{item_name}] Fragments** (`{cur}/3`)!"

        notes = self._evaluate_achievements(player)
        await self._save_data(data)

        embed = discord.Embed(
            title=f"{st['emoji']} Cracked Open: {st['name']}",
            description=result_line + ("\n\n" + "\n".join(notes) if notes else ""),
            color=cfg["color"],
        )
        if item.get("image_url"):
            embed.set_thumbnail(url=item["image_url"])
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="event", description="Check active Server Geode / Multiverse Event status")
    async def event_cmd(self, ctx: commands.Context):
        data = self._load_saves()
        ev = self._get_active_event(data)
        if not ev:
            return await ctx.send("💤 No active Global Event right now. Events trigger automatically every few hours!")
        await ctx.send(
            f"🌋 **ACTIVE EVENT: `{ev['name']}`** (`x{ev['multiplier']:.2f}` multiplier)\n"
            f"⏳ Time Remaining: **{ev['time_left']}**\n"
            "• **Primordial Relic Core (`🌟`)** unlocked in `a geode`!"
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(MuseumGame(bot))
