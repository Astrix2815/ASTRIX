import tempfile
import unittest
from pathlib import Path

from museum.i18n import ui_text


class LocalizationClosureTests(unittest.TestCase):
    def test_curio_museum_and_resonance_copy_exists_in_all_active_locales(self):
        phrases = (
            "Search Curio Archive",
            "Curio name or keyword",
            "All Curio Collections",
            "Weapon compatibility",
            "Research status",
            "ASTRIX Resonance · Scores are ASTRIX design values, not source-game DPS simulations.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
        translated = ui_text("vi", "Special Bond: **{bond}**").format(bond="Example")
        self.assertEqual(translated, "Liên kết đặc biệt: **Example**")
        self.assertEqual(
            ui_text("vi", "Special Bond: **Astra**"),
            "Liên kết đặc biệt: **Astra**",
        )
        expected_bonds = {
            "vi": "Liên kết đặc biệt: **Astra**",
            "ja": "特別な絆：**Astra**",
            "zh-CN": "特殊羁绊：**Astra**",
            "hi": "विशेष बंधन: **Astra**",
            "ko": "특별한 유대: **Astra**",
        }
        for locale, expected in expected_bonds.items():
            with self.subTest(locale=locale):
                self.assertEqual(
                    ui_text(locale, "Special Bond: **{bond}**").format(bond="Astra"),
                    expected,
                )
        # The legacy guild-name template now has a Japanese translation too;
        # it must not mask the localized survey-ID form when both can match.
        self.assertEqual(
            ui_text("ja", "Community Pulse · Q7M2"),
            "コミュニティパルス · Q7M2",
        )


    def test_geode_rates_and_descriptions_are_localized(self):
        phrases = (
            "Guaranteed **Rare+** roll • **60%** full item unlock, else **+1** fragment.",
            "Guaranteed **Epic+** roll • **60%** full item unlock, else **+2** fragments.",
            "**[Event Exclusive]** Guaranteed **Legendary+** roll • **60%** instant unlock!",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    translated = ui_text(locale, phrase)
                    self.assertNotEqual(translated, phrase)
                    self.assertIn("60%", translated)

    def test_resonance_and_resource_templates_are_localized(self):
        expected = {
            "vi": ("Cộng hưởng Astral", "Xu", "Mảnh Astral"),
            "ja": ("星界共鳴", "コイン", "アストラルシャード"),
            "zh-CN": ("星界共鸣", "金币", "星界碎片"),
            "hi": ("एस्ट्रल अनुनाद", "सिक्के", "तारकीय शार्ड"),
            "ko": ("별의 공명", "코인", "아스트랄 파편"),
        }
        for locale, (resonance, coins, shards) in expected.items():
            with self.subTest(locale=locale):
                title = ui_text(locale, "✦ {name} — Astral Resonance").format(name="Astra")
                self.assertIn(resonance, title)
                self.assertEqual(ui_text(locale, "**{balance} Coins**").format(balance="2,500"),
                                 f"**2,500 {coins}**")
                self.assertEqual(
                    ui_text(locale, "**{int}** Coins\n**{int}** Astral Shards").format(int=120),
                    f"**120** {coins}\n**120** {shards}",
                )

    def test_redeem_private_copy_templates_cover_all_active_locales(self):
        phrase = "Your redeem code:\n```{value}```\nUse `/redeem {value}` or `a redeem {value}`."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                translated = ui_text(locale, phrase).format(value="ASTRIX100")
                self.assertNotIn("Your redeem code", translated)
                self.assertIn("ASTRIX100", translated)

    def test_inventory_status_labels_translate_each_component(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, "Automation"), "Automation")
                self.assertNotEqual(ui_text(locale, "ON"), "ON")
                self.assertNotEqual(ui_text(locale, "Owned"), "Owned")
                self.assertNotEqual(ui_text(locale, "Consumable"), "Consumable")
    def test_collection_count_and_crack_fallback_are_localized(self):
        for locale, expected in (
            ("vi", "12 mục trong bộ sưu tập"),
            ("ja", "コレクション項目 12 件"),
            ("zh-CN", "12 个收藏条目"),
            ("hi", "संग्रह की 12 प्रविष्टियाँ"),
            ("ko", "컬렉션 항목 12개"),
        ):
            with self.subTest(locale=locale):
                self.assertEqual(
                    ui_text(locale, "{count} collection entries").format(count=12),
                    expected,
                )
                self.assertNotEqual(ui_text(locale, "Unknown Entry"), "Unknown Entry")
                self.assertNotEqual(ui_text(locale, "Entry discovered."), "Entry discovered.")

    def test_crack_reward_keeps_localized_astral_shards_name(self):
        source = (
            Path(__file__).resolve().parents[1] / "museum" / "cog.py"
        ).read_text(encoding="utf-8")
        crack_start = source.index("async def _crack_cmd_locked")
        next_method = source.find(
            "async def ", crack_start + len("async def _crack_cmd_locked")
        )
        crack_handler = source[crack_start:next_method if next_method >= 0 else None]
        self.assertIn(
            'shard_name = ui_text(language, str(SHARD_CURRENCY.get("name", "Astral Shards")))',
            crack_handler,
        )
        self.assertNotIn(
            'shard_name = SHARD_CURRENCY.get("name", "Astral Shards")',
            crack_handler,
        )

    def test_dynamic_fstring_templates_use_registered_translations(self):
        from scripts.audit_ui_localization import scan_python_file
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = (
                "import discord\n"
                "def make(bond):\n"
                "    return discord.Embed(description=f'Special Bond: **{bond}**')\n"
            )
            path = root / "dynamic_ui.py"
            path.write_text(source, encoding="utf-8")
            findings = scan_python_file(path, root)
        self.assertEqual(findings, [])
