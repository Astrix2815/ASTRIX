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
        # The legacy guild-name template has the same shape but intentionally
        # stays in English for Japanese. The survey-ID template must still be
        # tried and translated instead of returning on that no-op match.
        self.assertEqual(
            ui_text("ja", "Community Pulse · Q7M2"),
            "コミュニティパルス · Q7M2",
        )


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
