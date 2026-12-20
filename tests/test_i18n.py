import unittest
import ast
import json
import re
from pathlib import Path
from unittest.mock import patch

from museum import i18n
from museum.i18n import localize_embed, localize_view, localize_modal, ui_text, translate_catalog_description


class FakeEmbed:
    __slots__ = ("title", "description", "_fields", "_footer", "_author")

    def __init__(self):
        self.title = "My Collection"
        self.description = "Browse characters, armaments and relics"
        self._fields = [{"name": "Characters", "value": "No entries found."}]
        self._footer = {"text": "Page"}
        self._author = {"name": "Curator Profile"}


class FakeOption:
    def __init__(self, label, description=None):
        self.label = label
        self.description = description


class FakeSelect:
    def __init__(self):
        self.custom_id = "astrix:section"
        self.label = "Search"
        self.placeholder = "Choose an ASTRIX destination..."
        self.options = [FakeOption("Characters", "Browse characters, armaments and relics")]


class FakeTextDisplay:
    def __init__(self, content):
        self.content = content
        self.children = []


class FakeContainer:
    def __init__(self, children):
        self.children = children


class FakeView:
    def __init__(self):
        self.children = [
            FakeSelect(),
            FakeContainer([
                FakeTextDisplay("Character Selection"),
                FakeTextDisplay("ARCHIVE CONTROLS"),
            ]),
        ]


class LocalizationTests(unittest.TestCase):
    def test_index_and_museum_controls_are_localized_in_all_active_languages(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "Search Museum Index by Name",
            "Search your exhibition",
            "Sort: A–Z",
            "Sort: Z–A",
            "Exhibit Type / Alphabetical Sort...",
            "Choose Index category...",
            "Show all games",
            "Filter by Rarity...",
            "Clear Search",
            "Clear Filters",
            "Select an entry on this page to inspect...",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    translated = ui_text(locale, phrase)
                    self.assertTrue(translated.strip())
                    self.assertNotEqual(translated, phrase)

    def test_all_weapon_catalog_descriptions_exist_in_all_locales(self):
        source = json.loads(
            (Path(__file__).resolve().parents[1] / "museum" / "data" / "weapon_descriptions.json")
            .read_text(encoding="utf-8")
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            pack = i18n._load_catalog_localization_pack(locale)
            for game, records in source.get("games", {}).items():
                for weapon in records.values():
                    description = str(weapon.get("description") or "").strip()
                    if description:
                        with self.subTest(locale=locale, game=game, weapon=weapon.get("name")):
                            self.assertTrue(pack.get(description), "Missing translated weapon description")

    def test_all_curated_character_descriptions_exist_in_all_locales(self):
        from museum.catalog import CHARACTER_DESCRIPTIONS
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            pack = i18n._load_catalog_localization_pack(locale)
            for character, description in CHARACTER_DESCRIPTIONS.items():
                with self.subTest(locale=locale, character=character):
                    self.assertTrue(pack.get(description), "Missing translated character description")


    def test_generated_catalog_fallback_copy_is_localized(self):
        cases = (
            ("A verified in-game description is not available for this item yet.",
             "Hiện chưa có mô tả gốc trong trò chơi đã được xác minh cho vật phẩm này."),
            ("Restorable HSR entry.", None),
            ("Curio set equipped by Acheron.", None),
            ("Curio set from HSR.", None),
            ("Playable character from HSR.", None),
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source, vietnamese_expected in cases:
                with self.subTest(locale=locale, source=source):
                    translated = ui_text(locale, source)
                    self.assertNotEqual(translated, source)
                    if "Acheron" in source:
                        self.assertIn("Acheron", translated)
                    if "HSR" in source:
                        self.assertIn("HSR", translated)
            self.assertEqual(ui_text("vi", cases[0][0]), "Hiện chưa có mô tả gốc trong trò chơi đã được xác minh cho vật phẩm này.")


    def test_default_registry_fallback_lore_exists_in_all_locales(self):
        from museum.cog import _default_registry
        _, entries = _default_registry()
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            pack = i18n._load_catalog_localization_pack(locale)
            for entry in entries:
                lore = str(entry.get("lore") or "").strip()
                if lore:
                    with self.subTest(locale=locale, item=entry.get("name")):
                        self.assertTrue(pack.get(lore), "Missing translated fallback lore")


    def test_player_language_selector_exposes_all_recognized_locales(self):
        expected = {"en", "vi", "ja", "zh-CN", "ko", "hi", "es", "fr", "de"}
        self.assertEqual(set(i18n.LANGUAGES), expected)
        for code in expected:
            with self.subTest(language=code):
                self.assertEqual(i18n.normalize_language(code), code)
                self.assertIn("native", i18n.LANGUAGES[code])
                self.assertIn("title", i18n.TEXT[code])

    def test_language_picker_only_exposes_complete_ui_packs(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        self.assertEqual(
            SELECTABLE_LANGUAGE_CODES, ("en", "vi", "ja", "zh-CN", "hi", "ko")
        )
        self.assertTrue(set(SELECTABLE_LANGUAGE_CODES).issubset(i18n.LANGUAGES))
        from museum.views import LanguageSettingsView
        view = LanguageSettingsView(None, "test-user", "en")
        self.assertEqual(
            {option.value for option in view.children[0].options},
            set(SELECTABLE_LANGUAGE_CODES),
        )
        view._rebuild_select()
        self.assertEqual(
            {option.value for option in view.children[0].options},
            set(SELECTABLE_LANGUAGE_CODES),
        )

    def test_help_center_copy_is_complete_for_every_active_language(self):
        from museum.help_i18n import HELP_PHRASES, help_text
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        active = set(SELECTABLE_LANGUAGE_CODES) - {"en"}
        self.assertEqual(set(HELP_PHRASES), active)
        key_sets = [set(HELP_PHRASES[locale]) for locale in sorted(active)]
        self.assertTrue(key_sets)
        self.assertTrue(all(keys == key_sets[0] for keys in key_sets[1:]))
        for locale in active:
            for source, translated in HELP_PHRASES[locale].items():
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(translated.strip())
                    self.assertNotEqual(translated, source)

        self.assertEqual(
            help_text("zh-CN", "Choose a module. Each row explains what it does; use the button on the right to open it."),
            "请选择一个模块。每一行都会说明其用途，点击右侧按钮即可打开。",
        )
        self.assertEqual(
            help_text("zh-CN", "🌱 01 / Start & Daily"),
            "🌱 01 / 入门与每日",
        )
        self.assertEqual(
            help_text("zh-CN", "Open the Honkai: Star Rail character image archive."),
            "打开 Honkai: Star Rail 角色图片档案。",
        )
        self.assertEqual(
            help_text("zh-CN", "⚔️ Build & Weapon Archive"),
            "⚔️ 配装与武装档案",
        )
        self.assertEqual(
            help_text("zh-CN", "Character Build Directory"),
            "角色配装目录",
        )

    def test_every_help_category_and_command_description_has_localized_copy(self):
        from museum.help_i18n import help_text

        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root / "bot.py").read_text(encoding="utf-8"))
        help_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "HelpMenuView"
        )
        assignments = {
            target.id: ast.literal_eval(node.value)
            for node in help_class.body
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name)
            and target.id in {"MUSEUM_CATEGORIES", "MUSEUM_COMMANDS"}
        }
        sources = []
        for _key, title, _emoji, description in assignments["MUSEUM_CATEGORIES"]:
            sources.extend((title, description))
        for commands in assignments["MUSEUM_COMMANDS"].values():
            for _command_label, description, _command_name, _runnable in commands:
                sources.append(description)

        from museum.language_policy import SELECTABLE_LANGUAGE_CODES
        for locale in set(SELECTABLE_LANGUAGE_CODES) - {"en"}:
            for source in sources:
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(
                        help_text(locale, source, ui_text),
                        source,
                        "Help Center copy fell back to English",
                    )

    def test_shop_view_sends_localized_initial_embed_and_controls(self):
        from museum.views import MuseumShopView

        player = {
            "coins": 1000, "astral_shards": 20, "language": "vi",
            "owned_items": [], "consumables": {}, "item_toggles": {},
        }

        class FakeShopCog:
            def _load_saves(self):
                return {}

            def _get_player(self, uid, data):
                return player

            def _item_toggle_default(self, item_id):
                return False

            def _shard_key(self):
                return "astral_shards"

        view = MuseumShopView(FakeShopCog(), 123, player)
        embed = view.build_embed()
        self.assertIn("Chợ tuyển chọn", embed.description)
        self.assertNotIn("A curated marketplace", embed.description)
        self.assertNotEqual(view.children[0].placeholder, "Choose a Pass, Buff, or Item...")


    def test_shop_transaction_feedback_is_localized_for_all_locales(self):
        samples = (
            "❌ You don't own this item yet.",
            "❌ Cannot use this item directly.",
            "❌ Out of **Fissure Beacon**.",
            "🔁 **Auto Curate** is now **ON**.",
            "❌ Need **1,000 Coins** for **Auto Curate** (Balance: **100**).",
            "🎉 Purchased **🛠️ Auto Curate**!",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source in samples:
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(ui_text(locale, source), source)

    def test_catalog_description_uses_prebuilt_pack_without_network(self):
        source = "A wandering swordswoman"
        source_key = i18n._catalog_source_key(source)
        i18n._CATALOG_TRANSLATION_CACHE.clear()
        with patch(
            "museum.i18n._load_catalog_localization_pack",
            side_effect=lambda locale: (
                {source_key: "Một nữ kiếm sĩ lang thang"} if locale == "vi" else {}
            ),
        ) as loader:
            first = translate_catalog_description("vi", source)
            second = translate_catalog_description("vi", source)
            self.assertEqual(translate_catalog_description("ja", source), source)
            self.assertEqual(translate_catalog_description("en", source), source)
        self.assertEqual(first, "Một nữ kiếm sĩ lang thang")
        self.assertEqual(second, first)
        loader.assert_any_call("vi")
        loader.assert_any_call("ja")
        self.assertEqual(loader.call_count, 2)

    def test_catalog_description_falls_back_to_english_when_pack_missing(self):
        i18n._CATALOG_TRANSLATION_CACHE.clear()
        with patch("museum.i18n._load_catalog_localization_pack", return_value={}):
            source = "A verified original description."
            self.assertEqual(translate_catalog_description("zh-CN", source), source)


    def test_static_discord_control_copy_is_localized_for_every_locale(self):
        root = Path(__file__).resolve().parents[1]
        pattern = re.compile(
            r"""(?:label|placeholder|title|description|content)\s*=\s*["']([^"'\n]{3,140})["']|"""
            r"""(?:TextDisplay|Button|SelectOption|TextInput|Embed)\s*\(\s*["']([^"'\n]{3,140})["']"""
        )
        sources = ["bot.py"] + [
            str(path.relative_to(root))
            for path in sorted((root / "museum").glob("*.py"))
        ]
        candidates = set()
        for relative in sources:
            source = (root / relative).read_text(encoding="utf-8")
            for match in pattern.finditer(source):
                value = match.group(1) or match.group(2)
                if not value or not value.strip() or re.fullmatch(r"(?:\\[nrt])+", value) or value.startswith("astrix") or value == "A–Z" or re.fullmatch(r"[0-9 /.-]+", value):
                    continue
                candidates.add(value)
        missing = []
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source in sorted(candidates):
                if ui_text(locale, source) == source:
                    missing.append((locale, source))
        self.assertEqual(missing, [], "Untranslated static Discord UI copy: " + repr(missing))

    def test_progression_sync_description_is_translated_for_all_locales(self):
        phrase = "Audit and reconcile progression roles in this server"
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, phrase), phrase)

    def test_build_search_help_is_fully_translated(self):
        title = ui_text("vi", "⌕ Browse & search")
        description = ui_text(
            "vi",
            "Run a game command without a name to browse its local image roster. "
            "Press Search to filter by a full or partial name; spelling suggestions "
            "are shown for close matches. Add a character name to open its saved build image.",
        )
        self.assertEqual(title, "⌕ Duyệt và tìm kiếm")
        self.assertNotIn("Press Search", description)
        self.assertNotIn("Browse", description)
        self.assertIn("Tìm kiếm", description)

    def test_real_discord_layout_view_text_display_is_localized(self):
        import discord
        view = discord.ui.LayoutView()
        text_display = discord.ui.TextDisplay("Character Selection")
        view.add_item(discord.ui.Container(text_display))
        localize_view(view, "vi")
        self.assertEqual(text_display.content, "Chọn nhân vật")
        localize_view(view, "en")
        self.assertEqual(text_display.content, "Character Selection")

    def test_components_v2_labels_translate_for_every_supported_locale(self):
        expected = {
            "vi": "Chọn nhân vật",
            "ja": "キャラクター選択",
            "zh-CN": "角色选择",
            "hi": "पात्र चुनें",
        }
        for locale, translated in expected.items():
            view = FakeView()
            localize_view(view, locale)
            self.assertEqual(view.children[1].children[0].content, translated)
            self.assertEqual(ui_text(locale, "Acheron"), "Acheron")

    def test_embed_can_switch_locale_back_to_english(self):
        original = FakeEmbed()
        localized = localize_embed(original, "vi")
        self.assertEqual(localized.title, "Bộ sưu tập của tôi")
        self.assertEqual(localized._fields[0]["name"], ui_text("vi", "Characters"))
        restored = localize_embed(localized, "en")
        self.assertEqual(restored.title, original.title)
        self.assertEqual(restored.description, original.description)
        self.assertEqual(restored._fields, original._fields)

    def test_nested_components_v2_text_is_localized_and_reversible(self):
        view = FakeView()
        localize_view(view, "vi")
        self.assertEqual(view.children[1].children[0].content, "Chọn nhân vật")
        self.assertEqual(view.children[1].children[1].content, "ĐIỀU KHIỂN DANH MỤC")
        localize_view(view, "en")
        self.assertEqual(view.children[1].children[0].content, "Character Selection")
        self.assertEqual(view.children[1].children[1].content, "ARCHIVE CONTROLS")

    def test_view_can_switch_locale_back_to_english(self):
        view = FakeView()
        localize_view(view, "vi")
        self.assertEqual(view.children[0].label, "Tìm kiếm")
        self.assertEqual(view.children[0].options[0].label, ui_text("vi", "Characters"))
        localize_view(view, "en")
        self.assertEqual(view.children[0].label, "Search")
        self.assertEqual(view.children[0].placeholder, "Choose an ASTRIX destination...")
        self.assertEqual(view.children[0].options[0].label, "Characters")
        self.assertEqual(view.children[1].children[0].content, "Character Selection")


    def test_cross_command_ui_copy_is_localized_in_all_five_languages(self):
        cases = {
            "vi": {
                "Search your exhibition": "Tìm kiếm khu trưng bày",
                "Search Inventory": "Tìm trong túi đồ",
                "Filter by Game...": "Lọc theo trò chơi...",
                "Choose inventory category...": "Chọn danh mục túi đồ...",
                "Help Center": "Trung tâm trợ giúp",
                "Open Interactive Hub": "Mở Trung tâm tương tác",
                "Search Collection": "Tìm bộ sưu tập",
                "Compact view": "Chế độ thu gọn",
            },
            "ja": {
                "Search your exhibition": "展示品を検索",
                "Search Inventory": "インベントリを検索",
                "Filter by Game...": "ゲームで絞り込む...",
                "Choose inventory category...": "インベントリカテゴリを選択...",
                "Help Center": "ヘルプセンター",
                "Open Interactive Hub": "インタラクティブハブを開く",
                "Search Collection": "コレクションを検索",
                "Compact view": "コンパクト表示",
            },
            "zh-CN": {
                "Search your exhibition": "搜索展品",
                "Search Inventory": "搜索背包",
                "Filter by Game...": "按游戏筛选...",
                "Choose inventory category...": "选择背包类别...",
                "Help Center": "帮助中心",
                "Open Interactive Hub": "打开交互中心",
                "Search Collection": "搜索收藏",
                "Compact view": "紧凑视图",
            },
            "hi": {
                "Search your exhibition": "अपनी प्रदर्शनी खोजें",
                "Search Inventory": "इन्वेंटरी खोजें",
                "Filter by Game...": "गेम के अनुसार फ़िल्टर करें...",
                "Choose inventory category...": "इन्वेंटरी श्रेणी चुनें...",
                "Help Center": "सहायता केंद्र",
                "Open Interactive Hub": "इंटरैक्टिव हब खोलें",
                "Search Collection": "संग्रह खोजें",
                "Compact view": "संक्षिप्त दृश्य",
            },
            "ko": {
                "Search your exhibition": "전시품 검색",
                "Search Inventory": "인벤토리 검색",
                "Filter by Game...": "게임별 필터...",
                "Choose inventory category...": "인벤토리 카테고리 선택...",
                "Help Center": "도움말 센터",
                "Open Interactive Hub": "인터랙티브 허브 열기",
                "Search Collection": "컬렉션 검색",
                "Compact view": "간략 보기",
            },
        }
        for locale, phrases in cases.items():
            for source, expected in phrases.items():
                with self.subTest(locale=locale, source=source):
                    self.assertEqual(ui_text(locale, source), expected)
        # Player-generated names and titles must remain untouched.
        for locale in cases:
            self.assertEqual(ui_text(locale, "Mythic Chosen"), "Mythic Chosen")


    def test_accessibility_pager_footer_templates_are_localized(self):
        expected = {
            "vi": ("Trang 2/3", "Đang hiển thị 9-16/19"),
            "ja": ("ページ 2/3", "9-16/19 件を表示"),
            "zh-CN": ("第 2/3 页", "显示 9-16/19"),
            "hi": ("पृष्ठ 2/3", "9-16/19 दिखाए जा रहे हैं"),
            "ko": ("페이지 2/3", "9-16/19개 표시 중"),
        }
        for locale, (page, shown) in expected.items():
            with self.subTest(locale=locale):
                self.assertEqual(ui_text(locale, "Page 2 of 3"), page)
                self.assertEqual(ui_text(locale, "Showing 9-16/19"), shown)

    def test_owner_panel_labels_are_localized(self):
        expected = {
            "vi": "Bảng điều khiển bí mật của chủ sở hữu",
            "ja": "オーナー専用シークレットコントロールパネル",
            "zh-CN": "所有者专用秘密控制面板",
            "hi": "गुप्त मालिक नियंत्रण पैनल",
            "ko": "소유자 전용 비밀 제어 패널",
        }
        for locale, translated in expected.items():
            with self.subTest(locale=locale):
                self.assertIn(translated, ui_text(locale, "🔐 ASTRIX — Secret Owner Control Panel"))
                self.assertEqual(ui_text(locale, "Mythic Chosen"), "Mythic Chosen")


    def test_multiline_help_command_descriptions_translate_without_changing_syntax(self):
        embed = FakeEmbed()
        embed._fields = [{
            "name": "Commands",
            "value": (
                "`a start` — Create your Curator profile\n"
                "`a daily` — Claim daily rewards"
            ),
            "inline": False,
        }]
        localized = localize_embed(embed, "vi")
        self.assertIn("`a start`", localized._fields[0]["value"])
        self.assertIn("Tạo hồ sơ Giám tuyển", localized._fields[0]["value"])
        self.assertIn("`a daily`", localized._fields[0]["value"])
        self.assertIn("Nhận phần thưởng hằng ngày", localized._fields[0]["value"])
        self.assertIn("Create your Curator profile", embed._fields[0]["value"])


    def test_arcade_resume_label_is_translated_in_all_active_locales(self):
        expected = {
            "vi": "Tiếp tục phiên",
            "ja": "セッションを再開",
            "zh-CN": "继续当前会话",
            "hi": "सत्र फिर से शुरू करें",
            "ko": "세션 재개",
        }
        for locale, translated in expected.items():
            with self.subTest(locale=locale):
                self.assertEqual(ui_text(locale, "Resume Session"), translated)

