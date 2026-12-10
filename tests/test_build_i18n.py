import unittest

from museum.build_i18n import build_text


class BuildLocalizationTests(unittest.TestCase):
    def test_build_archive_picker_copy_is_localized_for_all_supported_locales(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(build_text(locale, "Character Selection"), "Character Selection")
                self.assertNotEqual(build_text(locale, "CHARACTERS FOUND"), "CHARACTERS FOUND")
                self.assertNotEqual(build_text(locale, "ARCHIVE CONTROLS"), "ARCHIVE CONTROLS")
                self.assertNotEqual(build_text(locale, "Weapon verified"), "Weapon verified")
                self.assertNotEqual(build_text(locale, "Research pending"), "Research pending")

    def test_build_banner_labels_are_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(build_text(locale, "CHARACTER PROFILE"), "CHARACTER PROFILE")
                self.assertNotEqual(build_text(locale, "TEAM SYNERGY BLUEPRINT"), "TEAM SYNERGY BLUEPRINT")
                self.assertNotEqual(build_text(locale, "WEAPON FIT METHODOLOGY"), "WEAPON FIT METHODOLOGY")

    def test_dynamic_build_confirmation_preserves_character_name(self):
        self.assertEqual(
            build_text("vi", "✦ Opened the Build Guide for **Acheron**."),
            "✦ Đã mở Hướng dẫn Build cho **Acheron**.",
        )

    def test_canonical_character_names_are_not_translated(self):
        self.assertEqual(build_text("vi", "Acheron"), "Acheron")


if __name__ == "__main__":
    unittest.main()
