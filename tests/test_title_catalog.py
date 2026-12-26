import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TitleCatalogSurfaceTests(unittest.TestCase):
    def test_ach_command_uses_complete_title_catalog_view(self):
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        config = (ROOT / "museum" / "config.py").read_text(encoding="utf-8")
        self.assertIn("TitleCatalogView,", cog)
        self.assertIn("view = TitleCatalogView(", cog)
        self.assertIn("class TitleCatalogView(AstrixView):", views)
        self.assertIn("self.catalog = [dict(item) for item in ACHIEVEMENTS]", views)
        self.assertIn('name="ach"', cog)
        self.assertIn('aliases=["achievements", "titles"]', cog)
        self.assertIn('name="title"', cog)
        self.assertIn("TITLE_TO_ACH", config)
        profile_route = views.split('elif destination == "achievements":', 1)[1].split(
            "if target_view is None:", 1
        )[0]
        self.assertIn("TitleCatalogView(", profile_route)
        self.assertNotIn("AchievementsView(", profile_route)

    def test_catalog_exposes_locked_owned_and_equip_states(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        for phrase in ("LOCKED", "UNLOCKED", "EQUIPPED", "Unlock condition:",
                       "Effect:", "Equip · {title}", "Unequip", "_is_owned"):
            self.assertIn(phrase, views)
        self.assertIn('currently_equipped = str(player.get("equipped_title") or "")', views)
        self.assertIn('if currently_equipped.casefold() == match.casefold():', views)
        self.assertIn('player["equipped_title"] = match', views)
        self.assertIn("await self.cog._save_data(data)", views)
        self.assertIn('ui_text(self.language, "Unequip" if is_equipped else f"Equip · {title}")', views)
        self.assertIn('status_label = ui_text(self.language, status)', views)
        self.assertIn('condition = ui_text(self.language, item.get("desc") or "See achievement details.")', views)
        self.assertIn('description=ui_text(self.language, description)', views)

    def test_catalog_keeps_arcade_titles_and_phone_pagination(self):
        views = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        self.assertIn('self.player.get("astral_arcade_titles")', views)
        self.assertIn('self.per_page = 3 if self.phone_mode else self.PER_PAGE', views)
        self.assertIn('for cosmetic_id, cosmetic in COSMETIC_CATALOG.items():', views)
        self.assertIn('Purchase from the Astral Arcade AP shop for', views)
        self.assertIn('season_score_required', views)
        self.assertIn('for milestone in SEASON_MILESTONES:', views)
        self.assertIn('astral_arcade_seasonal_cosmetics', views)
        self.assertIn('legacy_titles.append(self.player.get("equipped_title"))', views)
        self.assertIn('title == self.equipped.casefold()', views)
        self.assertIn('equip_cosmetic(player, cosmetic_id)', views)
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        self.assertIn('phone_mode=is_phone_mode(player)', cog)
        self.assertIn('seasonal_title_ids = {', cog)
        self.assertIn('equip_cosmetic(player, cosmetic_id)', cog)
        self.assertIn('unequip_cosmetic(player, "title")', cog)
        self.assertIn('season_for_week(datetime.now(timezone.utc).strftime("%G-W%V"))', cog)
        self.assertIn('Equip an unlocked achievement, AP shop, or seasonal Title', cog)

    def test_title_command_localizes_dynamic_feedback(self):
        cog = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        self.assertIn('ui_text(language, "❌ Title `{title}` not unlocked.")', cog)
        self.assertIn('ui_text(language, "🎖️ {state} Title **`{title}`** — **{effect}**")', cog)
        self.assertIn('effect=ui_text(language, buff_text)', cog)

    def test_unequipping_seasonal_title_restores_previous_title(self):
        from museum.arcade_progression import unequip_cosmetic
        player = {
            "equipped_title": "Seasonal Vanguard",
            "astral_arcade_seasonal_equipped_title": "seasonal_vanguard_title",
            "astral_arcade_seasonal_equipped_season_title": "2026-S01",
            "astral_arcade_seasonal_previous_title": "Astral Wayfarer",
        }
        result = unequip_cosmetic(player, "title")
        self.assertTrue(result["ok"])
        self.assertEqual(player["equipped_title"], "Astral Wayfarer")
        self.assertNotIn("astral_arcade_seasonal_equipped_title", player)
        self.assertNotIn("astral_arcade_seasonal_equipped_season_title", player)
        self.assertNotIn("astral_arcade_seasonal_previous_title", player)

    def test_title_archive_copy_is_translated_in_all_active_languages(self):
        from museum.i18n import PHRASES
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                phrases = PHRASES[locale]
                self.assertIn("Unlock condition:", phrases)
                self.assertIn("Effect:", phrases)
                self.assertIn("Win your first Constellation Memory challenge.", phrases)
                self.assertIn("Reach {points} season points and purchase for {cost} AP during the active season.", phrases)
                self.assertIn("Previously earned or equipped Title retained from player data.", phrases)
                self.assertIn("Unequip", phrases)
                self.assertIn("That Title is no longer unlocked.", phrases)
                self.assertIn("❌ Title `{title}` not unlocked.", phrases)
                self.assertIn("❌ Title `{title}` is no longer unlocked.", phrases)
                self.assertIn("🎖️ {state} Title **`{title}`** — **{effect}**", phrases)
                self.assertIn("Equipped", phrases)
                self.assertIn("Unequipped", phrases)
                for effect in ("Cosmetic title", "+5% Coin Income", "+8% Coin Income",
                               "+10% Coin Income", "+12% Coin Income", "+15% Coin Income",
                               "+10% Rare+ Luck", "+15% Rare+ Luck", "+20% Rare+ Luck",
                               "+25% Rare+ Luck", "+1 Extra Expedition Drop"):
                    self.assertIn(effect, phrases)


if __name__ == "__main__":
    unittest.main()