if __name__ == "__main__":
    unittest.main()


class AuxiliaryCommandLocalizationTests(unittest.TestCase):
    def test_team_and_cooldown_feedback_are_translated_in_all_locales(self):
        samples = (
            "❌ Museum module is not loaded yet.",
            "❌ Slot must be between **1** and **4**.",
            "❌ Unknown character `Firefly`.",
            "❌ Unknown armament `Whereabouts Should Dreams Rest`.",
            "❌ You haven't restored **Firefly** (`3/3`) yet!",
            "✅ Set **Slot 2** to **Firefly**!",
            "⚔️ Equipped **Whereabouts Should Dreams Rest** onto **Firefly**!",
            "🔓 Unequipped **Whereabouts Should Dreams Rest** from **Firefly**.",
            "ℹ️ No armament equipped on **Firefly**.",
            "🗑️ Cleared your active team and equipped armaments!",
            "🎉 **Global Event:** *None active*",
            "🏮 **Fissure Beacon:** ✅ Ready",
            "⛏️ **Excavation / Dig:** 🔄 In Progress",
            "🎁 **Daily Reward:** ✅ Ready",
            "🗳️ **Vote Reward:** ✅ Ready",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source in samples:
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(ui_text(locale, source), source)

    def test_dynamic_team_and_cooldown_templates_preserve_inserted_values(self):
        samples = (
            ("❌ Unknown character `Firefly`.", "Firefly"),
            ("❌ Unknown armament `Whereabouts Should Dreams Rest`.", "Whereabouts Should Dreams Rest"),
            ("❌ **Firefly** is already assigned to **Slot 3**.", "Firefly"),
            ("⚔️ Equipped **Whereabouts Should Dreams Rest** onto **Firefly**!", "Firefly"),
            ("🏮 **Fissure Beacon:** ⏳ `2h 30m`", "2h 30m"),
            ("🎉 **Global Event:** `Astral Bloom` (`x2`) — `1h` left", "Astral Bloom"),
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source, preserved in samples:
                with self.subTest(locale=locale, source=source):
                    translated = ui_text(locale, source)
                    self.assertNotEqual(translated, source)
                    self.assertIn(preserved, translated)


class BondArchiveLocalizationTests(unittest.TestCase):
    def test_bond_archive_controls_and_summaries_are_localized(self):
        samples = (
            "Only the curator who opened this Bond Archive can search it.",
            "Only the curator who opened this Bond Archive can use its controls.",
            "No Bond entries match this search.",
            "✦ ASTRIX  /  BOND ARCHIVE",
            "Previous",
            "Next",
            "Close",
            "Search Character",
            "Clear Search",
            "🔎 **SEARCH:** `Kafka`  ·  **4 MATCHES**\n",
            "**24 CATALOGUED BONDS**  ·  Same-world factions and serious multiverse themes\n",
            "24 Bonds  ·  2×Small  ·  Page 1/6",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source in samples:
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(ui_text(locale, source), source)

    def test_bond_search_templates_keep_query_and_counts(self):
        samples = (
            ("🔎 **SEARCH:** `Kafka`  ·  **4 MATCHES**\n", "Kafka"),
            ("**24 CATALOGUED BONDS**  ·  Same-world factions and serious multiverse themes\n", "24"),
            ("24 Bonds  ·  2×Small  ·  Page 1/6", "2×Small"),
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source, value in samples:
                translated = ui_text(locale, source)
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(translated, source)
                    self.assertIn(value, translated)


class PhoneModeLocalizationTests(unittest.TestCase):
    def test_phone_mode_controls_and_dynamic_rows_are_translated(self):
        samples = (
            "These pages belong to another curator. Run the command yourself.",
            "Run the command yourself to control your Phone Mode.",
            "Phone Mode can also use the visual Museum Hub.",
            "ASTRIX — Phone Overview",
            "Resources",
            "Active Team",
            "Previous page",
            "Next page",
            "Compact view",
            "Show details",
            "Open Visual Hub",
            "Turn Phone Mode OFF",
            "Turn Phone Mode ON",
            "Status: Restored",
            "Status: In progress (2/3 fragments)",
            "No catalogue entries are available.",
            "Page",
            "Showing",
            "Firefly — Game: HSR — Section: Characters — Rarity: Legendary — Status: Restored",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for source in samples:
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(ui_text(locale, source), source)


class ExpandedUiLocalizationTests(unittest.TestCase):
    def test_new_timezone_community_and_report_copy_is_translated_in_every_locale(self):
        samples = (
            "Choose a common timezone or search any IANA region",
            "Save timezone", "Use server default", "Search any IANA timezone",
            "🕒 ASTRIX · TIMEZONE SETTINGS", "Find a timezone", "IANA timezone",
            "e.g. Asia/Ho_Chi_Minh or America/New_York", "Selected:",
            "Current:", "Local time:", "Helpful", "Incorrect", "Incomplete",
            "Thanks — marked helpful.", "Thanks — flagged for Owner review.",
            "Thanks — marked as incomplete for review.",
            "Add game roles…", "Remove game roles…", "✦ Choose Your Game Realms",
            "ASTRIX • Private issue report", "Category", "Short title",
            "What went wrong?", "What happened? Steps / expected / actual",
            "Describe what happened. Do not include passwords, tokens or private information.",
            "Submit a private report", "Share your feedback…",
            "Thanks — your response was recorded privately. You can change your choice while the survey is open.",
            "ASTRIX Community Pulse", "No open reports.", "Open reports",
            "✦ ASTRIX Field Guide", "📚 Index & Collection", "🏛️ Museum & Team",
            "🎲 Gameplay & Rewards", "⚙️ Help & Status",
        )
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        # Spanish, French and German remain future-update metadata only.
        # They are deliberately excluded from the active UI localization matrix.
        from museum.language_policy import FUTURE_LANGUAGE_CODES
        active_locales = set(SELECTABLE_LANGUAGE_CODES) - {"en"}
        self.assertEqual(active_locales, {"vi", "ja", "zh-CN", "hi", "ko"})
        self.assertEqual(FUTURE_LANGUAGE_CODES, ("es", "fr", "de"))
        self.assertTrue(set(FUTURE_LANGUAGE_CODES).isdisjoint(SELECTABLE_LANGUAGE_CODES))
        for locale in sorted(active_locales):
            for source in samples:
                with self.subTest(locale=locale, source=source):
                    self.assertNotEqual(ui_text(locale, source), source)

    def test_timezone_view_and_modal_use_the_saved_player_language(self):
        from museum.timezone_view import TimezoneSelectView, TimezoneSearchModal

        view = TimezoneSelectView(123, "Asia/Ho_Chi_Minh", lambda *_: None, language="vi")
        labels = [getattr(item, "label", None) for item in view.children]
        self.assertIn("Lưu múi giờ", labels)
        self.assertIn("Dùng múi giờ máy chủ", labels)
        self.assertIn("Tìm múi giờ IANA", labels)
        self.assertIn("CÀI ĐẶT MÚI GIỜ", view.build_embed().title)
        self.assertIn("Đã chọn:", view.build_embed().description)

        modal = TimezoneSearchModal(123, lambda *_: None, language="vi")
        self.assertIn("Tìm múi giờ", modal.title)
        self.assertEqual(modal.children[0].text, "Múi giờ IANA")
        self.assertEqual(
            modal.children[0].component.placeholder,
            "Ví dụ: Asia/Ho_Chi_Minh hoặc America/New_York",
        )

    def test_modal_localization_avoids_deprecated_textinput_label(self):
        import warnings
        from museum.timezone_view import TimezoneSearchModal

        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always", DeprecationWarning)
            modal = TimezoneSearchModal(123, lambda *_: None, language="vi")
            localize_modal(modal, "en")
            self.assertEqual(modal.children[0].text, "IANA timezone")
            self.assertEqual(
                modal.children[0].component.placeholder,
                "e.g. Asia/Ho_Chi_Minh or America/New_York",
            )
            localize_modal(modal, "vi")

        self.assertFalse(
            [warning for warning in captured if "label is deprecated" in str(warning.message)],
            "Modal localization must use discord.ui.Label instead of TextInput.label",
        )
        self.assertEqual(modal.children[0].text, "Múi giờ IANA")
        self.assertEqual(
            modal.children[0].component.placeholder,
            "Ví dụ: Asia/Ho_Chi_Minh hoặc America/New_York",
        )

    def test_report_and_survey_components_use_the_saved_player_language(self):
        from museum.community_reports import ReportLaunchView, ReportModal, PulseView

        class Store:
            pass

        launch = ReportLaunchView(Store(), 123, "vi")
        self.assertEqual(launch.children[0].label, "Gửi báo cáo riêng tư")
        modal = ReportModal(Store(), "vi")
        self.assertEqual(modal.title, "ASTRIX • Báo cáo sự cố riêng tư")
        self.assertEqual(modal.children[0].text, "Danh mục")
        self.assertEqual(
            modal.children[0].component.placeholder,
            "lỗi / khai thác lỗi / an toàn người chơi / máy chủ / đề xuất / khác",
        )
        self.assertEqual(modal.children[1].text, "Tiêu đề ngắn")
        self.assertEqual(
            modal.children[2].text,
            "Chuyện gì đã xảy ra? Các bước / mong đợi / thực tế",
        )
        pulse = PulseView(Store(), {"id": "ABC123", "options": ["One", "Two"]}, "vi")
        self.assertEqual(pulse.children[0].placeholder, "Chia sẻ ý kiến của bạn…")

    def test_answer_feedback_buttons_follow_the_response_language(self):
        from museum.community import AnswerFeedbackView

        view = AnswerFeedbackView(object(), 123, "vi")
        labels = {item.label for item in view.children}
        self.assertEqual(labels, {"Hữu ích", "Không chính xác", "Chưa đầy đủ"})

    def test_shared_game_role_menu_uses_server_locale(self):
        from museum.community import GameRoleView

        view = GameRoleView("vi")
        placeholders = {item.placeholder for item in view.children}
        self.assertIn("Thêm vai trò trò chơi…", placeholders)
        self.assertIn("Gỡ vai trò trò chơi…", placeholders)


class GlobalLocalizationRegressionTests(unittest.TestCase):
    def test_field_guide_copy_is_translated_in_all_active_locales(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "✦ ASTRIX Field Guide",
            "Use prefix **`a `** (for example, `a index`) or the matching slash command. Start with `a start`, then choose a module.",
            "📚 Index & Collection",
            "`a index` — browse Characters, Armaments, Curios and Geodes\n`a unlock` — view your restored entries and fragments\n`a profile` — open your curator dashboard\n`a inventory` / `a progress` — inspect items and progress",
            "🏛️ Museum & Team",
            "`a museum` — view your Curios and Armaments exhibition\n`a team` — manage your character lineup\n`a team equip <character> | <armament>` — equip a restored Armament\n`a team unequip <character>` — remove its Armament",
            "🎲 Gameplay & Rewards",
            "`a pull [count] [coins|shards]` — open Supply Crates\n`a dig` → `a claim` — start and claim an expedition\n`a geode` / `a crack` — buy, select and crack Rough, Astral or event-only Primordial stones\n`a daily`, `a quest`, `a shop`, `a ach`, `a title`",
            "⚙️ Help & Status",
            "`a cooldown` — view cooldowns, events and command rate limits\n`a help` — browse the command list\nThe Museum is for Curios and Armaments; Characters belong in Index and Team.",
            "ASTRIX • Explore the Multiverse Archive",
            "ASTRIX — Field Guide",
            "Quick command reference. Use prefix a or the matching slash command.",
            "Index & Collection — a index, a unlock, a profile, a inventory, a progress",
            "Museum & Team — a museum, a team, a team equip, a team unequip",
            "Gameplay & Rewards — a pull, a dig, a claim, a geode, a crack, a daily, a quest, a shop, a ach, a title",
            "Help & Status — a cooldown, a help, a phone, a language",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)

    def test_progression_sync_dynamic_templates_preserve_values(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed_phrases = (
            "This recovery command is restricted to the ASTRIX bot/application owner, or this server owner/administrator.",
            "That special role does not exist.",
            "I cannot manage that role. Move the bot role above it and check Manage Roles.",
            "This role management command is restricted to the ASTRIX bot/application owner.",
            "Usage: `a progression_role @member <add|remove> <special role>`.",
            "Owner only.",
            "Mini-game diagnostics unavailable: MuseumGame is not loaded.",
            "Mini-game telemetry unavailable: MuseumGame is not loaded.",
            "Invalid game. Use memory, cipher, expedition, raid or all.",
            "Invalid game. Use memory, cipher, expedition, raid, or all.",
            "Mini-game reset unavailable: MuseumGame is not loaded.",
            "Invalid game. Use memory, cipher, expedition, or raid.",
            "Invalid difficulty. Use initiate, adept, expert, master, nightmare or impossible.",
            "The generated Arcade preview is empty.",
        )
        dynamic_cases = (
            ("Could not prepare roles: {reason}", {"reason": "permission denied"}, ("permission denied",)),
            ("Could not load player saves or server members ({error_type}). Check production logs.", {"error_type": "TimeoutError"}, ("TimeoutError",)),
            ("Synchronizing progression roles… **{checked}/{total}** players checked.", {"checked": 3, "total": 12}, ("3", "12")),
            (
                "**ASTRIX Player Progression repair complete.**\n"
                "Explorer role holders checked: **{checked}**\n"
                "Roles reconciled: **{synced}** • Already correct: **{already}**\n"
                "Failures: **{failed}** ({failure_text})",
                {"checked": 3, "synced": 2, "already": 1, "failed": 0, "failure_text": "none"},
                ("3", "2", "1", "0", "none"),
            ),
            ("Progression sync failed: {error_type}. Check production logs.", {"error_type": "TimeoutError"}, ("TimeoutError",)),
            ("Usage: `a progression_role @member <add|remove> <special role>`. Allowed: {allowed}", {"allowed": "Explorer, Curator"}, ("Explorer", "Curator")),
            ("Could not prepare special roles: {status}", {"status": "missing_manage_roles"}, ("missing_manage_roles",)),
            ("Granted **{role_name}** to {mention}.", {"role_name": "Explorer", "mention": "@player"}, ("Explorer", "@player")),
            ("Removed **{role_name}** from {mention}.", {"role_name": "Explorer", "mention": "@player"}, ("Explorer", "@player")),
            ("Discord rejected the role change: {error_type}.", {"error_type": "TimeoutError"}, ("TimeoutError",)),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed_phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values, expected_values in dynamic_cases:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for expected in expected_values:
                        self.assertIn(expected, rendered)
                    for placeholder in ("reason", "error_type", "checked", "total", "synced", "already", "failed", "failure_text", "allowed", "status", "role_name", "mention"):
                        self.assertNotIn("{" + placeholder + "}", rendered)

    def test_future_locales_remain_metadata_only(self):
        from museum.language_policy import FUTURE_LANGUAGE_CODES, SELECTABLE_LANGUAGE_CODES
        self.assertEqual(FUTURE_LANGUAGE_CODES, ("es", "fr", "de"))
        self.assertTrue(set(FUTURE_LANGUAGE_CODES).isdisjoint(SELECTABLE_LANGUAGE_CODES))

    def test_static_scanner_reports_unlocalized_discord_message_literals(self):
        import tempfile
        from scripts.audit_ui_localization import scan_python_file

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = (
                "async def handler(ctx):\n"
                "    await ctx.send('Brand new scanner-only UI phrase')\n"
                "    await ctx.send(ui_text('vi', 'Already wrapped copy'))\n"
            )
            path = root / "sample.py"
            path.write_text(source, encoding="utf-8")
            findings = scan_python_file(path, root)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["line"], 2)
        self.assertEqual(findings[0]["field"], "content")
        self.assertIn("vi", findings[0]["missing_locales"])

    async def test_community_command_send_wrapper_uses_saved_player_language(self):
        from types import SimpleNamespace
        from museum.community import CommunityCog

        sent = {}

        class FakeContext:
            author = SimpleNamespace(id=123)
            guild = SimpleNamespace(id=456)

            async def send(self, content=None, **kwargs):
                sent["content"] = content
                sent["kwargs"] = kwargs
                return "sent"

        class FakeCog:
            bot = SimpleNamespace(get_cog=lambda _name: object())

            async def _get_message_profile_context(self, museum, user_id, guild_id):
                self.assert_context = (museum is not None, user_id, guild_id)
                return "vi", "Asia/Ho_Chi_Minh"

        fake = FakeCog()
        fake._send_ui = CommunityCog._send_ui.__get__(fake, FakeCog)
        result = await fake._send_ui(FakeContext(), "Owner only.")

        self.assertEqual(result, "sent")
        self.assertEqual(sent["content"], "Chỉ chủ sở hữu mới có quyền sử dụng lệnh này.")
        self.assertEqual(fake.assert_context, (True, 123, 456))

    def test_community_memory_and_knowledge_feedback_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "Run `a community setup` first.",
            "Game role menu posted in #game-roles.",
            "Long-term memory is unavailable: persistent storage is not configured.",
            "Enable memory first with `a community memory on`.",
            "No saved AI memories found. Enable memory and save a note first.",
            "Use `a community memory share on` or `off`.",
            "Knowledge-gap storage is unavailable.",
            "Source URL removed.",
            "That source URL was not registered.",
            "No source snapshots yet. The daily monitor records a baseline on its first check.",
            "Checking registered sources now…",
            "Source check finished. No new changes or freshness transitions were detected.",
            "No pending external research proposals.",
            "No approved knowledge entries currently need source review.",
            "No approved knowledge entries available for evidence assessment.",
            "**ASTRIX · Continuous Validation**\nNo current review candidates. This does not prove every entry is correct.",
            "No knowledge evolution proposals have been created.",
            "Proposal not found, already reviewed, or evolution storage unavailable.",
            "No approved community knowledge entries yet.",
            "I need **Manage Roles**, and my highest role must be above the notification roles.",
            "Discord could not create the notification roles. Please try again.",
            "Created notification roles:",
            "✦ Choose Your Game Realms",
            "Use Add to subscribe to game updates and Remove to leave a game's role. Your other game roles are kept.",
            "Select every game you want updates for. You can change your choices at any time.",
            "ASTRIX • Your notifications, your choice",
        )
        templates = (
            ("Memory #{memory_id} was not found in your account.", {"memory_id": 7}, ("7",)),
            ("Pending knowledge question #{gap_id} was not found.", {"gap_id": 4}, ("4",)),
            ("Pending knowledge question #{gap_id} was not found or storage is unavailable.", {"gap_id": 5}, ("5",)),
            ("Pending research proposal #{proposal_id} was not found.", {"proposal_id": 8}, ("8",)),
            ("Proposal #{proposal_id} was not found in this server.", {"proposal_id": 9}, ("9",)),
            ("Game Museum setup complete.\nChannels created: {channels}\nRoles created: {roles}\nThe role menu is posted in #game-roles.", {"channels": "#codes", "roles": "Explorer"}, ("#codes", "Explorer")),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values, expected in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in expected:
                        self.assertIn(value, rendered)

    async def test_community_command_send_wrapper_uses_saved_player_language(self):
        from types import SimpleNamespace
        from museum.community import CommunityCog

        sent = {}

        class FakeContext:
            author = SimpleNamespace(id=123)
            guild = SimpleNamespace(id=456)

            async def send(self, content=None, **kwargs):
                sent["content"] = content
                sent["kwargs"] = kwargs
                return "sent"

        class FakeCog:
            bot = SimpleNamespace(get_cog=lambda _name: object())

            async def _get_message_profile_context(self, museum, user_id, guild_id):
                self.assert_context = (museum is not None, user_id, guild_id)
                return "vi", "Asia/Ho_Chi_Minh"

        fake = FakeCog()
        fake._send_ui = CommunityCog._send_ui.__get__(fake, FakeCog)
        result = await fake._send_ui(FakeContext(), "Owner only.")

        self.assertEqual(result, "sent")
        self.assertEqual(sent["content"], "Chỉ chủ sở hữu mới có quyền sử dụng lệnh này.")
        self.assertEqual(fake.assert_context, (True, 123, 456))

    def test_static_scanner_recognizes_museum_ui_format_wrapper(self):
        import tempfile
        from pathlib import Path
        from scripts.audit_ui_localization import scan_python_file

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = (
                "async def handler(ctx, locale):\\n"
                "    await ctx.send(_ui_format(locale, 'Upgrade cost: {cost} Coins'))\\n"
            )
            path = root / "museum_ui.py"
            path.write_text(source, encoding="utf-8")
            findings = scan_python_file(path, root)

        self.assertEqual(findings, [])

    def test_static_scanner_ignores_command_identifiers_and_select_values(self):
        import tempfile
        from pathlib import Path
        from scripts.audit_ui_localization import scan_python_file

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = (
                "@commands.hybrid_command(name='owner_tool', description='New owner-facing description')\n"
                "async def owner_tool(ctx):\n"
                "    option = discord.SelectOption(label='New visible option label', value='internal|stable-key')\n"
            )
            path = root / "metadata.py"
            path.write_text(source, encoding="utf-8")
            findings = scan_python_file(path, root)

        self.assertEqual(
            {(item["field"], item["source"]) for item in findings},
            {
                ("description", "New owner-facing description"),
                ("label", "New visible option label"),
            },
        )

    def test_core_roster_and_build_data_copy_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "Please run the roster command yourself to search your list.",
            "❌ Run the lookup command yourself to browse your own page.",
            "Find a character",
            "e.g. silver wolf, ach, firefly…",
            "Character name or part of a name",
            "No close matches. Try a shorter name or spelling.",
            "Character artwork",
            "No local portrait is available yet; Build Data links are still available above.",
            "❌ This Build Data command is only available in its assigned game channel. Use the matching game's Build Data channel.",
            "❌ Owner only.",
            "❌ Museum cog is not loaded.",
            "❌ No local save file found.",
            "❌ Community AI module is not loaded.",
            "AI quality storage is unavailable. Configure ASTRIX_DATA_DIR on a persistent Railway Volume.",
            "📦 Museum save backup:",
        )
        dynamic = (
            ("No close matches for **{query}**. Try a shorter name.", {"query": "firefly"}, ("firefly",)),
            ("No character cards found in `{game_code}/`.", {"game_code": "hsr"}, ("hsr",)),
            ("Use `a {game_code} <name>` or press **Search** to find a character.", {"game_code": "zzz"}, ("zzz",)),
            ("Showing **{start}–{end}** of **{count}**", {"start": 1, "end": 4, "count": 12}, ("1", "4", "12")),
            ("📊 {game_title} — Character Roster", {"game_title": "Honkai: Star Rail"}, ("Honkai: Star Rail",)),
            ("📜 Characters (Page {page}/{total})", {"page": 2, "total": 8}, ("2", "8")),
            ("ASTRIX Database • {game_title}", {"game_title": "Wuthering Waves"}, ("Wuthering Waves",)),
            ("❌ No Build Data entry found for **{name}** in **{game_title}**.{hint}", {"name": "Firefly", "game_title": "HSR", "hint": "Try a roster."}, ("Firefly", "HSR", "Try a roster.")),
            ("✦ {character} — {game_title} Build Data", {"character": "Firefly", "game_title": "HSR"}, ("Firefly", "HSR")),
            (
                "**Equipment:** {equipment}\n**Reference directory:** [{source}]({url})\nExternal references are research links; open a source to review the current build.",
                {"equipment": "Light Cone", "source": "Guide", "url": "https://example.com"},
                ("Light Cone", "Guide", "https://example.com"),
            ),
            ("[Open {character} research]({url})", {"character": "Firefly", "url": "https://example.com"}, ("Firefly", "https://example.com")),
            ("✅ Synced **{count}** global slash commands!", {"count": 42}, ("42",)),
            ("✅ Successfully loaded/reloaded `{extension}`!", {"extension": "museum.cog"}, ("museum.cog",)),
            ("❌ Failed to reload museum extension: `{error}`", {"error": "TimeoutError"}, ("TimeoutError",)),
            ("❌ Slash sync error: `{error}`", {"error": "TimeoutError"}, ("TimeoutError",)),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values, expected in dynamic:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in expected:
                        self.assertIn(value, rendered)


    def test_cooldown_redeem_and_leaderboard_copy_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "Active events, player timers and command rate limits.",
            "No cooldown data found.",
            "*No cooldown data found.*",
            "⚠️ I couldn't load the cooldown dashboard. The error was logged; please try again shortly.",
            "🎁 ASTRIX Redeem Successful",
            "Your gift code has been redeemed. Rewards have been added to your account.",
            "Rewards",
            "🏆 Multiverse Museum Leaderboard",
            "Top 10 Curators",
            "Top curators ranked by restored collection, then Coins.",
            "No leaderboard entries yet.",
        )
        templates = (
            ("⏱️ {username} — Cooldowns & Timers", {"username": "Player"}, ("Player",)),
            ("Code: {code}", {"code": "ASTRIX-123"}, ("ASTRIX-123",)),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values, expected in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in expected:
                        self.assertIn(value, rendered)

    def test_astral_resonance_presentation_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "Weapon compatibility",
            "This character is in the 386-character directory, but its legal weapon family has not been verified yet. ASTRIX will not show a guessed or potentially incompatible weapon.",
            "Research status",
            "Weapon family pending · no fabricated Signature, alternatives or score.",
            "Weapon family lock",
            "ASTRIX role",
            "✦ Curated Signature Candidate",
            "✦ ASTRIX Primary Fit · Not a Signature",
            "No curated Signature is recorded for this character. This is the highest-ranked ASTRIX option within the verified weapon family.",
            "✦ Weapon Recommendation",
            "No compatible weapon is indexed for this family yet.",
            "◈ Best Alternatives · ASTRIX ranking",
            "Stat Priority",
            "ASTRIX Gameplay Focus",
            "ASTRIX Combat Loop",
            "Skill Priority",
            "Equipment Affinity",
            "Team Synergy",
            "✧ Cross-Game Bond Discoveries",
            "↗ External reference · not the ASTRIX ranking",
            "ASTRIX Resonance · Scores are ASTRIX design values, not source-game DPS simulations.",
        )
        templates = (
            ("✦ {character} — Astral Resonance", {"character": "Firefly"}, ("Firefly",)),
            ("**{game_name}** · **{role}**\nASTRIX-native weapon fit. External game guides are references only.", {"game_name": "HSR", "role": "DPS"}, ("HSR", "DPS")),
            ("**{weapon_class}** · only this family can be recommended.", {"weapon_class": "Light Cone"}, ("Light Cone",)),
            ("Special Bond: **{bond}**", {"bond": "Perfect Synchronization"}, ("Perfect Synchronization",)),
            ("[Open {game_name} reference]({url})", {"game_name": "HSR", "url": "https://example.com"}, ("HSR", "https://example.com")),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values, expected in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in expected:
                        self.assertIn(value, rendered)

    def test_static_scanner_covers_button_modal_and_embed_metadata(self):
        import tempfile
        from pathlib import Path
        from scripts.audit_ui_localization import scan_python_file

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = (
                "class SearchModal(discord.ui.Modal, title='Find a special archive entry'):\n"
                "    pass\n"
                "@discord.ui.button(label='Inspect this archive item')\n"
                "async def inspect(self, interaction, button):\n"
                "    embed.set_footer(text='Archive page summary and navigation')\n"
                "    embed.set_author(name='Curator archive profile')\n"
            )
            path = root / "visible_components.py"
            path.write_text(source, encoding="utf-8")
            findings = scan_python_file(path, root)

        fields = {(item["field"], item["source"]) for item in findings}
        self.assertIn(("title", "Find a special archive entry"), fields)
        self.assertIn(("label", "Inspect this archive item"), fields)
        self.assertIn(("text", "Archive page summary and navigation"), fields)
        self.assertIn(("name", "Curator archive profile"), fields)

    def test_museum_inventory_geode_team_shop_and_profile_templates(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        cases = (
            ("🏛️ {display_name}'s {museum_name}", {"display_name": "Curator", "museum_name": "Multiverse Museum"}),
            ("🎒 {display_name}'s Inventory", {"display_name": "Curator"}),
            ("**{category_emoji} {category_label}** • {count} items{query_line}\n\n{body}\n\nPage {page}/{total} • {count} items total", {
                "category_emoji": "⚔️", "category_label": "Armaments", "count": 12,
                "query_line": "", "body": "Example Item", "page": 1, "total": 2,
            }),
            ("{stone_emoji} Crack Results", {"stone_emoji": "💎"}),
            ("Buy · {cost} Coins", {"cost": "1,200"}),
            ("Crack ×{count}", {"count": 5}),
            ("💎 ASTRIX  /  GEODE ARCHIVE", {}),
            ("**Wallet:** {coins} Coins\nSelect a stone and quantity below, then Buy or Crack.", {"coins": "5,000"}),
            ("{emoji} **{name}** · **x{count}**\n{description}\n{cost} Coins · {status}", {
                "emoji": "💎", "name": "Rough Geode", "count": 2, "description": "Starter stone",
                "cost": "500", "status": "Available",
            }),
            ("Only the curator who opened this Team panel can edit it.", {}),
            ("YOUR WALLET", {}),
            ("**{price} {currency}**\n{ownership}\n{affordability}", {
                "price": "500", "currency": "Coins", "ownership": "Owned", "affordability": "Affordable",
            }),
            ("👥 {display_name}'s Active Team", {"display_name": "Curator"}),
            ("Editing Slot {slot} • Synergy: **×{synergy}**\nAuto-Equip Best: **{auto_equip}**{search_line}", {
                "slot": 2, "synergy": "1.25", "auto_equip": "ON", "search_line": "",
            }),
            ("🔓 {display_name}'s Unlocked Collection", {"display_name": "Curator"}),
            ("📊 {display_name}'s Restoration Progress", {"display_name": "Curator"}),
            ("Restored **{restored}/{total}** entries ({percent}%) · **{in_progress}** entries in progress · Page **{page}/{pages}**", {
                "restored": 5, "total": 20, "percent": "25.0", "in_progress": 3, "page": 1, "pages": 2,
            }),
            ("✦ {display_name}  /  Curator Profile", {"display_name": "Curator"}),
            ("Welcome back, **{display_name}**.\nChoose a destination from the menu below to open its interactive panel.", {"display_name": "Curator"}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for template, values in cases:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    self.assertNotIn("{display_name}", rendered)
                    self.assertNotIn("{coins}", rendered)

    def test_museum_event_redeem_timezone_and_quest_copy_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "Browse unlocked characters & armaments with detail & image previews",
            "Browse or search Weapons, Light Cones, Artifacts & Characters",
            "Open Supply Crates x1, x10, or x50 with Coins or Astral Shards",
            "A new transmission has arrived from the Astral Archive.\nClaim these limited-time gifts before the portal closes.",
            "💠 CODE 01 · ASTRAL WELCOME",
            "🏛️ CODE 02 · MUSEUM TREASURE",
            "♾️ Maximum Uses",
            "Unlimited · once per account for each code",
            "⌛ Expires",
            "✦ HOW TO REDEEM",
            "Press a **Copy Code** button below, then use `/redeem CODE` or `a redeem CODE`.",
            "💠 Bonus reward",
            "🎉 Rewards claimed",
            "Only members with Manage Server can set the server timezone.",
            "Usage: a timezone server set Area/City",
            "Your personal timezone override was cleared. ASTRIX will use the server timezone, or UTC.",
            "Descriptions and reward breakdowns are available in the expanded view.",
            "Only the curator who opened this Quest board can use its controls.",
            "That Bond is no longer on this page.",
        )
        templates = (
            ("🌋 ARCHAEOLOGICAL GEODE EVENT: {event_name}!", {"event_name": "Nebula"}),
            (
                "{event_description}\n• **Primordial Relic Core** (`🌟`) unlocked in `a geode` & `a crack`!\n• **100% Geode Stone drop** on every expedition claim (`a claim`)!",
                {"event_description": "The event is live."},
            ),
            ("Duration: **{hours}h** • Earned: **+{coins} Coins**{bonus}{suffix}", {"hours": 8, "coins": 1200, "bonus": "", "suffix": ""}),
            ("Restored: **{restored}/{total}** (**{percent}%**) • In-Progress Fragments: **{fragments}**", {"restored": 2, "total": 4, "percent": "50", "fragments": 1}),
            ("<@&{role_id}>  **A gift has arrived. Your next adventure starts here.**", {"role_id": 123456}),
            ("Server timezone set to {timezone}. Personal timezone settings still take priority.", {"timezone": "Asia/Ho_Chi_Minh"}),
            ("Your timezone is now {timezone}. Date-based chat recaps will use your local calendar.", {"timezone": "Asia/Tokyo"}),
            ("📋 ASTRIX · {period} Quests · {timezone}", {"period": "Weekly", "timezone": "UTC"}),
            ("**{claimed}/{total} claimed** · **{ready} ready to claim**\nQuest progress updates automatically as you play.", {"claimed": 2, "total": 4, "ready": 1}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    self.assertIn("{", localized)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_community_snapshot_report_inbox_and_runtime_digest_copy(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "Read-only overview. Anyone can run this; no Administrator or Manage Server permission is required. This checks only text/forum channels currently cached and visible to ASTRIX.",
            "Community",
            "Structure",
            "Gateway",
            "Latency",
            "Servers",
            "Cached users",
            "Review this server's community reports",
            "Update a report's triage status",
        )
        templates = (
            ("Community Pulse · {pulse_id}", {"pulse_id": "AB12"}),
            ("{guild_name} · Server snapshot", {"guild_name": "Aster Guild"}),
            ("Gateway latency: **{latency} ms** · {status}", {"latency": 45, "status": "Online"}),
            ("Members: **{members}**", {"members": 120}),
            ("Roles: **{roles}**", {"roles": 8}),
            ("Visible: **{visible} / {cached}** cached\nCan send messages: **{send_messages}**\nCan send embeds: **{send_embeds}**\nCan read history: **{read_history}**", {
                "visible": 8, "cached": 10, "send_messages": "Yes", "send_embeds": "Yes", "read_history": "No",
            }),
            ("{guild_name} • Community Report Inbox", {"guild_name": "Aster Guild"}),
            ("{guild_name} • Runtime Error Digest", {"guild_name": "Aster Guild"}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_arcade_owner_analytics_and_preview_templates_are_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "ASTRIX · Mini-Game Operations",
            "Today's activity",
            "Configured limits",
            "Daily game breakdown",
            "Owner commands",
            "Daily record (local timezone)",
            "Long-term progression",
            "Answer contract / scoring rubric",
            "Generator explanation",
            "Live Arcade generator · Preview only · no attempt, AP, Coins or player data changed.",
        )
        templates = (
            ("UTC day: **{date}**\nRegistered player records: **{players}**", {"date": "2026-12-20", "players": 48}),
            ("Players with a daily record: **{daily}**\nScore-eligible games completed: **{played}/{possible}**\nAP awarded today: **{ap}/{cap}**", {
                "daily": 10, "played": 20, "possible": 40, "ap": 500, "cap": 1000,
            }),
            ("Mini-game record · {member}", {"member": "Player#1234"}),
            ("Date: **{date}**\nAP: **{points}/{cap}**\nCorrect answers: **{wins}**\n{game_lines}", {
                "date": "2026-12-20", "points": 50, "cap": 100, "wins": 4, "game_lines": "Cipher: Used today",
            }),
            ("Lifetime AP: **{lifetime}**\nSpendable AP: **{spendable}**\nThis week's AP: **{weekly}**\nArcade achievements: **{achievements}**", {
                "lifetime": 1200, "spendable": 200, "weekly": 300, "achievements": 5,
            }),
            ("Reset {scope} for {mention}. Lifetime AP, spendable AP and weekly leaderboard scores were not changed.", {
                "scope": "daily eligibility", "mention": "@player",
            }),
            ("Preview · {game} · {difficulty}", {"game": "Cipher", "difficulty": "Impossible"}),
            ("Question type: {type_label}", {"type_label": "Constraint deduction"}),
            ("Expected first line: {answer}", {"answer": "Decoded phrase"}),
            ("Proof required: {required}", {"required": "Yes"}),
            ("Proof length: {minimum}–{maximum} (certificate lines excluded)", {"minimum": 80, "maximum": 140}),
            ("Key: {key} · Caesar shift: {shift}", {"key": "Vigenere", "shift": 3}),
            ("Verified causal path: {path}", {"path": "E-01 > E-02"}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_phone_overview_dashboard_uses_saved_locale(self):
        from museum.phone_mode import build_phone_overview_embed
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        for locale in SELECTABLE_LANGUAGE_CODES:
            player = {
                "language": locale,
                "phone_mode": True,
                "coins": 1200,
                "astral_shards": 25,
                "stones": {"rough": 2, "astral": 1, "primordial": 0},
                "completed": ["Firefly"],
                "fragments": {"Acheron": 2},
                "team": ["Firefly", None, None, None],
                "museum_lv": 3,
                "dig_lv": 2,
                "streak": 7,
                "equipped_title": "Explorer",
            }
            embed = build_phone_overview_embed(
                display_name="Curator",
                player=player,
                total_entries=10,
                daily_quests=[{"id": "daily-1", "name": "Daily Challenge", "target": 3}],
            )
            with self.subTest(locale=locale):
                self.assertTrue(embed.title)
                self.assertTrue(embed.fields)
                names = [field.name for field in embed.fields]
                values = "\n".join(field.value for field in embed.fields)
                if locale == "en":
                    self.assertIn("Resources", names)
                    self.assertIn("Collection", names)
                else:
                    self.assertNotIn("Resources", names)
                    self.assertNotIn("Collection", names)
                    self.assertNotIn("Rough Geode Stones:", values)
                    self.assertNotIn("Astral Geode Stones:", values)
                    self.assertNotIn("Primordial Relic Cores:", values)
                    self.assertNotIn("Museum Level:", values)
                    self.assertNotIn("Excavation Level:", values)

    def test_phone_overview_dynamic_templates_preserve_player_values(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        templates = (
            ("Compact phone view for {display_name}. Phone Mode: {mode_label}. Rarity and completion are stated in text, not by color alone.", {"display_name": "Curator", "mode_label": "Enabled"}),
            ("Coins: {coins}\n{shard_name}: {shards}\nRough Geode Stones: {rough}\nAstral Geode Stones: {astral}\nPrimordial Relic Cores: {primordial}", {
                "coins": "1,200", "shard_name": "Astral Shards", "shards": "25", "rough": 2, "astral": 1, "primordial": 0,
            }),
            ("Museum Level: {museum_level}\nExcavation Level: {excavation_level}\nDaily Streak: {streak} days\nEquipped Title: {title}", {
                "museum_level": 3, "excavation_level": 2, "streak": 7, "title": "Explorer",
            }),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for template, values in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    formatted = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), formatted)

    def test_community_server_snapshot_and_report_titles_are_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "ASTRIX connection",
            "Channels ASTRIX can inspect",
            "What this means",
            "Some cached channels are not visible to ASTRIX; their names and contents are not disclosed.",
            "Snapshot only — this is not a full security audit or a review of member activity.",
            "Open reports",
            "No open reports.",
            "Only aggregate counts are displayed; individual choices are not shown.",
            "Only command name, exception class and daily counts are stored here; inspect restricted Railway logs for stack traces.",
        )
        templates = (
            ("Community Pulse · {pulse_id}", {"pulse_id": "AB12"}),
            ("{guild_name} · Server snapshot", {"guild_name": "ASTRIX"}),
            ("{guild_name} • Community Report Inbox", {"guild_name": "ASTRIX"}),
            ("{guild_name} • Runtime Error Digest", {"guild_name": "ASTRIX"}),
            ("Gateway latency: **{latency} ms** · {status}", {"latency": 40, "status": "healthy"}),
            ("• `a {command}` — **{error}**: **{occurrences}** · last seen {date} UTC", {
                "command": "profile", "error": "TimeoutError", "occurrences": 3, "date": "2026-12-20",
            }),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    rendered = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_build_archive_picker_copy_uses_active_locale_pack(self):
        from museum.build_i18n import build_text
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "Curated",
            "Weapon verified",
            "Research pending",
            "Character Selection",
            "Filter characters by game...",
            "Select a character to open its Build Guide...",
            "ARCHIVE CONTROLS",
            "Character Roster",
            "Build Guide",
            "more entries are available in the character selector.",
            "No records match this search. Change the game filter or clear the query.",
            "Select a character below to open its four-part Build dossier.",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(build_text(locale, phrase), phrase)


    def test_cooldown_dashboard_resolves_locale_before_building_lines(self):
        source = Path("museum/cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        museum_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "MuseumGame"
        )
        cooldown = next(
            node for node in museum_class.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "cooldowns_cmd"
        )
        locale_assignment = next(
            node for node in ast.walk(cooldown)
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "language" for target in node.targets)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == "normalize_language"
        )
        cooldown_lines_call = next(
            node for node in ast.walk(cooldown)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get_cooldowns_lines"
        )
        self.assertLess(locale_assignment.lineno, cooldown_lines_call.lineno)

        phone_pagers = [
            node for node in ast.walk(museum_class)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "PhoneTextPager"
        ]
        self.assertEqual(len(phone_pagers), 3)
        for pager in phone_pagers:
            with self.subTest(line=pager.lineno):
                self.assertTrue(
                    any(keyword.arg == "language" for keyword in pager.keywords),
                    "Every PhoneTextPager opened from MuseumGame must receive the saved player locale.",
                )

    def test_owner_runtime_health_and_maintenance_templates_are_localized(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "🩺 ASTRIX · Runtime Health",
            "📚 ASTRIX · Knowledge Intelligence",
            "🛠️ ASTRIX · Maintenance Audit",
            "Gateway",
            "Latency",
            "Persistent Save",
            "Private Backup Verification",
            "Online",
            "Not ready",
            "Unknown",
            "MuseumGame storage is not loaded.",
            "Guild-level aggregate only. No question text, user IDs, or answer content is displayed.",
            "Community AI module is not loaded.",
            "Knowledge storage is unavailable. Check the persistent data directory and SQLite initialization.",
            "Guilds checked",
            "Opt-in enabled",
            "Unanswered topics",
            "Evidence review flags",
            "Open update proposals",
            "Trust policy",
            "Trusted answers are not auto-replaced. Evidence changes and quality flags remain review candidates until Owner approval.",
            "Aggregate counts only · capped at 100 connected guilds",
            "Persistent data",
            "Artwork inventory",
            "Items requiring attention",
            "Result",
            "All configured checks passed.",
            "Metadata and file-structure checks only · No automatic repair",
            "🧠 AI Answer Quality & Reliability",
            "Runtime Health",
            "Knowledge Intelligence",
            "Maintenance Audit",
            "Unlock Everything (Self)",
            "Start 2x Geode Event (6h)",
            "End Active Event",
            "Reload Museum Cog",
            "Sync Slash Commands",
            "Reset My Cooldowns",
            "Send Save Backup",
            "AI Answer Quality Report",
        )
        templates = (
            (
                "Path: {path}\nExists: **{exists}** · Size: **{size} bytes**\n"
                "Local backup: **{backup}**\nPrivate remote configured: **{remote_configured}**\n"
                "Push blocked: **{push_blocked}** · Remote conflict: **{remote_conflict}**",
                {"path": "/data/saves.json", "exists": "Yes", "size": "12,000", "backup": "Yes",
                 "remote_configured": "No", "push_blocked": "No", "remote_conflict": "No"},
            ),
            (
                "Configured: **{configured}** · Ready: **{ready}**\n"
                "Storage mode: **{storage_mode}**\n"
                "Read source: **Local JSON snapshot** (restored from Neon at startup when database records exist)\n"
                "Initialization error: **{initialization_error}**",
                {"configured": "Yes", "ready": "Yes", "storage_mode": "Neon durable store + JSON working snapshot",
                 "initialization_error": "None"},
            ),
            (
                "Last status this process: **{status}**\nRecords in last verified push: **{records}**\n"
                "SHA-256: **{hash}** · Commit: **{commit}**\nVerified at: **{verified_at}**",
                {"status": "success", "records": "120", "hash": "a1b2c3d4e5f6", "commit": "abcdef1234",
                 "verified_at": "2026-12-20 12:00 UTC"},
            ),
            (
                "Python {version} · Read-only diagnostics; no player data exposed",
                {"version": "3.11.9"},
            ),
            (
                "Overall status: **{severity}**\nRead-only inspection. No saves, backups, or artwork files were changed.",
                {"severity": "WARNING"},
            ),
            (
                "Estimated capacity: **~{capacity} players** (conservative; includes one local backup)",
                {"capacity": "12,345"},
            ),
            (
                "Primary save records: **{save_records}**\nBackup records: **{backup_records}**\n"
                "Free disk: **{free_disk} MB**\nSave size: **{save_size} KB**\n"
                "{capacity_line}\nRemote backup auth: **{remote_detail}**",
                {"save_records": "10", "backup_records": "9", "free_disk": "250.0", "save_size": "12.0",
                 "capacity_line": "Estimated capacity: unavailable", "remote_detail": "not configured"},
            ),
            (
                "Image files scanned: **{artwork_files}**\nEmpty/unreadable: **{empty_artwork}**",
                {"artwork_files": "2,500", "empty_artwork": "3"},
            ),
            ("{count} empty or unreadable artwork files", {"count": 3}),
            ("{count} expected artwork directories are missing", {"count": 2}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            # Product/technology names remain canonical; only adjacent status copy is localized.
            self.assertEqual(ui_text(locale, "Neon PostgreSQL"), "Neon PostgreSQL")
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_owner_control_panel_guide_sections_are_localized(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "🔐 ASTRIX — Secret Owner Control Panel",
            "Strictly private (`ephemeral`) controls visible only to you.",
            "👑 Give / Take / Set (by name)",
            "🧰 Admin Tools",
            "🎮 Astral Arcade Operations",
            "🩺 Operations & Knowledge Intelligence",
            "🛠️ Autonomous Maintenance",
            "🧠 AI Answer Quality & Reliability",
            "⚙️ Maintenance Commands",
            "Only the Bot Owner can see or execute these controls",
            "Unlock Everything (Self)",
            "Start 2x Geode Event (6h)",
            "End Active Event",
            "Reload Museum Cog",
            "Sync Slash Commands",
            "Reset My Cooldowns",
            "Send Save Backup",
            "AI Answer Quality Report",
            "Runtime Health",
            "Knowledge Intelligence",
            "Maintenance Audit",
        )
        bodies = (
            "• `a admin_give @user <amount> <name>` — Grant by **name** (amount first, `50k`/`5m` ok). Names: `coins`, `astral shards`, `rough`/`astral`/`primordial` geodes, shop items, or a character/armament (amount = fragments, `3` = full unlock)\n"
            "• `a admin_take @user <amount> <name>` — Remove the same things (passes & characters are revoked)\n"
            "• `a admin_set @user <field> <value>` — Set `coins`, `shards`, `rough`, `astral`, `primordial`, `museum_lv`, `dig_lv`, `streak`\n"
            "• `a admin_unlock_all [@user]` — Unlock **100%** items, achievements, Geodes, Lv.20 facilities & +999,999 Coins",
            "• `a admin_info [@user]` — Show a player's raw stats & cooldowns\n"
            "• `a admin_ach @user <id|name|all>` — Grant achievements (no Coin reward)\n"
            "• `a admin_resetcd [@user]` — Reset daily/vote & Fissure cooldowns\n"
            "• `a admin_skip [@user]` — Fast-forward expedition past the 24h cap\n"
            "• `a admin_event <mult> <hours> [name]` — Launch a Geode Fissure & Coin/Luck surge (`0` to stop)\n"
            "• `a admin_backup` — DM yourself the save file\n"
            "• `a admin_reset @user` — Wipe a user's save data",
            "• a admin_activities — Arcade-wide participation, AP issued and top five.\n"
            "• a admin_activities @user — Inspect lifetime/spendable AP, daily/weekly scores, game wins and exchange ledger.\n"
            "• a progression_sync — Audit and reconcile all earned progression, collection, activity and special roles.\n"
            "• a progression_role @user <add|remove> <Founder|Supporter|...> — Manage manual special honors.\n"
            "• a admin_activity_reset @user — Reset only Arcade scores, AP wallets and Arcade achievements; all other Museum progress is preserved.\n"
            "• a arcade admin — Daily game/AP health and reward-cap breakdown.\n"
            "• a arcade admin player @user — Inspect daily eligibility, per-game wins and AP wallets.\n"
            "• a arcade admin reset @user [game|all] — Reset daily eligibility without changing lifetime/weekly scores.\n"
            "• a arcade admin preview [game] [difficulty] — Generate a no-reward test challenge.\n"
            "• Player: a arcade exchange <coins|fragments|shards|rough|astral> [amount] [target] — Exchange spendable AP within weekly caps.",
            "• Button **Runtime Health** — Gateway, latency, modules, persistent save and remote-backup safety state.\n"
            "• Button **Knowledge Intelligence** — Aggregate opt-in coverage, unanswered topics, evidence flags and pending update proposals.\n"
            "• Direct commands: `a admin_health` and `a admin_knowledge`.",
            "• Button **Maintenance Audit** — Read-only checks for save JSON, local backup, disk space, artwork files and remote-sync safety.\n"
            "• `a admin_maintenance` — Run the same audit manually.\n"
            "• A daily watchdog privately alerts the Owner when a check needs attention; it never edits or deletes data.",
            "• Use the **AI Answer Quality Report** button below to inspect helpful/incorrect/incomplete feedback.\n"
            "• Incorrect and incomplete reports are review candidates; they are not automatically treated as facts.\n"
            "• Review the question and answer before changing trusted knowledge.",
            "• `a admin_instance` — Show which running copy answered (spot duplicate bots)\n"
            "• `a reload` — Hot-reload museum extension\n"
            "• `a sync` — Sync global slash commands\n"
            "• `a owner` — Open this panel via DM\n"
            "• `a ai_quality_resolve <server_id> <response_id>` — Resolve a reviewed AI answer report",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for body in bodies:
                with self.subTest(locale=locale, body=body[:80]):
                    translated = ui_text(locale, body)
                    self.assertNotEqual(translated, body)
                    self.assertIn("\n", translated)
            # Command syntax is deliberately preserved in the command-reference sections.
            for index in (0, 1, 2, 3, 4, 6):
                with self.subTest(locale=locale, command_section=index):
                    translated = ui_text(locale, bodies[index])
                    self.assertIn("a ", translated)

    def test_owner_ai_quality_report_keeps_empty_and_flagged_branches(self):
        source = Path("bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        owner_view = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "OwnerSecretView"
        )
        method = next(
            node for node in owner_view.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "ai_quality_report"
        )
        empty_branch = next(
            node for node in ast.walk(method)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.UnaryOp)
            and isinstance(node.test.op, ast.Not)
            and isinstance(node.test.operand, ast.Name)
            and node.test.operand.id == "flagged"
        )
        empty_branch_source = ast.get_source_segment(source, empty_branch) or ""
        self.assertIn("No high-risk or user-flagged answers are awaiting review.", empty_branch_source)

        flagged_loop = next(
            node for node in ast.walk(method)
            if isinstance(node, ast.For)
            and isinstance(node.target, ast.Name)
            and node.target.id == "item"
            and isinstance(node.iter, ast.Name)
            and node.iter.id == "flagged"
        )
        flagged_loop_source = ast.get_source_segment(source, flagged_loop) or ""
        self.assertIn('item.get("risk_level"', flagged_loop_source)
        self.assertIn('item.get("risk_score"', flagged_loop_source)
        self.assertIn("response_id", flagged_loop_source)
        self.assertIn("question", flagged_loop_source)
        self.assertIn("answer", flagged_loop_source)

    def test_owner_action_feedback_is_localized_with_saved_owner_language(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        cases = (
            (
                "🛑 **Global Event Ended.** Drop rates and Coin income returned to normal.",
                {},
            ),
            (
                "🎉 **Global Event Started: `{name}`!**\n"
                "• **Bonus:** **x{multiplier}** Museum Coin Income & Rare+ Drop Luck\n"
                "• **Duration:** **{hours} hour(s)**",
                {"name": "Nebula", "multiplier": "2.00", "hours": "6"},
            ),
            (
                "👑 **Owner Full-Unlock Complete!**\n"
                "• **Unlocked Items:** {unlocked} / {total} (100%)\n"
                "• **Achievements:** {achievements} / {achievement_total} (100%)\n"
                "• **Shop Passes & Items:** Unlocked + 10x consumables\n"
                "• **Museum & Excavation:** Lv.{museum_level} / Lv.{excavation_level}\n"
                "• **Balance:** {coins} Coins • {shards} {shard_name}",
                {
                    "unlocked": 386, "total": 386, "achievements": 50, "achievement_total": 50,
                    "museum_level": 20, "excavation_level": 20, "coins": "999,999",
                    "shards": "500", "shard_name": "Astral Shards",
                },
            ),
            (
                "⏱️ Reset `a daily`, `a vote` and the server-wide Fissure Beacon cooldown.",
                {},
            ),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for template, values in cases:
                with self.subTest(locale=locale, template=template[:70]):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_owner_cog_action_methods_accept_and_use_locale(self):
        cog_source = Path("museum/cog.py").read_text(encoding="utf-8")
        bot_source = Path("bot.py").read_text(encoding="utf-8")
        cog_tree = ast.parse(cog_source)
        bot_tree = ast.parse(bot_source)
        museum_class = next(
            node for node in cog_tree.body
            if isinstance(node, ast.ClassDef) and node.name == "MuseumGame"
        )
        expected = {
            "set_global_event",
            "grant_full_unlock",
            "admin_reset_cooldowns",
        }
        methods = {
            node.name: node for node in museum_class.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name in expected
        }
        self.assertEqual(set(methods), expected)
        for name, method in methods.items():
            with self.subTest(method=name):
                self.assertIn("language", [arg.arg for arg in method.args.kwonlyargs] + [arg.arg for arg in method.args.args])
                source = ast.get_source_segment(cog_source, method) or ""
                self.assertIn("normalize_language(language)", source)
                self.assertIn("ui_text(", source)

        owner_view = next(
            node for node in bot_tree.body
            if isinstance(node, ast.ClassDef) and node.name == "OwnerSecretView"
        )
        calls = [
            node for node in ast.walk(owner_view)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in expected
        ]
        seen = set()
        for call in calls:
            seen.add(call.func.attr)
            with self.subTest(method=call.func.attr):
                self.assertTrue(
                    any(keyword.arg == "language" for keyword in call.keywords),
                    "Owner action must receive the panel's saved locale.",
                )
        self.assertEqual(seen, expected)

    def test_remaining_gameplay_gates_timezone_digest_and_leaderboard_copy(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "The Museum systems are still loading. Please try again.",
            "🎮 Gameplay commands are only available in the designated ASTRIX game categories.",
            "Feedback digest sent to your DMs.",
            "No new feedback to summarize, or the feedback store is unavailable.",
            "Only members with Manage Server can set the server timezone.",
            "Usage: a timezone server set Area/City",
            "Only the curator who opened this panel can search it.",
            "✦ Astral Activities — Weekly Constellation",
            "No scores this week yet. Be the first explorer!",
            "✦ Astral Activities — Hall of Explorers",
            "No scores yet. Be the first explorer!",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)

    def test_owner_event_unlock_and_cooldown_results_keep_dynamic_values(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        templates = (
            (
                "🎉 **Global Event Started: `{name}`!**\n"
                "• **Bonus:** **x{multiplier}** Museum Coin Income & Rare+ Drop Luck\n"
                "• **Duration:** **{hours} hour(s)**",
                {"name": "Nebula", "multiplier": "2.00", "hours": "6"},
            ),
            (
                "👑 **Owner Full-Unlock Complete!**\n"
                "• **Unlocked Items:** {unlocked} / {total} (100%)\n"
                "• **Achievements:** {achievements} / {achievement_total} (100%)\n"
                "• **Shop Passes & Items:** Unlocked + 10x consumables\n"
                "• **Museum & Excavation:** Lv.{museum_level} / Lv.{excavation_level}\n"
                "• **Balance:** {coins} Coins • {shards} {shard_name}",
                {
                    "unlocked": 386, "total": 386, "achievements": 50, "achievement_total": 50,
                    "museum_level": 20, "excavation_level": 20, "coins": "999,999",
                    "shards": "500", "shard_name": "Astral Shards",
                },
            ),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:65]):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)
            self.assertNotEqual(
                ui_text(locale, "⏱️ Reset `a daily`, `a vote` and the server-wide Fissure Beacon cooldown."),
                "⏱️ Reset `a daily`, `a vote` and the server-wide Fissure Beacon cooldown.",
            )

    def test_arcade_admin_overview_player_and_preview_rubric_templates(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "ASTRIX · Mini-Game Operations",
            "Today's activity",
            "Configured limits",
            "Daily game breakdown",
            "Owner commands",
            "Used",
            "Open-ended",
            "Logical reasoning",
            "Scenario analysis",
            "Mathematics",
            "Cryptography",
            "Investigation",
            "Strategy",
            "Constraint challenge",
            "Answer contract / scoring rubric",
            "Generator explanation",
        )
        cases = (
            ("UTC day: **{date}**\nRegistered player records: **{players}**", {"date": "2026-12-20", "players": "14"}),
            (
                "Players with a daily record: **{daily}**\n"
                "Score-eligible games completed: **{played}/{possible}**\n"
                "AP awarded today: **{ap}/{cap}**",
                {"daily": "8", "played": "12", "possible": "32", "ap": "800", "cap": "3,200"},
            ),
            ("Daily cap: **{cap} AP/player**\n{rewards}\nDifficulty: {difficulty}", {
                "cap": 400, "rewards": "Memory: 100 AP max", "difficulty": "Initiate 50%",
            }),
            ("{game}: **{count}** scored plays", {"game": "Cipher", "count": 5}),
            ("**{game}:** {availability} today · {wins}/{plays} wins · {points} lifetime AP", {
                "game": "Cipher", "availability": "Used", "wins": 4, "plays": 6, "points": 900,
            }),
            ("Mini-game record · {member}", {"member": "Player#1234"}),
            ("Date: **{date}**\nAP: **{points}/{cap}**\nCorrect answers: **{wins}**\n{game_lines}", {
                "date": "2026-12-20", "points": 40, "cap": 400, "wins": 3, "game_lines": "Memory: Used",
            }),
            ("Lifetime AP: **{lifetime}**\nSpendable AP: **{spendable}**\nThis week's AP: **{weekly}**\nArcade achievements: **{achievements}**", {
                "lifetime": "1,200", "spendable": "500", "weekly": "300", "achievements": 4,
            }),
            ("Reset {scope} for {mention}. Lifetime AP, spendable AP and weekly leaderboard scores were not changed.", {
                "scope": "daily eligibility", "mention": "@player",
            }),
            ("Preview · {game} · {difficulty}", {"game": "Cipher", "difficulty": "Impossible"}),
            ("Question type: {type_label}", {"type_label": "Cryptography"}),
            ("Supporting skills: {skills}", {"skills": "Mathematics, Open-ended"}),
            ("Expected first line: {answer}", {"answer": "ARCHIVE"}),
            ("Proof required: {required}", {"required": "Yes"}),
            ("Proof length: {minimum}–{maximum} (certificate lines excluded)", {"minimum": 80, "maximum": 120}),
            ("Proof contract: v{version}", {"version": 2}),
            ("Required numeric evidence: load {load} · global {global_load} · local BUS CAP {bus_cap}", {
                "load": 300, "global_load": 600, "bus_cap": 200,
            }),
            ("Link count: {count}", {"count": 4}),
            ("Key: {key} · Caesar shift: {shift}", {"key": "VIGENERE", "shift": 3}),
            ("Intermediate: {intermediate}", {"intermediate": "REDACTED"}),
            ("Doctrine map: {doctrine}", {"doctrine": "CHARGE → ATTACK"}),
            ("Encoded protocol: {protocol}", {"protocol": "abc123"}),
            ("Verified causal path: {path}", {"path": "E01 > E02"}),
            ("Live Arcade generator · Preview only · no attempt, AP, Coins or player data changed.", {}),
            ("Aggregate player-save metrics · {starts} starts · {completed} completed · {rate}% completion · {seconds}s average session", {
                "starts": "100", "completed": "80", "rate": "80.0", "seconds": "42.1",
            }),
            ("Bounded event history · no answers, message content, channel or guild identifiers stored.", {}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in cases:
                with self.subTest(locale=locale, template=template[:70]):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_arcade_telemetry_dynamic_metric_templates_are_localized(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "Difficulty calibration (completed/started · win rate · avg time): {tier_line}",
            "Score distribution: no scored samples",
            "Bounded event history · no answers, message content, channel or guild identifiers stored.",
        )
        templates = (
            ("Score p50 {median} · range {minimum}–{maximum}", {"median": 45, "minimum": 10, "maximum": 90}),
            ("{tier} {completed}/{started} · win {win_rate}% · {seconds}s", {
                "tier": "Adept", "completed": 4, "started": 5, "win_rate": "80", "seconds": "42.5",
            }),
            (
                "{game} — {completed}/{starts} completed ({completion_rate}%) · {scored} scored / {practice} practice · "
                "{abandoned} abandoned ({abandon_rate}%) / {timeouts} timeouts · {replays} replays ({replay_rate}%)",
                {
                    "game": "Cipher", "completed": 8, "starts": 10, "completion_rate": "80.0",
                    "scored": 7, "practice": 1, "abandoned": 1, "abandon_rate": "10.0",
                    "timeouts": 1, "replays": 2, "replay_rate": "25.0",
                },
            ),
            (
                "Avg {average_seconds}s · Avg score {average_score} · Avg AP {average_reward} · Errors {errors} ({error_rate}%) · Phone {phone_share}%",
                {
                    "average_seconds": "42.1", "average_score": "70.0", "average_reward": "80.0",
                    "errors": 1, "error_rate": "10.0", "phone_share": "60.0",
                },
            ),
            (
                "Aggregate player-save metrics · {starts} starts · {completed} completed · {rate}% completion · {seconds}s average session",
                {"starts": "100", "completed": "80", "rate": "80.0", "seconds": "42.1"},
            ),
            ("Difficulty calibration (completed/started · win rate · avg time): {tier_line}", {"tier_line": "Adept 4/5 · win 80% · 42s"}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:65]):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_admin_helper_result_templates_cover_all_active_player_locales(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        cases = (
            (
                "👑 **Owner Full-Unlock Complete!**\n"
                "• **Unlocked Items:** {unlocked} / {total} (100%)\n"
                "• **Achievements:** {achievements} / {achievement_total} (100%)\n"
                "• **Shop Passes & Items:** Unlocked + 10x consumables\n"
                "• **Museum & Excavation:** Lv.{museum_level} / Lv.{excavation_level}\n"
                "• **Balance:** {coins} Coins • {shards} {shard_name}",
                {
                    "unlocked": 300, "total": 500, "achievements": 20,
                    "achievement_total": 20, "museum_level": 20,
                    "excavation_level": 20, "coins": "1,000,000",
                    "shards": "500", "shard_name": "Astral Shards",
                },
            ),
            (
                "🛑 **Global Event Ended.** Drop rates and Coin income returned to normal.",
                {},
            ),
            (
                "🎉 **Global Event Started: `{name}`!**\n"
                "• **Bonus:** **x{multiplier}** Museum Coin Income & Rare+ Drop Luck\n"
                "• **Duration:** **{hours} hour(s)**",
                {"name": "Nebula Fever", "multiplier": "2.00", "hours": "6"},
            ),
            (
                "⏱️ Reset `a daily`, `a vote` and the server-wide Fissure Beacon cooldown.",
                {},
            ),
            (
                "Target: {mention}\n{summary}",
                {"mention": "@Curator", "summary": "Unlocked: 300 / 500"},
            ),
            (
                "{message} (Target: {mention})",
                {"message": "Cooldowns reset.", "mention": "@Curator"},
            ),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for template, values in cases:
                with self.subTest(locale=locale, template=template[:70]):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    rendered = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_admin_wrappers_pass_the_invoking_locale_to_localized_helpers(self):
        cog_source = Path("museum/cog.py").read_text(encoding="utf-8")
        view_source = Path("museum/views.py").read_text(encoding="utf-8")
        tree = ast.parse(cog_source)
        museum_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "MuseumGame"
        )

        def method(name):
            return next(
                node for node in museum_class.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == name
            )

        def calls_with_language(node, method_name):
            return [
                call for call in ast.walk(node)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == method_name
                and any(keyword.arg == "language" for keyword in call.keywords)
            ]

        for wrapper, target in (
            ("admin_unlock_all_cmd", "grant_full_unlock"),
            ("admin_event_cmd", "set_global_event"),
            ("admin_resetcd_cmd", "admin_reset_cooldowns"),
        ):
            with self.subTest(wrapper=wrapper):
                self.assertTrue(
                    calls_with_language(method(wrapper), target),
                    f"{wrapper} must pass the invoking player's saved language to {target}.",
                )

        self.assertTrue(
            calls_with_language(method("shop_cmd"), "set_global_event"),
            "Using a Fissure Beacon must pass the player's saved locale to the event helper.",
        )

        view_tree = ast.parse(view_source)
        fissure_calls = [
            node for node in ast.walk(view_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "set_global_event"
        ]
        self.assertTrue(fissure_calls)
        self.assertTrue(
            any(
                any(keyword.arg == "language" for keyword in call.keywords)
                and any(
                    isinstance(keyword.value, ast.Call)
                    and isinstance(keyword.value.func, ast.Name)
                    and keyword.value.func.id == "_view_locale"
                    for keyword in call.keywords if keyword.arg == "language"
                )
                for call in fissure_calls
            ),
            "The interactive Geode Fissure action must pass its view locale.",
        )

    def test_field_guide_full_and_phone_copy_is_translated_in_active_locales(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        phrases = (
            "✦ ASTRIX Field Guide",
            "Use prefix **`a `** (for example, `a index`) or the matching slash command. Start with `a start`, then choose a module.",
            "📚 Index & Collection",
            "`a index` — browse Characters, Armaments, Curios and Geodes\n"
            "`a unlock` — view your restored entries and fragments\n"
            "`a profile` — open your curator dashboard\n"
            "`a inventory` / `a progress` — inspect items and progress",
            "🏛️ Museum & Team",
            "`a museum` — view your Curios and Armaments exhibition\n"
            "`a team` — manage your character lineup\n"
            "`a team equip <character> | <armament>` — equip a restored Armament\n"
            "`a team unequip <character>` — remove its Armament",
            "🎲 Gameplay & Rewards",
            "`a pull [count] [coins|shards]` — open Supply Crates\n"
            "`a dig` → `a claim` — start and claim an expedition\n"
            "`a geode` / `a crack` — buy, select and crack Rough, Astral or event-only Primordial stones\n"
            "`a daily`, `a quest`, `a shop`, `a ach`, `a title`",
            "⚙️ Help & Status",
            "`a cooldown` — view cooldowns, events and command rate limits\n"
            "`a help` — browse the command list\n"
            "The Museum is for Curios and Armaments; Characters belong in Index and Team.",
            "ASTRIX • Explore the Multiverse Archive",
            "ASTRIX — Field Guide",
            "Quick command reference. Use prefix a or the matching slash command.",
            "Index & Collection — a index, a unlock, a profile, a inventory, a progress",
            "Museum & Team — a museum, a team, a team equip, a team unequip",
            "Gameplay & Rewards — a pull, a dig, a claim, a geode, a crack, a daily, a quest, a shop, a ach, a title",
            "Help & Status — a cooldown, a help, a phone, a language",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase[:70]):
                    translated = ui_text(locale, phrase)
                    self.assertNotEqual(translated, phrase)

    def test_auxiliary_field_guide_routes_full_and_phone_embeds_through_localized_sender(self):
        source = Path("museum/extra_cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        cog = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "ExtraMuseumCommands"
        )
        guide = next(
            node for node in cog.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "guide_cmd"
        )
        source_segment = ast.get_source_segment(source, guide) or ""
        self.assertIn("phone_view.build_embed()", source_segment)
        self.assertIn("view=phone_view", source_segment)
        self.assertIn("localize_embed(embed, language)", source_segment)
        send_helper = next(
            node for node in cog.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "_send"
        )
        helper_segment = ast.get_source_segment(source, send_helper) or ""
        self.assertIn("cog._send_localized(ctx, content, **kwargs)", helper_segment)

    def test_balance_redeem_leaderboard_and_cooldown_embeds_are_localized(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "🎁 ASTRIX Redeem Successful",
            "Your gift code has been redeemed. Rewards have been added to your account.",
            "Rewards",
            "🏆 Multiverse Museum Leaderboard",
            "Top 10 Curators",
            "Top curators ranked by restored collection, then Coins.",
            "No leaderboard entries yet.",
            "Active events, player timers and command rate limits.",
        )
        templates = (
            (
                "💰 **{username}'s Balance:** **{coins} Coins** • {shard_emoji} "
                "**{shard_name}:** **{shards}** | Streak: **{streak}d**\n"
                "🎖️ Active Title: `{title}`\n"
                "🪨 Stones: Rough **{rough}** • Astral **{astral}** • Primordial **{primordial}**",
                {
                    "username": "Curator", "coins": "12,500", "shard_emoji": "💠",
                    "shard_name": "Astral Shards", "shards": "75", "streak": 4,
                    "title": "Mythic Chosen", "rough": 2, "astral": 1, "primordial": 0,
                },
            ),
            ("⏱️ {username} — Cooldowns & Timers", {"username": "Curator"}),
            ("ASTRIX — {username}'s Cooldowns", {"username": "Curator"}),
            (
                "Page {page} of {total}",
                {"page": 1, "total": 3},
            ),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:65]):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    rendered = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_balance_command_uses_saved_locale_and_registered_dynamic_template(self):
        source = Path("museum/cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        museum_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "MuseumGame"
        )
        method = next(
            node for node in museum_class.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "bal_cmd"
        )
        segment = ast.get_source_segment(source, method) or ""
        self.assertIn('language = normalize_language(player.get("language"))', segment)
        self.assertIn("ui_text(", segment)
        self.assertIn("balance_message", segment)
        self.assertIn("_language=language", segment)

    def test_localization_scanner_preserves_fstring_placeholder_names(self):
        from scripts.audit_ui_localization import _source_text

        expression = ast.parse(
            'f"Balance for {member.display_name}: {player.get(\'coins\'):,} AP"'
        ).body[0].value
        source, dynamic = _source_text(expression)
        self.assertTrue(dynamic)
        self.assertEqual(source, "Balance for {display_name}: {coins} AP")

    def test_geode_components_v2_and_crack_result_copy_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        templates = (
            (
                "# 💎 ASTRIX / GEODE ARCHIVE\n**Wallet:** {coins} Coins\nChoose a stone below. Each Buy button stays beside its item description.",
                {"coins": "12,500"},
            ),
            (
                "## {emoji} {name}  ·  ×{owned}\nMinimum rarity: **{rarity}+** · **{cost} Coins**\n"
                "Direct unlock: **{chance}** · Bonus fragments: **+{fragments}**\n{status}\n\n"
                "Select another stone below to inspect it. Buy and Crack actions stay together here.",
                {"emoji": "💎", "name": "Astral Geode", "owned": 3, "rarity": "Epic",
                 "cost": "1,200", "chance": "25%", "fragments": 5, "status": "Available"},
            ),
            (
                "**{emoji} {name}** · Owned: **×{owned}**\n{description}\n"
                "Minimum rarity: **{rarity}+** · Direct unlock: **{chance}** · Bonus fragments: **+{fragments}**\n"
                "Price: **{cost} Coins** · {status}",
                {"emoji": "🪨", "name": "Rough Geode", "owned": 4, "description": "Starter stone",
                 "rarity": "Common", "chance": "5%", "fragments": 1, "cost": "500", "status": "Available"},
            ),
            (
                "**Crack stones**\nSelected: **{name}** · Owned: **×{owned}**",
                {"name": "Astral Geode", "owned": 3},
            ),
            (
                "Purchases and cracks are saved to your Curator profile. Only the person who opened this panel can use its controls.",
                {},
            ),
            ("Crack Result {page}/{total} · {stone_name}", {"page": 2, "total": 5, "stone_name": "Astral Geode"}),
            ("{stone_emoji} Crack Results", {"stone_emoji": "💎"}),
            ("ASTRIX • {page} of {total} results", {"page": 2, "total": 5}),
            ("Not enough Coins. Need {cost}; balance: {balance}.", {"cost": "1,200", "balance": "500"}),
            ("Purchased 1x {name}.", {"name": "Astral Geode"}),
        )
        fixed = (
            "Unknown Relic",
            "Unknown game",
            "Relic discovered.",
            "Discovery",
            "Batch Summary",
            "Event exclusive — currently unavailable",
            "Geode Event active",
            "Choose which stone to crack...",
            "Crack 1",
            "Crack 5",
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:70]):
                    localized = ui_text(locale, template)
                    self.assertNotEqual(localized, template)
                    rendered = localized.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_geode_and_crack_views_render_dynamic_copy_through_localizer(self):
        source = Path("museum/views.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        expected = {
            "GeodeSectionView": "_render",
            "GeodeCrackResultsView": "build_payload",
            "GeodeView": "build_embed",
        }
        classes = {
            node.name: node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name in expected
        }
        self.assertEqual(set(classes), set(expected))
        for class_name, method_name in expected.items():
            method = next(
                node for node in classes[class_name].body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == method_name
            )
            method_source = ast.get_source_segment(source, method) or ""
            with self.subTest(class_name=class_name):
                self.assertIn("ui_text(", method_source)


    def test_admin_info_collection_milestones_and_desktop_crack_copy(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "🏛️ Collection Milestones",
            "🎉 Rewards claimed",
            "Each collection milestone can be claimed once.",
            "No collection milestones available.",
            "🔨 Partial Fragments",
            "🏆 Unlocked",
            "💠 Bonus reward",
            "⚙️ Auto-Pass Actions",
        )
        templates = (
            ("🔎 Admin Info — {username}", {"username": "Curator"}),
            ("💰 Coins: **{coins}** • {shard_emoji} {shard_name}: **{shards}**", {
                "coins": "12,500", "shard_emoji": "💠", "shard_name": "Astral Shards", "shards": "75",
            }),
            ("🪨 Geodes: {items}", {"items": "🪨 **2** • 💎 **1**"}),
            ("🏛️ Museum level: **{museum_level}** • ⛏️ Excavation level: **{dig_level}**", {
                "museum_level": 12, "dig_level": 8,
            }),
            ("📚 Completed: **{completed}** / {total} • Fragment entries: **{fragments}**", {
                "completed": 150, "total": 400, "fragments": 3,
            }),
            ("🛍️ Passes: **{passes}** • Consumables: **{consumables}**", {"passes": 4, "consumables": 9}),
            ("🏆 Achievements: **{achievements}** / {achievement_total} • Title: `{title}`", {
                "achievements": 12, "achievement_total": 30, "title": "Archive Keeper",
            }),
            ("🔥 Daily streak: **{streak}** • Last daily: `{last_daily}`", {
                "streak": 7, "last_daily": "2026-12-20",
            }),
            ("🗳️ Last vote: `{last_vote}`", {"last_vote": "2026-12-19"}),
            ("⏳ Expedition end: `{expedition_end}`", {"expedition_end": "2026-12-21T12:00:00Z"}),
            ("ASTRIX — Collection Milestones", {}),
            ("Restored entries: {restored}. Each milestone can be claimed once.", {"restored": "1,250"}),
            ("Restored entries: **{restored}**\n\n{milestones}", {
                "restored": "1,250", "milestones": "✅ **10 entries** — 500 Coins",
            }),
            ("{mark} **{need} entries** — {coins} Coins{shard_reward}", {
                "mark": "✅", "need": 100, "coins": "5,000", "shard_reward": " + 50 Astral Shards",
            }),
            ("Rewards claimed: {entries}", {"entries": "100 entries, 250 entries"}),
            ("{count} entries", {"count": 100}),
            ("{emoji} ✨ **JACKPOT FULL RESTORATION:** **{name}** `[{game}]`!", {
                "emoji": "✨", "name": "Firefly", "game": "HSR",
            }),
            ("{emoji} Duplicate **{name}** → Refunded **+{refund} Coins**!", {
                "emoji": "✨", "name": "Firefly", "refund": "2,500",
            }),
            ("{emoji} ✨ **COMPLETED ({required}/{required}):** **{name}**!", {
                "emoji": "✨", "required": 12, "name": "Acheron",
            }),
            ("{emoji} **+{fragments}x [{name}]** (`{current}/{required}`)", {
                "emoji": "💎", "fragments": 3, "name": "Sunday", "current": 9, "required": 12,
            }),
            ("{shard_emoji} Found **+{amount} {shard_name}** inside the geode!", {
                "shard_emoji": "💠", "amount": 5, "shard_name": "Astral Shards",
            }),
            ("Auto-Pass: {items}", {"items": "Unlocked Curio"}),
            ("Achievements: {items}", {"items": "First Discovery"}),
            ("{stone_emoji} Crack Result {index}/{count} • {stone_name}", {
                "stone_emoji": "💎", "index": 2, "count": 5, "stone_name": "Astral Geode",
            }),
            ("{stone_emoji} Cracked {count}x {stone_name}", {
                "stone_emoji": "💎", "count": 5, "stone_name": "Astral Geode",
            }),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:70]):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    rendered = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_admin_info_collection_and_crack_commands_use_player_or_invoker_locale(self):
        source = Path("museum/cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        museum_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "MuseumGame"
        )

        def method(name):
            return next(
                node for node in museum_class.body
                if isinstance(node, ast.AsyncFunctionDef) and node.name == name
            )

        admin_info = ast.get_source_segment(source, method("admin_info_cmd")) or ""
        self.assertIn('normalize_language(', admin_info)
        self.assertIn('requester.get("language")', admin_info)
        self.assertIn("_language=language", admin_info)

        collection = ast.get_source_segment(source, method("collection_cmd")) or ""
        self.assertIn('normalize_language(player.get("language"))', collection)
        self.assertIn("ui_text(language", collection)
        self.assertIn("PhoneTextPager", collection)

        crack = ast.get_source_segment(source, method("_crack_cmd_locked")) or ""
        self.assertIn('normalize_language(player.get("language"))', crack)
        self.assertIn("Crack Result {index}/{count}", crack)
        self.assertIn("Cracked {count}x {stone_name}", crack)

    def test_index_unlock_components_v2_copy_is_translated_for_all_active_locales(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "Game: All",
            "Sort: A–Z",
            "Sort: Z–A",
            "Sort A–Z",
            "Sort Z–A",
            "All Entries",
            "All Games",
            "Collection type...",
            "Status / Sort...",
            "Filter by Game...",
            "Index category...",
            "Rarity / Sort...",
            "Reset filters",
            "Back to List",
            "Details",
            "No matching entries. Try another filter or search term.",
            "Search",
            "RESTORED",
            "MISSING",
            "Restored",
        )
        templates = (
            ("📚 ASTRIX Museum Index / {category}", {"category": "Characters"}),
            ("🔓 {display_name}'s Unlocked Collection", {"display_name": "Curator"}),
            (
                "**{characters} Characters** · **{armaments} Armaments** · **{count} matching entries** · Page **{page}/{total}**",
                {"characters": 120, "armaments": 240, "count": "1,072", "page": 2, "total": 12},
            ),
            ("**{count} matching entries** · Page **{page}/{total}**", {"count": "1,072", "page": 2, "total": 12}),
            ("Game: {value}", {"value": "HSR"}),
            ("Type: {value}", {"value": "Characters"}),
            ("Status: {value}", {"value": "Unlocked"}),
            ("Rarity: {value}", {"value": "Legendary"}),
            ("Search: {query}", {"query": "Firefly"}),
            ("Game · {game}", {"game": "HSR"}),
            ("Type · {type}", {"type": "Characters"}),
            ("Status · {status}", {"status": "Missing"}),
            ("Category · {category}", {"category": "Curios"}),
            ("Rarity · {rarity}", {"rarity": "Epic"}),
            ("Filters · {type_filter} · {status_filter} · {game_filter}", {
                "type_filter": "Characters", "status_filter": "All", "game_filter": "HSR",
            }),
            ("Filters · {category} · {game_filter} · {rarity_filter}", {
                "category": "Characters", "game_filter": "HSR", "rarity_filter": "Epic",
            }),
            (
                "Game: **{game}** · Section: **{section}** · Rarity: **{rarity}**",
                {"game": "HSR", "section": "Characters", "rarity": "Legendary"},
            ),
            ("Restoration: **{status}**", {"status": "Restored"}),
            ("{fragments}/{required} Fragments", {"fragments": 3, "required": 12}),
            ("**Search entries**\nFind a character, armament or catalogue entry by name.", {}),
            ("**Reset browsing**\nClear the active search, game and rarity filters.", {}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:65]):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    rendered = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_sectioned_catalog_header_and_details_are_rendered_through_locale_templates(self):
        source = Path("museum/views.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        catalog_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "_SectionedCatalogView"
        )

        def method(name):
            return next(
                node for node in catalog_class.body
                if isinstance(node, ast.FunctionDef) and node.name == name
            )

        header = ast.get_source_segment(source, method("_header")) or ""
        self.assertIn("ui_text(self.language", header)
        self.assertIn("matching entries", header)
        self.assertIn("Game: {value}", header)
        self.assertIn("Rarity: {value}", header)

        render = ast.get_source_segment(source, method("_render")) or ""
        for phrase in (
            "Search", "Reset filters", "Back to List", "Details",
            "Game: **{game}** · Section: **{section}** · Rarity: **{rarity}**",
            "Restoration: **{status}**",
            "No matching entries. Try another filter or search term.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, render)

        add_select = ast.get_source_segment(source, method("_add_select")) or ""
        self.assertIn("ui_text(self.language, placeholder)", add_select)
        self.assertIn(
            "translate_catalog_description(self.language",
            render,
            "Catalog subtitle/lore must use the offline catalog translation packs, not guess with UI phrase matching.",
        )

    def test_inventory_and_team_component_copy_is_translated(self):
        from museum.language_policy import SELECTABLE_LANGUAGE_CODES

        fixed = (
            "🎒 {display_name}'s Inventory",
            "ASTRIX • Your owned items, sorted by rarity",
            "Choose inventory category...",
            "Sort inventory alphabetically...",
            "Search",
            "Clear Search",
            "No owned entries found in this category.",
            "Category · Armaments",
            "Category · Curios",
            "Category · Geodes",
            "Category · Fragments",
            "Category · Passes & Items",
            "Sort: A–Z",
            "Sort: Z–A",
            "Edit Team Slot {slot}",
            "Enter a restored character name",
            "Enter a restored Armament name",
            "Character name (blank clears slot)",
            "Armament name (blank unequips)",
            "Assign a restored Character to this slot.",
            "Empty",
            "None",
            "Edit",
            "Assign",
            "ON",
            "OFF",
            "Locked",
            "Clear Team",
            "Refresh",
            "Hide details",
            "Show details",
            "Only the curator who opened this Team panel can edit it.",
            "Team updated. Reopen your Team panel to see the latest lineup.",
            "Category · {category}",
            "Minimum rarity: {rarity} • Use a crack command",
            "{game} • {quantity}/{required} fragments",
            "{category} • Consumable",
            "Consumable",
            "Owned",
        )
        templates = (
            ("💰 Coins: **{coins}** • {shard_emoji} {shard_name}: **{shards}**", {
                "coins": "10,000", "shard_emoji": "💠", "shard_name": "Astral Shards", "shards": "50",
            }),
            (
                "{balance}\n\n**{category_emoji} {category}** • {count} items{query_line}\n\n"
                "{body}\n\nPage {page}/{total} • {count} items total",
                {"balance": "Wallet", "category_emoji": "⚔️", "category": "Armaments", "count": "4",
                 "query_line": "", "body": "Example Armament", "page": 1, "total": 1},
            ),
            ("💰 Coins: **{coins}** • {shard_emoji} {shard_name}: **{shards}**", {
                "coins": "10,000", "shard_emoji": "💠", "shard_name": "Astral Shards", "shards": "50",
            }),
            ("{game} • {section} • Restored", {"game": "HSR", "section": "Armaments"}),
            ("{category} • Consumable", {"category": "Resource"}),
            ("🎒 {display_name}'s Inventory", {"display_name": "Curator"}),
            ("Edit Team Slot {slot}", {"slot": 2}),
            ("{name} is not a restored Character in your collection.", {"name": "Firefly"}),
            ("{name} is already assigned to Slot {slot}.", {"name": "Acheron", "slot": 1}),
            ("{name} is not a restored Armament in your collection.", {"name": "Signature"}),
            ("**Team totals:** +{coin_bonus} Coins · +{luck_bonus} Luck · +{synergy_bonus} Synergy · +{extra_drop} bonus fragments · +{geode_chance} Geode chance · +{fragment_chance} Fragment chance", {
                "coin_bonus": "10%", "luck_bonus": "5%", "synergy_bonus": "0.20", "extra_drop": 1,
                "geode_chance": "2.0%", "fragment_chance": "3.0%",
            }),
            (" · ×{team_amp} Team Amplification", {"team_amp": "1.25"}),
            ("# 👥 {display_name}'s Active Team\n**Museum Synergy:** ×{synergy} · **Slots:** {slots}/4\n{page}{bonus}", {
                "display_name": "Curator", "synergy": "1.25", "slots": 3, "page": "", "bonus": "Team totals",
            }),
            ("**Slot {slot} · {member}**\n{game} · {rarity}\nArmament: **{armament}**", {
                "slot": 1, "member": "Firefly", "game": "HSR", "rarity": "Legendary", "armament": "Signature",
            }),
            ("**Auto Equip Best**\n{description}", {"description": "Requires the Auto-Equip Best pass."}),
        )
        for locale in SELECTABLE_LANGUAGE_CODES:
            if locale == "en":
                continue
            for phrase in fixed:
                with self.subTest(locale=locale, phrase=phrase):
                    translated = ui_text(locale, phrase)
                    self.assertNotEqual(translated, phrase)
            for template, values in templates:
                with self.subTest(locale=locale, template=template[:70]):
                    translated = ui_text(locale, template)
                    self.assertNotEqual(translated, template)
                    rendered = translated.format(**values)
                    for value in values.values():
                        self.assertIn(str(value), rendered)

    def test_team_and_inventory_renderers_use_the_saved_locale(self):
        source = Path("museum/views.py").read_text(encoding="utf-8")
        tree = ast.parse(source)

        inventory_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "InventoryView"
        )
        inventory_build = next(
            node for node in inventory_class.body
            if isinstance(node, ast.FunctionDef) and node.name == "build_embed"
        )
        inventory_source = ast.get_source_segment(source, inventory_build) or ""
        self.assertIn("language = _view_locale(self)", inventory_source)
        self.assertIn("ui_text(language", inventory_source)
        inventory_controls = next(
            node for node in inventory_class.body
            if isinstance(node, ast.FunctionDef) and node.name == "_rebuild_controls"
        )
        inventory_control_source = ast.get_source_segment(source, inventory_controls) or ""
        self.assertIn("ui_text(_view_locale(self)", inventory_control_source)

        team_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SectionedTeamView"
        )
        team_render = next(
            node for node in team_class.body
            if isinstance(node, ast.FunctionDef) and node.name == "_render"
        )
        team_source = ast.get_source_segment(source, team_render) or ""
        for phrase in (
            "Team totals:", "Active Team", "Auto Equip Best", "Clear Team", "Refresh Team",
        ):
            self.assertIn(phrase, team_source)

        modal_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "_TeamSlotSectionModal"
        )
        modal_init = next(
            node for node in modal_class.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        modal_source = ast.get_source_segment(source, modal_init) or ""
        self.assertIn("ui_text(self.language", modal_source)
        self.assertIn("localize_modal(self, _view_locale(parent))", modal_source)

    def test_community_server_locale_does_not_enable_future_languages(self):
        source = Path("museum/community.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_guild_ui_language"
        )
        segment = ast.get_source_segment(source, function) or ""
        self.assertIn('("vi", "ja", "hi", "ko")', segment)
        self.assertNotIn('"es"', segment)
        self.assertNotIn('"fr"', segment)
        self.assertNotIn('"de"', segment)

    def test_game_role_option_description_and_results_are_localized(self):
        source = Path("museum/community.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        role_select = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "GameRoleSelect"
        )
        init = next(node for node in role_select.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
        callback = next(node for node in role_select.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "callback")
        init_source = ast.get_source_segment(source, init) or ""
        callback_source = ast.get_source_segment(source, callback) or ""
        self.assertIn('ui_text(self.language, "{action} {role}")', init_source)
        self.assertIn('ui_text(language, "Added: {role}")', callback_source)
        self.assertIn('ui_text(language, "Removed: {role}")', callback_source)

class FieldGuideMuseumScopeTests(unittest.TestCase):
    def test_field_guide_describes_a_curio_only_museum_in_all_active_locales(self):
        source = Path("museum/extra_cog.py").read_text(encoding="utf-8")
        self.assertIn("curate your restored ASTRIX Curios only", source)
        self.assertIn(
            "The Museum displays Curios only. Characters and Armaments are managed in Index, Unlock and Inventory.",
            source,
        )
        self.assertNotIn("view your Curios and Armaments exhibition", source)
        self.assertNotIn("Museum is for Curios and Armaments", source)

        phrase = (
            "The Museum displays Curios only. Characters and Armaments are managed "
            "in Index, Unlock and Inventory."
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, phrase), phrase)
