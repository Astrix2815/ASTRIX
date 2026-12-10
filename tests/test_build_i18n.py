import unittest

from museum.build_i18n import build_text, build_catalog_text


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


    def test_all_build_banner_fallback_copy_is_localized(self):
        phrases = (
            "BEST COMPATIBLE WEAPON", "FIT SCORE BREAKDOWN", "BUILD OVERVIEW",
            "BUILD EQUIPMENT", "BUILD SYNERGY", "BUILD ADVANCED",
            "CHARACTER PROFILE", "RECOMMENDED BUILD", "BUILD SNAPSHOT",
            "WEAPON FAMILY", "GAMEPLAY FOCUS", "ALTERNATIVE WEAPONS",
            "EQUIPMENT AFFINITY & STAT PRIORITY", "ASTRIX STAT PRIORITY",
            "FOCUS TAGS", "TEAM SYNERGY BLUEPRINT", "CORE CHARACTER",
            "ASTRIX SYNERGY LOGIC", "CROSS-GAME BONDS",
            "COMBAT LOOP & SKILL PRIORITY", "ROTATION / COMBAT LOOP",
            "SKILL PRIORITY", "WEAPON FIT METHODOLOGY",
            "No verified compatible weapon candidates are available.",
            "No equipment affinity has been curated yet.",
            "Combat loop has not been curated yet.",
            "Skill priority has not been curated yet.",
            "ASTRIX design score only. It is not a source-game damage or DPS simulation.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(build_text(locale, phrase), phrase)

    def test_dynamic_build_confirmation_preserves_character_name(self):
        self.assertEqual(
            build_text("vi", "✦ Opened the Build Guide for **Acheron**."),
            "✦ Đã mở Hướng dẫn Build cho **Acheron**.",
        )

    def test_generated_combat_copy_is_localized(self):
        self.assertNotEqual(
            build_text("vi", "Stabilize the team → restore resources → refresh sustain before the next pressure window."),
            "Stabilize the team → restore resources → refresh sustain before the next pressure window.",
        )
        self.assertNotEqual(
            build_text("ja", "Healing / Support Skill → Core Passive → Ultimate → Basic Attack"),
            "Healing / Support Skill → Core Passive → Ultimate → Basic Attack",
        )

    def test_curated_character_weapon_notes_are_localized(self):
        note = "Peak finisher profile; accelerates the ASTRIX burst loop."
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(build_text(locale, note), note)

    def test_dynamic_equipment_affinity_template_preserves_focus(self):
        translated = build_catalog_text(
            "vi",
            "Choose set effects that reinforce team_amp / break while preserving rotation uptime; do not sacrifice the character's core stat priorities.",
        )
        self.assertIn("khuếch đại đội hình", translated)
        self.assertIn("phá vỡ", translated)
        self.assertNotIn("Choose set effects", translated)

    def test_canonical_character_names_are_not_translated(self):
        self.assertEqual(build_text("vi", "Acheron"), "Acheron")


if __name__ == "__main__":
    unittest.main()
