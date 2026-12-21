import unittest
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image

from museum.build_guides import (
    GAME_GUIDE_SOURCES,
    GAME_BUILD_SOURCES,
    GUIDE_ROSTERS,
    get_all_build_records,
    get_build_game_for_channel,
    BUILD_CHANNELS,
    list_game_guides,
    resolve_build_guide,
)
from museum.build_view import _find_uploaded_build_art, _resolve_build_artwork


class BuildGuideDirectoryTests(unittest.TestCase):
    def test_build_picker_has_safe_pc_fallback_when_player_lookup_fails(self):
        from museum.build_view import BuildCharacterPickerView

        class BrokenCog:
            def _get_player(self, user_id, data):
                raise RuntimeError("temporary save read failure")

            def _load_saves(self):
                raise RuntimeError("temporary save read failure")

        view = BuildCharacterPickerView(BrokenCog(), 123)
        self.assertFalse(view.phone_mode)
        self.assertEqual(view.PER_PAGE, 25)
        self.assertLessEqual(len(view.children), 5)

    def test_per_game_build_data_modules_own_the_supplied_channel_ids(self):
        from museum.build_data import GAME_CHANNELS
        self.assertEqual(
            GAME_CHANNELS,
            {
                "HSR": 1576594583377150174,
                "ZZZ": 1576594655116664942,
                "GI": 1576594621016973433,
                "AE": 1576972223208755272,
                "WUWA": 1576594542298140702,
            },
        )

    def test_each_game_has_its_dedicated_discord_channel(self):
        self.assertEqual(
            BUILD_CHANNELS,
            {
                1576594583377150174: "HSR",
                1576594655116664942: "ZZZ",
                1576594621016973433: "GI",
                1576972223208755272: "AE",
                1576594542298140702: "WUWA",
            },
        )
        for channel_id, game in BUILD_CHANNELS.items():
            with self.subTest(channel_id=channel_id):
                self.assertEqual(get_build_game_for_channel(channel_id), game)

    def test_public_game_commands_work_in_any_guild_channel(self):
        from museum.build_guides import is_build_game_channel
        # These channel IDs belong only to the developer's own guild. The
        # public command itself selects the game, so other guilds need no
        # matching channel IDs or category names.
        for game in ("HSR", "GI", "WUWA", "ZZZ", "AE"):
            with self.subTest(game=game):
                self.assertTrue(is_build_game_channel(1576594583377150174, None, game))
                self.assertTrue(is_build_game_channel(999999999, None, game))
                self.assertTrue(is_build_game_channel(None, None, game))
                self.assertTrue(is_build_game_channel(999999999, 1576594655116664942, game))
        self.assertFalse(is_build_game_channel(None, None, "UNKNOWN"))

    def test_public_build_lookup_handler_does_not_enforce_developer_channel_ids(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "bot.py").read_text(encoding="utf-8")
        lookup = source.split("async def _send_character_lookup", 1)[1].split(
            "@bot.hybrid_command(", 1
        )[0]
        self.assertNotIn("is_build_game_channel", lookup)
        self.assertNotIn("assigned game channel", lookup)
        help_view = source.split("class HelpMenuView", 1)[1].split(
            '@bot.hybrid_command(name="help"', 1
        )[0]
        self.assertIn("Use any channel; each command selects its own game.", help_view)

    def test_public_build_channel_guidance_is_localized_for_all_active_locales(self):
        from museum.help_i18n import HELP_PHRASES

        phrases = (
            "Browse the {game} roster, or add a character name to open its Build Data entry with artwork and source links.",
            "Use any channel; each command selects its own game. These lookups are separate from the Museum's a build feature.",
            "Browse cross-game Armament recommendations for all five supported games. Works in any channel; no per-game Build channel is required.",
            "Open the Build Archive and choose its game (HSR, GI, WUWA, ZZZ or AE). It uses artwork from images/; external game-folder images belong to per-game Build Data commands.",
            "Enable or disable private DMs when game cooldowns end.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertIn(phrase, HELP_PHRASES.get(locale, {}))
                    self.assertTrue(HELP_PHRASES[locale][phrase].strip())


    def test_build_channel_mapping_supports_threads_and_rejects_unknown_channels(self):
        self.assertEqual(
            get_build_game_for_channel(999999999, 1576594583377150174),
            "HSR",
        )
        self.assertIsNone(get_build_game_for_channel(999999999))
        self.assertIsNone(get_build_game_for_channel(None, None))

    def test_all_supported_games_have_388_indexed_name_or_form_entries(self):
        self.assertEqual(set(GUIDE_ROSTERS), {"HSR", "GI", "WUWA", "ZZZ", "AE"})
        self.assertGreaterEqual(len(GUIDE_ROSTERS["GI"]), 131)
        self.assertIn("Anastasya", GUIDE_ROSTERS["GI"])
        self.assertIn("Danica", GUIDE_ROSTERS["GI"])
        self.assertEqual(
            len(get_all_build_records()),
            sum(map(len, GUIDE_ROSTERS.values())),
        )

    def test_every_game_has_multiple_independent_reference_sites(self):
        guides = {item["game"]: item for item in list_game_guides()}
        self.assertEqual(set(guides), set(GAME_GUIDE_SOURCES))
        for game, guide in guides.items():
            self.assertTrue(guide["index_url"].startswith("https://"))
            self.assertGreaterEqual(len(GAME_BUILD_SOURCES[game]), 3)
            self.assertGreaterEqual(len(guide["sources"]), 3)
            self.assertGreater(guide["character_count"], 0, game)

    def test_every_index_entry_has_character_specific_source_searches(self):
        records = get_all_build_records()
        self.assertEqual(len(records), 388)
        for record in records:
            with self.subTest(game=record["game"], name=record["name"]):
                self.assertGreaterEqual(len(record["sources"]), 3)
                self.assertTrue(
                    all(source["url"].startswith("https://")
                        for source in record["sources"])
                )
                self.assertTrue(
                    all(source["index_url"].startswith("https://")
                        for source in record["sources"])
                )

    def test_resolves_example_characters_for_every_game(self):
        expected = {
            "Acheron": "HSR",
            "Furina": "GI",
            "Zhongli": "GI",
            "Aalto": "WUWA",
            "Miyabi": "ZZZ",
            "Endministrator": "AE",
        }
        for query, game in expected.items():
            with self.subTest(query=query):
                guide = resolve_build_guide(query)
                self.assertIsNotNone(guide)
                self.assertEqual(guide["game"], game)
                self.assertGreaterEqual(len(guide["sources"]), 3)
                self.assertIn(query.lower().split()[0], guide["sources"][0]["url"].lower())

    def test_game_prefix_disambiguates_duplicate_names(self):
        self.assertIsNone(resolve_build_guide("Lucy"))
        wuwa = resolve_build_guide("WUWA Lucy")
        zzz = resolve_build_guide("ZZZ Lucy")
        self.assertEqual(wuwa["game"], "WUWA")
        self.assertEqual(zzz["game"], "ZZZ")
        self.assertEqual(wuwa["name"], "Lucy")
        self.assertEqual(zzz["name"], "Lucy")

    def test_astrix_aliases_resolve(self):
        self.assertEqual(resolve_build_guide("Hoshimi Miyabi")["game"], "ZZZ")
        self.assertEqual(resolve_build_guide("Silver Wolf Lv.999")["game"], "HSR")
        self.assertEqual(resolve_build_guide("Dan Heng • Imbibitor Lunae")["game"], "HSR")

    def test_duplicate_build_names_resolve_inside_the_requested_game(self):
        from museum.resonance import get_recommendations
        wuwa = get_recommendations("WUWA Lucy")
        zzz = get_recommendations("ZZZ Lucy")
        self.assertIsNotNone(wuwa)
        self.assertIsNotNone(zzz)
        self.assertEqual(wuwa["game"], "WUWA")
        self.assertEqual(zzz["game"], "ZZZ")


    def test_build_recommendations_expose_optional_curated_mobile_sections(self):
        from museum.resonance import get_recommendations
        result = get_recommendations("Acheron")
        self.assertIsNotNone(result)
        self.assertEqual(result["build_schema_version"], 2)
        self.assertIn("equipment_sets", result)
        self.assertIn("main_stats", result)
        self.assertIn("substat_priority", result)
        self.assertIn("recommended_team", result)
        self.assertIn("alternative_teams", result)
        self.assertIn("situational_recommendations", result)
        # The schema adds fields, but never fabricates data for profiles that
        # have not had those sections curated.
        self.assertEqual(result["equipment_sets"], ())
        self.assertEqual(result["recommended_team"], ())

    def test_build_art_resolver_accepts_root_game_folder_artwork(self):
        with tempfile.TemporaryDirectory() as root:
            game_dir = os.path.join(root, "hsr")
            os.makedirs(game_dir)
            build_art = os.path.join(game_dir, "Acheron.png")
            Image.new("RGB", (600, 900)).save(build_art)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                self.assertEqual(
                    _find_uploaded_build_art({"game": "HSR", "name": "Acheron"}),
                    build_art,
                )

    def test_build_art_resolver_accepts_explicit_build_assets_only(self):
        with tempfile.TemporaryDirectory() as root:
            game_dir = os.path.join(root, "hsr")
            os.makedirs(game_dir)
            build_art = os.path.join(game_dir, "Acheron_build.png")
            Image.new("RGB", (1200, 700)).save(build_art)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                self.assertEqual(
                    _find_uploaded_build_art({"game": "HSR", "name": "Acheron"}),
                    build_art,
                )

    def test_robin_summeretto_build_art_accepts_compact_variant_slug(self):
        with tempfile.TemporaryDirectory() as root:
            build_dir = os.path.join(root, "hsr")
            os.makedirs(build_dir)
            build_art = os.path.join(build_dir, "robinsummer.png")
            base_art = os.path.join(build_dir, "robin.png")
            # A variant must win over the base character even when both exist.
            Image.new("RGB", (700, 1200)).save(build_art)
            Image.new("RGB", (700, 1200)).save(base_art)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                self.assertEqual(
                    _find_uploaded_build_art({"game": "HSR", "name": "Robin Summeretto"}),
                    build_art,
                )

    def test_build_art_never_falls_back_to_images_character_portraits(self):
        with patch("museum.build_view._find_uploaded_build_art", return_value=None):
            with patch("museum.build_view._readable_artwork", return_value=None):
                self.assertIsNone(
                    _resolve_build_artwork({"game": "HSR", "name": "Acheron"})
                )

    def test_archive_art_resolver_uses_only_images_character_artwork(self):
        from museum.build_view import _find_archive_artwork, _resolve_archive_artwork

        with tempfile.TemporaryDirectory() as root:
            image_dir = os.path.join(root, "images", "HSR", "character")
            game_dir = os.path.join(root, "hsr")
            os.makedirs(image_dir)
            os.makedirs(game_dir)
            archive_art = os.path.join(image_dir, "Acheron.webp")
            build_data_art = os.path.join(game_dir, "Acheron_build.png")
            Image.new("RGB", (600, 900)).save(archive_art)
            Image.new("RGB", (1200, 700)).save(build_data_art)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                self.assertEqual(
                    _find_archive_artwork({"game": "HSR", "name": "Acheron"}),
                    archive_art,
                )
                self.assertEqual(
                    _resolve_archive_artwork({"game": "HSR", "name": "Acheron"}),
                    archive_art,
                )

    def test_archive_art_resolver_never_falls_back_to_external_build_data(self):
        from museum.build_view import _find_archive_artwork, _resolve_archive_artwork

        with tempfile.TemporaryDirectory() as root:
            game_dir = os.path.join(root, "hsr")
            os.makedirs(game_dir)
            Image.new("RGB", (1200, 700)).save(
                os.path.join(game_dir, "Acheron_build.png")
            )
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                self.assertIsNone(
                    _find_archive_artwork({"game": "HSR", "name": "Acheron"})
                )
                self.assertIsNone(
                    _resolve_archive_artwork({"game": "HSR", "name": "Acheron"})
                )

    def test_build_data_file_lookup_does_not_scan_the_images_tree(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "bot.py").read_text(
            encoding="utf-8"
        )
        lookup = source.split("def _get_game_files", 1)[1].split(
            "def _find_character_file", 1
        )[0]
        self.assertIn('os.path.join(root_dir, game_code)', lookup)
        self.assertNotIn('"images"', lookup)
        self.assertNotIn('os.path.join("images"', lookup)

    def test_all_five_game_build_data_assets_resolve_from_their_own_game_folders(self):
        # CI intentionally sparse-checks out source and test code, not the large
        # production artwork folders. Verify every game's resolver against an
        # isolated game-root fixture rather than depending on checkout layout.
        cases = (
            ({"game": "HSR", "name": "Robin Summeretto"}, "hsr", "robinsummer.png"),
            ({"game": "GI", "name": "Danica"}, "gi", "danica.png"),
            ({"game": "WUWA", "name": "Camellya"}, "wuwa", "camellya.png"),
            ({"game": "ZZZ", "name": "Zhu Yuan"}, "zzz", "zhu-yuan.png"),
            ({"game": "AE", "name": "Perlica"}, "ae", "perlica.png"),
        )
        with tempfile.TemporaryDirectory() as root:
            fake_file = os.path.join(root, "museum", "build_view.py")
            for profile, game_folder, filename in cases:
                with self.subTest(game=profile["game"], name=profile["name"]):
                    game_dir = os.path.join(root, game_folder)
                    os.makedirs(game_dir, exist_ok=True)
                    expected = os.path.join(game_dir, filename)
                    Image.new("RGB", (1200, 700)).save(expected)
                    with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                        resolved = _resolve_build_artwork(profile)
                    self.assertEqual(os.path.realpath(resolved), os.path.realpath(expected))
                    self.assertNotIn("images", Path(resolved).parts)

    def test_per_game_commands_select_build_data_mode_and_never_archive_art(self):
        source = (Path(__file__).resolve().parents[1] / "bot.py").read_text(
            encoding="utf-8"
        )
        lookup = source.split("async def _send_character_lookup", 1)[1].split(
            "@bot.hybrid_command(", 1
        )[0]
        self.assertIn("_resolve_build_artwork", lookup)
        self.assertIn("if art_path:", lookup)
        self.assertIn("build_data_mode=True", lookup)
        self.assertNotIn("_resolve_archive_artwork", lookup)
        self.assertNotIn("has_local_build_data", lookup)

    def test_per_game_build_data_identity_is_localized_for_all_active_locales(self):
        from museum.build_i18n import build_text

        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(build_text(locale, "Build Data"), "Build Data")
                self.assertNotEqual(build_text(locale, "GAME BUILD DATA"), "GAME BUILD DATA")
                self.assertNotEqual(build_text(locale, "BUILD DATA CONTROLS"), "BUILD DATA CONTROLS")
                self.assertNotEqual(
                    build_text(locale, "ASTRIX GAME BUILD DATA • Original uploaded build card"),
                    "ASTRIX GAME BUILD DATA • Original uploaded build card",
                )
                self.assertNotEqual(
                    build_text(locale, "Select a character below to open its original Build Data card."),
                    "Select a character below to open its original Build Data card.",
                )
                self.assertNotEqual(
                    build_text(locale, "No uploaded Build Data card is available for this character yet. Please choose another character with a Build Data image."),
                    "No uploaded Build Data card is available for this character yet. Please choose another character with a Build Data image.",
                )
                self.assertNotEqual(
                    build_text(
                        locale,
                        "ASTRIX GAME BUILD DATA • Game-folder artwork + interactive controls",
                    ),
                    "ASTRIX GAME BUILD DATA • Game-folder artwork + interactive controls",
                )

    def test_robin_summeretto_build_data_view_attaches_the_original_card_without_archive_rendering(self):
        import discord
        from museum.build_view import BuildGuideView

        profile = {
            "name": "Robin Summeretto",
            "game": "HSR",
            "game_name": "Honkai: Star Rail",
            "role": "Summer Remembrance Support",
        }
        with tempfile.TemporaryDirectory() as root:
            build_art = os.path.join(root, "robinsummer.png")
            original_image = Image.new("RGB", (1200, 675), (21, 24, 42))
            original_image.save(build_art)
            original_bytes = Path(build_art).read_bytes()
            view = BuildGuideView(
                profile, owner_id=123, art_path=build_art, build_data_mode=True,
            )
            with patch("museum.stitch_renderers.render_build_page") as renderer:
                embed, file_obj = view.build_payload()
            try:
                renderer.assert_not_called()
                self.assertEqual(file_obj.fp.read(), original_bytes)
                self.assertEqual(file_obj.filename, "astrix_game_build_data.png")
                self.assertIn("Build Data", embed.title)
                self.assertNotIn("Build Archive", embed.title)
                self.assertNotIn("Page", embed.description)
                self.assertIn("Honkai: Star Rail", embed.description)
                self.assertIn("ASTRIX GAME BUILD DATA", embed.footer.text)
                self.assertEqual(
                    embed.image.url,
                    "attachment://astrix_game_build_data.png",
                )
                self.assertEqual(
                    [item.custom_id for item in view.children if isinstance(item, discord.ui.Button)],
                    ["astrix_build_data_search"],
                )
            finally:
                file_obj.close()

    def test_build_data_view_never_falls_back_to_archive_when_card_is_missing(self):
        from museum.build_view import BuildGuideView

        view = BuildGuideView(
            {"name": "Robin Summeretto", "game": "HSR"},
            owner_id=123,
            art_path=None,
            build_data_mode=True,
        )
        with patch("museum.stitch_renderers.render_build_page") as renderer:
            with self.assertRaises(FileNotFoundError):
                view.build_payload()
            renderer.assert_not_called()

    def test_robin_summeretto_build_data_uses_external_game_folder_file(self):
        from museum.build_view import _find_uploaded_build_art, _resolve_build_artwork

        with tempfile.TemporaryDirectory() as root:
            game_dir = os.path.join(root, "hsr")
            os.makedirs(game_dir)
            build_data_art = os.path.join(game_dir, "robinsummer.png")
            Image.new("RGB", (1200, 700)).save(build_data_art)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                profile = {"game": "HSR", "name": "Robin Summeretto"}
                self.assertEqual(_find_uploaded_build_art(profile), build_data_art)
                self.assertEqual(_resolve_build_artwork(profile), build_data_art)

    def test_robin_summeretto_archive_uses_images_art_not_external_build_card(self):
        from museum.build_view import _find_archive_artwork, _resolve_archive_artwork

        with tempfile.TemporaryDirectory() as root:
            archive_dir = os.path.join(root, "images", "hsr", "character")
            game_dir = os.path.join(root, "hsr")
            os.makedirs(archive_dir)
            os.makedirs(game_dir)
            archive_art = os.path.join(archive_dir, "RobinSummer.png")
            build_data_art = os.path.join(game_dir, "robinsummer.png")
            Image.new("RGB", (600, 900)).save(archive_art)
            Image.new("RGB", (1200, 700)).save(build_data_art)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                profile = {"game": "HSR", "name": "Robin Summeretto"}
                self.assertEqual(_find_archive_artwork(profile), archive_art)
                self.assertEqual(_resolve_archive_artwork(profile), archive_art)

    def test_build_art_prefers_dedicated_build_asset(self):
        with patch("museum.build_view._find_uploaded_build_art", return_value="/assets/acheron_build.webp"):
            with patch("museum.build_view._readable_artwork", return_value="/assets/acheron_build.webp"):
                with patch("museum.catalog.find_local_artwork") as resolver:
                    self.assertEqual(
                        _resolve_build_artwork({"game": "HSR", "name": "Acheron"}),
                        "/assets/acheron_build.webp",
                    )
                    resolver.assert_not_called()

    def test_build_guide_page_arrows_are_icon_only_without_redundant_visible_labels(self):
        import discord
        from museum.build_view import BuildGuideView

        view = BuildGuideView(
            {"name": "Acheron", "game": "HSR", "game_name": "Honkai: Star Rail"},
            owner_id=123,
        )
        arrows = [
            item for item in view.children
            if isinstance(item, discord.ui.Button) and str(item.emoji) in {"◀", "▶"}
        ]
        self.assertEqual(len(arrows), 2)
        self.assertTrue(all(item.label is None for item in arrows))
        self.assertTrue(all(item._astrix_icon_only for item in arrows))
    def test_build_navigation_callbacks_are_serialized_per_view(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "build_view.py").read_text(
            encoding="utf-8"
        )
        for assignment in (
            "tab_select.callback = single_flight_callback(self, select_phone_tab)",
            "button.callback = single_flight_callback(self, select_tab)",
            "back.callback = single_flight_callback(self, go_back)",
            "nxt.callback = single_flight_callback(self, go_next)",
            "game_select.callback = single_flight_callback(self, choose_game)",
            "character_select.callback = single_flight_callback(self, choose_character)",
            "clear_button.callback = single_flight_callback(self, clear_search)",
        ):
            with self.subTest(assignment=assignment):
                self.assertIn(assignment, source)
        self.assertIn("from museum.ui_policy import disable_view, defer_interaction, single_flight_callback", source)

    def test_build_character_picker_uses_icon_only_page_arrows(self):
        import discord
        from museum.build_view import BuildCharacterPickerView

        class FakeCog:
            def _load_saves(self):
                return {}

            def _get_player(self, user_id, data):
                return {"language": "en", "phone_mode": True}

        view = BuildCharacterPickerView(
            FakeCog(), owner_id=123,
            player_snapshot={"language": "en", "phone_mode": True},
        )
        arrows = [
            item for row in view.children if isinstance(row, discord.ui.ActionRow)
            for item in row.children
            if isinstance(item, discord.ui.Button) and str(item.emoji) in {"◀", "▶"}
        ]
        self.assertEqual(len(arrows), 2)
        self.assertTrue(all(item.label is None for item in arrows))
        self.assertTrue(all(item._astrix_icon_only for item in arrows))
        action_rows = [
            row for row in view.children
            if isinstance(row, discord.ui.ActionRow)
            and any(isinstance(item, discord.ui.Button) for item in row.children)
        ]
        self.assertEqual(len(action_rows), 2)
        self.assertEqual([len(row.children) for row in action_rows], [2, 2])

    def test_build_view_refreshes_saved_phone_mode_before_rebuilding_controls(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "build_view.py").read_text(encoding="utf-8")
        guide = source.split("class BuildGuideView", 1)[1].split(
            "class _BuildSearchModal", 1
        )[0]
        self.assertIn("self.phone_mode = is_phone_mode(latest)", guide)
        self.assertIn("self._rebuild()", guide.split("async def _refresh", 1)[1])

    def test_uploaded_game_folder_files_are_discovered_as_new_roster_entries(self):
        from museum.build_guides import discover_uploaded_roster_names

        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "gi"))
            Image.new("RGB", (32, 32)).save(os.path.join(root, "gi", "NewPlayable.png"))
            Image.new("RGB", (32, 32)).save(os.path.join(root, "gi", "Another_Unit.webp"))
            discovered = discover_uploaded_roster_names(root)
        self.assertEqual(discovered["GI"], ("Another Unit", "New Playable"))

    def test_anastasya_and_danica_resolve_to_direct_version_73_guides(self):
        anastasya = resolve_build_guide("Anastasya")
        danica = resolve_build_guide("GI Danica")
        self.assertEqual(anastasya["game"], "GI")
        self.assertEqual(danica["game"], "GI")
        self.assertTrue(anastasya["is_direct_guide"])
        self.assertTrue(danica["is_direct_guide"])
        self.assertIn("anastasya-build-guide", anastasya["guide_url"])
        self.assertIn("danica-build-guide", danica["guide_url"])
        self.assertGreaterEqual(len(anastasya["sources"]), 3)
        self.assertGreaterEqual(len(danica["sources"]), 3)

    def test_anastasya_and_danica_have_verified_weapon_families_and_build_profiles(self):
        from museum.resonance import get_recommendations

        anastasya = get_recommendations("GI Anastasya")
        danica = get_recommendations("GI Danica")
        self.assertEqual(anastasya["weapon_class"], "Bow")
        self.assertEqual(danica["weapon_class"], "Claymore")
        self.assertIn(anastasya["main_stats"]["Sands"], ("ATK%", "ATK% (or ER% if needed)"))
        self.assertEqual(danica["main_stats"]["Goblet"], "ATK%")
        self.assertTrue(anastasya["equipment_sets"])
        self.assertTrue(danica["equipment_sets"])
        self.assertTrue(anastasya["recommended_team"])
        self.assertTrue(danica["recommended_team"])

    def test_robin_summeretto_aliases_resolve_to_its_own_hsr_build_profile(self):
        from museum.resonance import get_recommendations

        for query in (
            "Robin Summeretto",
            "RobinSummeretto",
            "Robin • Summeretto",
            "ROBIN • SUMMERETTO",
            "HSR robinsummer",
        ):
            with self.subTest(query=query):
                guide = resolve_build_guide(query)
                self.assertIsNotNone(guide)
                self.assertEqual(guide["game"], "HSR")
                self.assertEqual(guide["name"], "Robin Summeretto")

        summer = get_recommendations("HSR Robin Summeretto")
        robin = get_recommendations("HSR Robin")
        self.assertEqual(summer["weapon_class"], "Remembrance")
        self.assertEqual(summer["signature"]["name"], "Rise and Sing")
        self.assertEqual(
            summer["equipment_sets"],
            ("World-Remaking Deliverer", "Amphoreus, The Eternal Land"),
        )
        self.assertEqual(robin["weapon_class"], "Harmony")
        self.assertEqual(robin["signature"]["name"], "Flowing Nightglow")
        self.assertNotEqual(summer["weapon_class"], robin["weapon_class"])

    def test_uploaded_variant_art_aliases_do_not_create_duplicate_or_cross_game_entries(self):
        from museum.build_guides import discover_uploaded_roster_names

        fixtures = {
            "hsr": (
                "robinsummer.png", "elation.png", "evernight.png",
                "fugue.png", "harmony.png", "remembrance.png", "rin.png",
            ),
            "zzz": (
                "alexandrina-sebastiane-(rina).png", "alice-thymefield.png",
                "anby-demara.png", "anton-ivanov.png", "asaba-harumasa.png",
                "ben-bigger.png", "billy---starlight.png", "billy-kid.png",
                "burnice-white.png", "caesar-king.png", "claret-flint.png",
                "corin-wickes.png", "ellen-joe.png", "evelyn-chevalier.png",
                "grace-howard.png", "hoshimi-miyabi.png", "hugo-vlad.png",
                "koleda-belobog.png", "komano-manato.png", "lucia-elowen.png",
                "nekomiya-mana-(nekomata).png", "nicole-demara.png",
                "norma-hollowell.png", "orphie-magnusson-&-magus.png",
                "piper-wheel.png", "pulchra-fellini.png", "seth-lowell.png",
                "soldier-0---anby.png", "tsukishiro-yanagi.png",
                "ukinami-yuzuha.png", "velina-airgid.png",
                "vivian-banshee.png", "von-lycaon.png",
                "robin.png", "thanhtoan.png",
            ),
        }
        with tempfile.TemporaryDirectory() as root:
            for game, filenames in fixtures.items():
                folder = os.path.join(root, game)
                os.makedirs(folder)
                for filename in filenames:
                    Image.new("RGB", (32, 32)).save(os.path.join(folder, filename))
            discovered = discover_uploaded_roster_names(root)

        self.assertEqual(discovered, {})
        self.assertIsNone(resolve_build_guide("ZZZ Robin"))

    def test_legacy_catalog_build_references_are_reused_across_supported_games(self):
        from museum.resonance import get_recommendations

        cases = (
            ("HSR Hysilens", "Why Does the Ocean Sing", "Revelry by the Sea"),
            ("GI Furina", "Splendor of Tranquil Waters", "Golden Troupe"),
            ("WUWA Camellya", "Red Spring", "Moonlit Clouds"),
            ("ZZZ Miyabi", "Hailstorm Shrine", "Branch & Blade Song"),
        )
        for query, weapon, equipment in cases:
            with self.subTest(query=query):
                data = get_recommendations(query)
                self.assertIsNotNone(data)
                self.assertIn(weapon, data["catalog_reference_weapons"])
                self.assertIn(equipment, data["catalog_reference_equipment_sets"])

    def test_robin_summeretto_art_slug_alias_points_to_the_variant_file(self):
        from museum.catalog import _character_art_slug_candidates

        self.assertIn(
            "robinsummer",
            _character_art_slug_candidates("Robin Summeretto"),
        )

    def test_robin_summeretto_build_art_uses_root_game_folder_variant_asset(self):
        with patch(
            "museum.build_view._find_uploaded_build_art",
            return_value="/assets/robinsummer.png",
        ):
            with patch("museum.build_view._readable_artwork", side_effect=lambda path: path):
                self.assertEqual(
                    _resolve_build_artwork(
                        {"game": "HSR", "name": "Robin Summeretto"}
                    ),
                    "/assets/robinsummer.png",
                )

    def test_legacy_catalog_build_sets_are_exposed_to_the_new_build_archive(self):
        from museum.resonance import get_recommendations

        data = get_recommendations("HSR Robin Summeretto")
        self.assertIn("Rise and Sing", data["catalog_reference_weapons"])
        self.assertIn("Long May Rainbows Adorn the Sky", data["catalog_reference_weapons"])
        self.assertEqual(
            data["equipment_sets"],
            ("World-Remaking Deliverer", "Amphoreus, The Eternal Land"),
        )

    def test_desktop_build_renderer_exposes_curated_equipment_stats_and_teams(self):
        source = (Path(__file__).resolve().parents[1] / "museum" / "stitch_renderers.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("CURATED / CATALOG EQUIPMENT SETS", source)
        self.assertIn("MAIN STAT PRIORITY", source)
        self.assertIn("SUBSTAT / STAT PRIORITY", source)
        self.assertIn("CURATED RECOMMENDED TEAM", source)
        self.assertIn("ALTERNATIVE TEAMS", source)

    def test_local_build_profiles_cover_each_supported_game_without_guessing_pending_classes(self):
        from museum.resonance import get_recommendations

        cases = (
            ("HSR Robin Summeretto", "HSR"),
            ("GI Anastasya", "GI"),
            ("WUWA Camellya", "WUWA"),
            ("ZZZ Miyabi", "ZZZ"),
            ("AE Perlica", "AE"),
        )
        for query, game in cases:
            with self.subTest(query=query):
                data = get_recommendations(query)
                self.assertIsNotNone(data)
                self.assertEqual(data["game"], game)
                self.assertTrue(data["curated"])

        pending = get_recommendations("ZZZ Cecilia")
        self.assertIsNotNone(pending)
        self.assertIsNone(pending["weapon_class"])
        self.assertIsNone(pending["signature"])
        self.assertFalse(pending["curated"])

    def test_robin_summeretto_build_alias_resolves_in_hsr_roster(self):
        from museum.build_guides import resolve_build_guide

        by_canonical = resolve_build_guide("Robin Summeretto", preferred_game="HSR")
        by_asset_slug = resolve_build_guide("robinsummer", preferred_game="HSR")
        self.assertEqual(by_canonical["name"], "Robin Summeretto")
        self.assertEqual(by_asset_slug["name"], "Robin Summeretto")
        self.assertEqual(by_asset_slug["game"], "HSR")

    def test_robin_summeretto_profile_remains_distinct_from_standard_robin(self):
        from museum.astral_resonance import get_character_profile

        summer = get_character_profile("HSR Robin Summeretto")
        robin = get_character_profile("HSR Robin")
        self.assertEqual(summer["slug"], "robinsummeretto")
        self.assertEqual(summer["weapon_class"], "Remembrance")
        self.assertEqual(summer["signature"], "Rise and Sing")
        self.assertEqual(robin["weapon_class"], "Harmony")
        self.assertEqual(robin["signature"], "Flowing Nightglow")

    def test_unknown_names_do_not_create_fabricated_guides(self):
        self.assertIsNone(resolve_build_guide("Definitely Not A Playable Character"))


    def test_images_character_portraits_are_not_used_as_build_art(self):
        with tempfile.TemporaryDirectory() as root:
            portrait_dir = os.path.join(root, "images", "hsr", "character")
            os.makedirs(portrait_dir)
            portrait = os.path.join(portrait_dir, "Acheron.jpg")
            Image.new("RGB", (600, 900), (80, 40, 120)).save(portrait)
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                with patch("museum.catalog.find_local_character_art", return_value=portrait):
                    with patch("museum.catalog.find_local_artwork", return_value=portrait):
                        self.assertIsNone(
                            _resolve_build_artwork({"game": "HSR", "name": "Acheron"})
                        )

    def test_build_art_normalizes_full_game_names_and_finds_root_assets_for_all_games(self):
        cases = (
            ("Honkai: Star Rail", "hsr", "Acheron"),
            ("Genshin Impact", "gi", "Furina"),
            ("Wuthering Waves", "wuwa", "Aalto"),
            ("Zenless Zone Zero", "zzz", "Miyabi"),
            ("Arknights: Endfield", "ae", "Endministrator"),
        )
        with tempfile.TemporaryDirectory() as root:
            fake_file = os.path.join(root, "museum", "build_view.py")
            for game_name, folder, character in cases:
                portrait_dir = os.path.join(root, folder)
                os.makedirs(portrait_dir, exist_ok=True)
                Image.new("RGB", (600, 900), (80, 40, 120)).save(
                    os.path.join(portrait_dir, f"{character}.png")
                )
                with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                    with patch("museum.catalog.find_local_character_art", return_value=None):
                        with patch("museum.catalog.find_local_artwork", return_value=None):
                            result = _resolve_build_artwork(
                                {"game": game_name, "name": character}
                            )
                self.assertEqual(
                    result,
                    os.path.join(portrait_dir, f"{character}.png"),
                    game_name,
                )

    def test_museum_build_command_uses_shared_artwork_resolver(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        build_command = source.split("async def build_cmd", 1)[1].split(
            '@commands.hybrid_command(', 1
        )[0]
        self.assertIn("from museum.build_view import _resolve_archive_artwork", build_command)
        self.assertNotIn("_find_uploaded_build_art", build_command)

    def test_build_art_rejects_corrupt_packaged_portrait(self):
        with tempfile.TemporaryDirectory() as root:
            portrait_dir = os.path.join(root, "images", "hsr", "character")
            os.makedirs(portrait_dir)
            corrupt = os.path.join(portrait_dir, "Acheron.jpg")
            with open(corrupt, "wb") as handle:
                handle.write(b"not-an-image")
            fake_file = os.path.join(root, "museum", "build_view.py")
            with patch("museum.build_view.os.path.abspath", return_value=fake_file):
                with patch("museum.catalog.find_local_character_art", return_value=None):
                    with patch("museum.catalog.find_local_artwork", return_value=None):
                        self.assertIsNone(
                            _resolve_build_artwork({"game": "HSR", "name": "Acheron"})
                        )


if __name__ == "__main__":
    unittest.main()
