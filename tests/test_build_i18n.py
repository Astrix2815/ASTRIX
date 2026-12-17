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

    def test_generated_arcade_prompts_translate_into_vietnamese(self):
        samples = (
            "TEMPORAL ORDER AUDIT · WRITTEN INVESTIGATION",
            "Reconstruct the event order. Identify the contradictory relation and write it as",
            "Prove the direction using the complete chain; no answer choices are provided.",
            "FRACTURE / ENERGY ROUTING",
            "Inspect every active connection, isolate the only overloaded link, connect all stable links, and align the misdirected crystal node.",
            "Recover the key in Key Lab, reverse the Vigenere layer, then undo the Caesar shift. Submit the exact archive phrase.",
            "ASTRAL RAID / TACTICAL INCIDENT",
            "Build a three-turn response plan by applying the doctrine to each telegraphed intent. Coordinate and spend skill energy deliberately.",
        )
        for phrase in samples:
            with self.subTest(phrase=phrase):
                self.assertNotEqual(build_text("vi", phrase), phrase)

    def test_canonical_character_names_are_not_translated(self):
        self.assertEqual(build_text("vi", "Acheron"), "Acheron")


    def test_profile_banner_artwork_copy_is_localized_for_all_supported_locales(self):
        samples = {
            "vi": {
                "CURATOR LV.104": "GIÁM TUYỂN CẤP 104",
                "STREAK  7D": "CHUỖI ĐIỂM DANH  7 NGÀY",
                "COLLECTION  42.5%": "BỘ SƯU TẬP  42.5%",
                "ACTIVE TEAM LINEUP": "ĐỘI HÌNH ĐANG SỬ DỤNG",
                "RESOURCES  /  VAULT": "TÀI NGUYÊN  /  KHO LƯU TRỮ",
                "PROGRESSION  /  ARCHIVE": "TIẾN TRÌNH  /  LƯU TRỮ",
            },
            "ja": {
                "CURATOR LV.104": "キュレーター Lv.104",
                "STREAK  7D": "連続ログイン  7日",
                "COLLECTION  42.5%": "コレクション  42.5%",
                "ACTIVE TEAM LINEUP": "現在のチーム編成",
                "RESOURCES  /  VAULT": "リソース  /  保管庫",
                "PROGRESSION  /  ARCHIVE": "進行状況  /  アーカイブ",
            },
            "zh-CN": {
                "CURATOR LV.104": "馆长等级 104",
                "STREAK  7D": "连续签到  7 天",
                "COLLECTION  42.5%": "收藏进度  42.5%",
                "ACTIVE TEAM LINEUP": "当前队伍阵容",
                "RESOURCES  /  VAULT": "资源  /  仓库",
                "PROGRESSION  /  ARCHIVE": "成长进度  /  档案",
            },
            "hi": {
                "CURATOR LV.104": "क्यूरेटर स्तर 104",
                "STREAK  7D": "लगातार उपस्थिति  7 दिन",
                "COLLECTION  42.5%": "संग्रह  42.5%",
                "ACTIVE TEAM LINEUP": "सक्रिय टीम संरचना",
                "RESOURCES  /  VAULT": "संसाधन  /  भंडार",
                "PROGRESSION  /  ARCHIVE": "प्रगति  /  अभिलेख",
            },
            "ko": {
                "CURATOR LV.104": "큐레이터 레벨 104",
                "STREAK  7D": "연속 출석  7일",
                "COLLECTION  42.5%": "컬렉션  42.5%",
                "ACTIVE TEAM LINEUP": "현재 팀 편성",
                "RESOURCES  /  VAULT": "자원  /  보관함",
                "PROGRESSION  /  ARCHIVE": "진행 상황  /  아카이브",
            },
        }
        for locale, phrases in samples.items():
            for source, expected in phrases.items():
                with self.subTest(locale=locale, source=source):
                    self.assertEqual(build_text(locale, source), expected)
        for locale in samples:
            self.assertEqual(build_text(locale, "Mythic Chosen"), "Mythic Chosen")


if __name__ == "__main__":
    unittest.main()
