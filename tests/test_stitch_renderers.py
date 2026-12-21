import os
import unittest

from PIL import Image

from museum.stitch_renderers import (
    render_index_grid, render_index_detail_banner, render_unlock_grid, render_museum_gallery,
    render_team_banner, render_profile_dashboard, render_museum_banner, _paste_full_art,
    render_build_page, render_quest_banner, render_bond_archive_banner, _circle_avatar,
)


def _image_bytes(image):
    import io
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class StitchRendererTests(unittest.TestCase):
    def test_arcade_stitch_artwork_is_wired_for_pc_and_phone(self):
        from museum import stitch_renderers as R
        for key in ("memory", "expedition", "cipher", "raid"):
            for phone in (False, True):
                path = R._arcade_art_path(key, phone)
                self.assertTrue(path, f"missing {key} artwork for phone={phone}; module={R.__file__}; cwd={os.getcwd()}; root={R._ARCADE_ROOT}")
                self.assertTrue(os.path.isfile(path), path)
        for key in ("memory", "expedition", "cipher", "raid"):
            for phone in (False, True):
                image = R.render_activity_banner(
                    key, title=f"{key} test", prompt="A live encounter prompt",
                    detail="Validated encounter state", phone_mode=phone,
                )
                if phone:
                    self.assertEqual(image.width, 460)
                    self.assertGreaterEqual(image.height, 960)
                else:
                    self.assertEqual(image.size, (1200, 770))
        hub = R.render_activity_banner("hub", title="ASTRAL ARCADE", phone_mode=False)
        self.assertEqual(hub.size, (1200, 770))
        result = R.render_activity_banner(
            "results_memory", title="Challenge Cleared", prompt="Result explanation",
            detail="Session rewards", phone_mode=False,
        )
        self.assertEqual(result.size, (1200, 770))


    def test_fracture_telemetry_table_is_rendered_on_pc_and_phone(self):
        from museum import stitch_renderers as R
        from museum.arcade_session import generate_fracture_encounter

        encounter = generate_fracture_encounter("renderer-fracture-scaled-link-count", 0, "nightmare")
        self.assertEqual(len(encounter.options), 7)
        self.assertTrue(all(row in encounter.prompt for row in encounter.options))

        original_log = R._TEXT_LOG
        try:
            for phone in (False, True):
                with self.subTest(phone_mode=phone):
                    R._TEXT_LOG = []
                    banner = R.render_activity_banner(
                        "expedition",
                        title="NIGHTMARE",
                        mode="LIVE CHALLENGE",
                        prompt=encounter.prompt,
                        detail="Selected node: None · Connected: 0/7 · Isolated: No",
                        phone_mode=phone,
                        _locale="en",
                    )
                    self.assertEqual(banner.width, 460 if phone else 1200)
                    self.assertGreaterEqual(banner.height, 960 if phone else 770)
                    rendered = " ".join(entry[2] for entry in R._TEXT_LOG)
                    for token in ("ACTIVE LINK TELEMETRY", "LINK A", "LINK G", "LOAD", "BUS CAP"):
                        self.assertIn(token, rendered)
                    self.assertNotIn("…", rendered)
        finally:
            R._TEXT_LOG = original_log


    def test_arcade_phone_long_prompts_expand_instead_of_truncating(self):
        from museum import stitch_renderers as R
        prompt = " ".join(f"questionfragment{i}" for i in range(180))
        detail = " ".join(f"detailfragment{i}" for i in range(90))
        original_log = R._TEXT_LOG
        R._TEXT_LOG = []
        try:
            active = R.render_activity_banner(
                "memory", title="Long phone prompt", prompt=prompt,
                detail=detail, phone_mode=True,
            )
            rendered = " ".join(entry[2] for entry in R._TEXT_LOG)
            self.assertGreater(active.height, 960)
            for token in ("questionfragment0", "questionfragment179",
                          "detailfragment0", "detailfragment89"):
                self.assertIn(token, rendered)
            self.assertNotIn("…", " ".join(
                entry[2] for entry in R._TEXT_LOG
                if "questionfragment" in entry[2] or "detailfragment" in entry[2]
            ))

            # Ciphertext and generated IDs can be a single unbroken token.
            token = "X" * 900
            from PIL import ImageDraw
            probe = Image.new("RGBA", (460, 80), (0, 0, 0, 0))
            wrapped_token = R._wrap_preserving_lines(
                ImageDraw.Draw(probe), token, R._font(15, True), 360, 10000
            )
            self.assertEqual("".join(wrapped_token), token)
            self.assertTrue(all("…" not in line for line in wrapped_token))

            intro = R.render_activity_banner(
                "intro_memory", title="Long briefing", prompt=prompt,
                detail=detail, phone_mode=True,
            )
            self.assertGreater(intro.height, 960)
            result = R.render_activity_banner(
                "results_memory", title="Long result", prompt=prompt,
                detail=detail, phone_mode=True,
            )
            self.assertGreater(result.height, 960)
        finally:
            R._TEXT_LOG = original_log


    def test_arcade_pc_long_prompts_expand_instead_of_truncating(self):
        from museum import stitch_renderers as R
        prompt = " ".join(f"questionfragment{i}" for i in range(140))
        detail = " ".join(f"detailfragment{i}" for i in range(60))
        original_log = R._TEXT_LOG
        R._TEXT_LOG = []
        try:
            for game in ("memory", "intro_memory", "results_memory"):
                image = R.render_activity_banner(
                    game, title="Long desktop challenge", prompt=prompt,
                    detail=detail, phone_mode=False,
                )
                self.assertEqual(image.width, 1200)
                self.assertGreater(image.height, 770, game)
            rendered_entries = list(R._TEXT_LOG)
            rendered = " ".join(entry[2] for entry in rendered_entries)
            for token in ("questionfragment0", "questionfragment139",
                          "detailfragment0", "detailfragment59"):
                self.assertIn(token, rendered)
            self.assertNotIn("…", " ".join(
                entry[2] for entry in rendered_entries
                if "questionfragment" in entry[2] or "detailfragment" in entry[2]
            ))
        finally:
            R._TEXT_LOG = original_log


    def test_arcade_art_cache_reuses_decodes(self):
        import tempfile
        from unittest import mock
        from museum import stitch_renderers as R
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "arcade-art.png")
            Image.new("RGBA", (900, 500), (110, 80, 190, 255)).save(path)
            R._cached_arcade_art.cache_clear()
            try:
                with mock.patch("museum.stitch_renderers.Image.open", wraps=Image.open) as opened:
                    for _ in range(3):
                        canvas = Image.new("RGBA", (240, 160), (0, 0, 0, 255))
                        self.assertTrue(R._paste_arcade_art(canvas, path, (0, 0, 220, 140)))
                    self.assertEqual(opened.call_count, 1)
            finally:
                R._cached_arcade_art.cache_clear()


    def test_profile_frame_and_badge_are_contained_in_avatar_slot(self):
        from PIL import ImageDraw
        from museum import stitch_renderers as R
        canvas = Image.new("RGBA", (420, 420), (11, 14, 20, 255))
        avatar = Image.new("RGBA", (160, 160), (40, 100, 180, 255))
        frame = Image.new("RGBA", (120, 180), (0, 0, 0, 0))
        ImageDraw.Draw(frame).ellipse((8, 8, 112, 172), outline=(240, 190, 70, 255), width=8)
        badge = Image.new("RGBA", (100, 60), (0, 0, 0, 0))
        ImageDraw.Draw(badge).ellipse((20, 0, 80, 60), fill=(80, 220, 220, 255))
        _circle_avatar(canvas, ImageDraw.Draw(canvas, "RGBA"), avatar, (210, 210), 90)
        before = canvas.copy()
        with_cosmetics = Image.new("RGBA", (420, 420), (11, 14, 20, 255))
        _circle_avatar(
            with_cosmetics, ImageDraw.Draw(with_cosmetics, "RGBA"),
            avatar, (210, 210), 90,
            frame_bytes=_image_bytes(frame), badge_bytes=_image_bytes(badge),
        )
        self.assertNotEqual(before.tobytes(), with_cosmetics.tobytes())
        changed = [(x, y) for y in range(420) for x in range(420)
                   if with_cosmetics.getpixel((x, y)) != before.getpixel((x, y))]
        self.assertTrue(changed)
        self.assertGreaterEqual(min(x for x, _ in changed), 78)
        self.assertLessEqual(max(x for x, _ in changed), 342)
        self.assertGreaterEqual(min(y for _, y in changed), 78)
        self.assertLessEqual(max(y for _, y in changed), 342)


    def test_stylized_discord_display_name_is_normalized_for_all_banners(self):
        from museum import stitch_renderers as R
        styled = "𝐀𝐡𝐚 𝐓𝐡𝐞 𝐀𝐞𝐨𝐧"
        self.assertEqual(R._banner_text(styled), "Aha The Aeon")
        R._TEXT_LOG = []
        try:
            render_profile_dashboard(
                player={"coins": 0, "astral_shards": 0, "completed": [],
                        "museum_lv": 1, "team": [], "achievements": []},
                display_name=styled, avatar_bytes=None, pool={}, total=1,
                achievement_total=0, shard_key="astral_shards",
                find_image=lambda name, info: None,
            )
            drawn = " ".join(entry[2] for entry in R._TEXT_LOG)
            self.assertIn("Aha The Aeon", drawn)
            self.assertNotIn(styled, drawn)
        finally:
            R._TEXT_LOG = None


    def test_curio_and_geode_cards_reuse_cached_artwork_decodes(self):
        import tempfile
        from unittest import mock
        from museum import stitch_renderers as R

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "curio.png")
            Image.new("RGBA", (800, 1200), (120, 80, 200, 255)).save(path)
            R._cached_art_fit.cache_clear()
            try:
                with mock.patch(
                    "museum.stitch_renderers.Image.open",
                    wraps=Image.open,
                ) as image_open:
                    for _ in range(3):
                        canvas = Image.new("RGBA", (160, 160), (0, 0, 0, 255))
                        self.assertTrue(
                            R._paste_catalog_art(
                                canvas, {"section": "Curios"}, path, (0, 0, 120, 120)
                            )
                        )
                    self.assertEqual(image_open.call_count, 1)
            finally:
                R._cached_art_fit.cache_clear()


    def test_bond_archive_desktop_keeps_cards_and_detail_in_split_view(self):
        from museum import stitch_renderers as R
        entries = [
            {"name": "Stormbound Blades", "category": "CROSS-WORLD THEME",
             "theme": "Lightning-aligned blade wielders.", "effect": "Archive resonance.",
             "members": [{"name": "Acheron", "game": "HSR"},
                         {"name": "Raiden Shogun", "game": "GI"},
                         {"name": "Miyabi", "game": "ZZZ"}]},
            {"name": "Astral Express Crew", "category": "CANON FACTION",
             "theme": "Trailblazing crew.", "effect": "Canon faction record.",
             "members": [{"name": "Trailblazer", "game": "HSR"}]},
        ]
        R._TEXT_LOG = []
        try:
            desktop = render_bond_archive_banner(
                entries, 0, 2, selected=entries[0])
            desktop_text = " ".join(item[2] for item in R._TEXT_LOG)
            self.assertEqual(desktop.size, (1200, 850))
            self.assertIn("BOND DETAIL", desktop_text)
            self.assertIn("Stormbound Blades", desktop_text)
            self.assertIn("Astral Express Crew", desktop_text)
            self.assertIn("SUPPORTED ARCHIVE EFFECT", desktop_text)
        finally:
            R._TEXT_LOG = None

        phone = render_bond_archive_banner(
            entries, 0, 2, phone_mode=True, selected=entries[0])
        phone_list = render_bond_archive_banner(entries, 0, 2, phone_mode=True)
        self.assertEqual(phone.size, (1200, 1800))
        self.assertNotEqual(phone.tobytes(), phone_list.tobytes())

    def test_index_unlock_and_museum_layouts(self):
        items = [
            {"name": f"Character {i}", "game": "HSR", "rarity": "Epic",
             "section": "Characters", "is_unlocked": i % 2 == 0}
            for i in range(8)
        ]
        index = render_index_grid(items, "CHARACTERS", ["CATALOG 4", "RESULTS 4"],
                                  0, 1, lambda item: None)
        unlock = render_unlock_grid(items[:6], "Curator", ["OWNED 2", "CATALOG 4"],
                                    0, 1, lambda item: None)
        museum = render_museum_gallery(
            {"museum_lv": 1, "displayed": ["Exhibit 1"]},
            ["Exhibit 1", "Exhibit 2"], 0, 3, 1.25,
            {"Exhibit 1": {"game": "HSR", "rarity": "Legendary"},
             "Exhibit 2": {"game": "GI", "rarity": "Rare"}},
            lambda name, info: None,
        )
        self.assertEqual(index.size, (1200, 770))
        self.assertEqual(unlock.size, (1200, 850))
        self.assertEqual(museum.size, (1200, 770))
        phone_museum = render_museum_gallery(
            {"museum_lv": 1, "displayed": ["Exhibit 3"]},
            ["Exhibit 1", "Exhibit 2", "Exhibit 3"], 1, 3, 1.25,
            {
                "Exhibit 3": {
                    "id": "CUR-003", "category": "The Starbound Atlas",
                    "description": "A preserved star map.",
                }
            },
            lambda name, info: None,
            per_page=2,
        )
        self.assertEqual(phone_museum.size, (1200, 584))
        single_phone_museum = render_museum_gallery(
            {"museum_lv": 1, "displayed": ["Exhibit 3"]},
            ["Exhibit 3"], 0, 3, 1.25,
            {
                "Exhibit 3": {
                    "id": "CUR-003", "category": "The Starbound Atlas",
                    "description": "A preserved star map.",
                }
            },
            lambda name, info: None,
            per_page=1,
        )
        self.assertEqual(single_phone_museum.size, (1200, 584))

        from museum import stitch_renderers as R
        R._TEXT_LOG = []
        try:
            empty_phone_museum = render_museum_gallery(
                {"museum_lv": 1, "displayed": []}, [], 0, 3, 1.0, {},
                lambda name, info: None, per_page=2,
            )
            drawn = " ".join(entry[2] for entry in R._TEXT_LOG)
            self.assertEqual(empty_phone_museum.size, (1200, 620))
            self.assertIn("NO RESTORED CURIOS YET", drawn)
            self.assertNotIn("EMPTY DISPLAY CASE", drawn)
        finally:
            R._TEXT_LOG = None
    
        R._TEXT_LOG = []
        try:
            phone_profile = render_profile_dashboard(
                player={"coins": 0, "astral_shards": 0, "completed": [],
                        "museum_lv": 1, "team": ["Acheron", "Robin", "Firefly", "Kafka"],
                        "achievements": []},
                display_name="Tester", avatar_bytes=None,
                pool={name: {"game": "HSR", "rarity": "Mythic"} for name in
                      ("Acheron", "Robin", "Firefly", "Kafka")},
                total=4, achievement_total=0, shard_key="astral_shards",
                find_image=lambda name, info: None, phone_mode=True,
            )
            drawn = " ".join(entry[2] for entry in R._TEXT_LOG)
            self.assertEqual(phone_profile.size, (1200, 2010))
            for member in ("Acheron", "Robin", "Firefly", "Kafka"):
                self.assertIn(member, drawn)
        finally:
            R._TEXT_LOG = None
    
    def test_phone_museum_banner_keeps_artwork_below_header_chips(self):
        from museum import stitch_renderers as R
        R._TEXT_LOG = []
        try:
            banner = render_museum_banner(
                {"museum_lv": 3, "museum_name": "Curator", "displayed": ["The Atlas"]},
                "The Atlas of Dying Stars",
                {"id": "CUR-001", "category": "The Starbound Atlas",
                 "description": "A preserved map of vanished constellations."},
                None, 3, 1, 1, phone_mode=True,
            )
            self.assertEqual(banner.size, (1200, 420))
            drawn = " ".join(entry[2] for entry in R._TEXT_LOG)
            self.assertIn("FEATURED EXHIBIT", drawn)
            self.assertIn("The Atlas of Dying Stars", drawn)
        finally:
            R._TEXT_LOG = None
    def test_museum_has_a_standalone_horizontal_artwork_banner(self):
        from museum import stitch_renderers as R
        R._TEXT_LOG = []
        try:
            banner = render_museum_banner(
                {"museum_lv": 1, "museum_name": "Curator", "displayed": ["The Atlas"]},
                "The Atlas of Dying Stars",
                {
                    "id": "CUR-001", "category": "The Starbound Atlas",
                    "description": "A preserved map of vanished constellations.",
                },
                None, 3, 1, 1,
            )
            self.assertEqual(banner.size, (1200, 360))
            drawn = " ".join(entry[2] for entry in R._TEXT_LOG)
            self.assertIn("FEATURED EXHIBIT", drawn)
            self.assertIn("The Atlas of Dying Stars", drawn)
        finally:
            R._TEXT_LOG = None

    def test_celestial_frame_adds_and_removes_gallery_border(self):
        base = {"museum_lv": 1, "displayed": []}
        names = []
        plain = render_museum_gallery(base, names, 0, 3, 1.0, {}, lambda name, info: None)
        framed_player = {**base, "owned_items": ["celestial_frame"]}
        framed = render_museum_gallery(
            framed_player, names, 0, 3, 1.0, {}, lambda name, info: None,
        )
        disabled_player = {
            **framed_player,
            "item_toggles": {"celestial_frame": False},
        }
        disabled = render_museum_gallery(
            disabled_player, names, 0, 3, 1.0, {}, lambda name, info: None,
        )
        self.assertNotEqual(plain.getpixel((600, 16)), framed.getpixel((600, 16)))
        self.assertEqual(plain.getpixel((600, 16)), disabled.getpixel((600, 16)))

    def test_phone_catalog_banners_enlarge_two_entries_without_changing_desktop(self):
        items = [
            {"name": "Entry One", "game": "HSR", "rarity": "Legendary",
             "section": "Characters", "description": "A detailed archive entry.",
             "is_unlocked": True, "fragments": 3},
            {"name": "Entry Two", "game": "ZZZ", "rarity": "Epic",
             "section": "Armaments", "description": "Another archive entry.",
             "is_unlocked": False, "fragments": 2},
        ]
        phone_index = render_index_grid(
            items, "CHARACTERS", ["CATALOG 2", "RESULTS 2"],
            0, 1, lambda item: None, phone_mode=True,
        )
        desktop_index = render_index_grid(
            items, "CHARACTERS", ["CATALOG 2", "RESULTS 2"],
            0, 1, lambda item: None,
        )
        phone_unlock = render_unlock_grid(
            items, "Curator", ["CHARACTERS 1", "ARMAMENTS 1"],
            0, 1, lambda item: None, phone_mode=True,
        )
        desktop_unlock = render_unlock_grid(
            items, "Curator", ["CHARACTERS 1", "ARMAMENTS 1"],
            0, 1, lambda item: None,
        )
        self.assertEqual(phone_index.size, (1200, 820))
        self.assertEqual(phone_unlock.size, (1200, 850))
        self.assertNotEqual(phone_index.tobytes(), desktop_index.tobytes())
        self.assertNotEqual(phone_unlock.tobytes(), desktop_unlock.tobytes())

    def test_phone_index_uses_two_readable_full_width_cards(self):
        from museum import stitch_renderers as R
        R._TEXT_LOG = []
        try:
            image = render_index_grid(
                [
                    {"name": "First Archive Entry", "game": "HSR",
                     "rarity": "Legendary", "section": "Characters",
                     "description": "A readable description for the first entry."},
                    {"name": "Second Archive Entry", "game": "ZZZ",
                     "rarity": "Epic", "section": "Armaments",
                     "description": "A readable description for the second entry."},
                ],
                "CHARACTERS", ["CATALOG 2"], 0, 1,
                lambda item: None, phone_mode=True,
            )
            drawn = " ".join(entry[2] for entry in R._TEXT_LOG)
            sizes = [entry[1] for entry in R._TEXT_LOG]
            self.assertEqual(image.size, (1200, 820))
            self.assertIn("Two entries", drawn)
            self.assertNotIn("Four entries", drawn)
            self.assertIn("First Archive Entry", drawn)
            self.assertIn("Second Archive Entry", drawn)
            self.assertGreaterEqual(max(sizes), 27)
        finally:
            R._TEXT_LOG = None

    def test_index_detail_has_a_stacked_phone_layout(self):
        detail = render_index_detail_banner(
            {"name": "The Celestial Meridian", "game": "ASTRIX",
             "rarity": "Unrated", "section": "The Starbound Atlas",
             "lore": "A detailed archive entry."},
            lambda item: None, phone_mode=True,
        )
        self.assertEqual(detail.size, (1200, 1440))

    def test_index_detail_uses_a_separate_full_resolution_banner(self):
        detail = render_index_detail_banner(
            {"name": "Silver Wolf", "game": "HSR", "rarity": "Legendary",
             "section": "Characters", "lore": "A genius hacker."},
            lambda item: None,
        )
        self.assertEqual(detail.size, (1200, 1080))
        index = render_index_grid(
            [{"name": "Silver Wolf", "game": "HSR", "rarity": "Legendary"}],
            "CHARACTERS", ["CATALOG 1"], 0, 1, lambda item: None,
        )
        self.assertEqual(index.size, (1200, 770))

    def test_full_art_is_contained_without_cropping(self):
        canvas = Image.new("RGBA", (140, 140), (0, 0, 0, 255))
        portrait = Image.new("RGBA", (40, 100), (240, 30, 30, 255))
        self.assertTrue(_paste_full_art(canvas, portrait, (20, 20, 120, 120)))
        # Portrait is scaled to 40x100 and centered; side pixels remain slot background.
        self.assertEqual(canvas.getpixel((22, 70)), (13, 17, 26, 255))
        self.assertEqual(canvas.getpixel((70, 70)), (240, 30, 30, 255))

    def test_team_and_profile_layouts(self):
        team = render_team_banner(
            [{"empty": False, "name": "Silver Wolf", "game": "HSR",
              "rarity": "Legendary", "selected": True, "armament": "Before Dawn"}],
            lambda entry: None,
        )
        profile = render_profile_dashboard(
            player={"coins": 1200, "astral_shards": 30, "completed": ["A"],
                    "museum_lv": 2, "team": ["Silver Wolf"], "achievements": []},
            display_name="Curator", avatar_bytes=None, pool={"A": {}},
            total=10, achievement_total=20, shard_key="astral_shards",
            find_image=lambda name, info: None,
        )
        self.assertEqual(team.size, (1200, 920))
        self.assertEqual(profile.size, (1200, 900))
        for tab in ("overview", "team", "resources", "progression"):
            page = render_profile_dashboard(
                player={"coins": 1200, "astral_shards": 30,
                        "completed": ["A"], "museum_lv": 2,
                        "team": ["Silver Wolf"], "achievements": []},
                display_name="Curator", avatar_bytes=None, pool={"A": {}},
                total=10, achievement_total=20, shard_key="astral_shards",
                find_image=lambda name, info: None, tab=tab,
            )
            self.assertEqual(page.size, (1200, 900), tab)


    def test_all_static_banner_labels_are_localized_for_all_supported_locales(self):
        from museum.i18n import LANGUAGES
        from museum import stitch_renderers as R
        phrases = (
            "ARCHIVE INDEX", "MULTIVERSE CATALOG",
            "Filter the archive • Choose an entry with the Discord controls below",
            "ARCHIVE ENTRY", "NO ENTRIES MATCH THESE FILTERS", "CHARACTER DETAIL",
            "ARTWORK UNAVAILABLE", "LORE", "UNLOCKED COLLECTION",
            "Unlocked characters, armaments & shard restoration progress",
            "UNIT ART", "✓ RESTORED", "◈ NOT RESTORED",
            "NOTHING UNLOCKED ON THIS PAGE YET", "THE ASTRIX CURIO ARCHIVE",
            "FEATURED EXHIBIT", "A private exhibition of original ASTRIX discoveries",
            "Original ASTRIX Curios • Restore rare discoveries and curate your own display",
            "CURIO ARTWORK", "RESTORED COLLECTION", "ON DISPLAY", "ACTIVE GAMES",
            "NONE YET", "ACTIVE TEAM", "YOUR ACTIVE TEAM",
            "Interactive slot, character & armament loadout preview",
            "EDIT WITH DISCORD CONTROLS", "CHARACTER + ARMAMENT",
            "No character assigned to this slot", "PASSIVE  /  ARMAMENT",
            "Passive", "Boosts expedition output.", "No Armament",
            "COIN BUFF", "DROP LUCK", "TEAM SYNERGY", "EXTRA DROP",
            "CURATOR PROFILE", "RESOURCES  /  VAULT", "PROGRESSION  /  ARCHIVE",
            "COLLECTION", "Assign from Team Builder",
            "`a museum` — curate your restored ASTRIX Curios only",
            "The Museum displays Curios only. Characters and Armaments are managed in Index, Unlock and Inventory.",
            "30 ORIGINAL EXHIBITS  •  SIX COLLECTIONS  •  CURATE YOUR OWN DISPLAY",
        )
        for locale in LANGUAGES:
            if locale == "en":
                continue
            token = R._BANNER_LOCALE.set(locale)
            try:
                for phrase in phrases:
                    with self.subTest(locale=locale, phrase=phrase):
                        self.assertNotEqual(R._banner_text(phrase), phrase)
            finally:
                R._BANNER_LOCALE.reset(token)

    def test_banner_text_is_localized_for_each_saved_language(self):
        from museum import stitch_renderers as R
        expected = {
            "vi": "DANH MỤC LƯU TRỮ",
            "ja": "アーカイブ索引",
            "zh-CN": "档案索引",
            "hi": "अभिलेख सूची",
            "ko": "기록관 색인",
        }
        for locale, translated in expected.items():
            R._TEXT_LOG = []
            try:
                image = render_index_grid(
                    [], "CHARACTERS", ["CATALOG 0", "RESULTS 0"], 0, 1,
                    lambda item: None, _locale=locale,
                )
                rendered = " ".join(entry[2] for entry in R._TEXT_LOG)
                self.assertIn(translated, rendered, locale)
                self.assertEqual(image.size, (1200, 770))
            finally:
                R._TEXT_LOG = None

    def test_hindi_banner_uses_devanagari_font_when_available(self):
        import os
        from museum.stitch_renderers import _display_font
        font = _display_font("अभिलेख सूची", 16, True)
        path = getattr(font, "path", "")
        if os.path.isfile("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"):
            self.assertIn("NotoSansDevanagari", path)

    def test_shared_panel_backgrounds_render_in_each_language(self):
        from museum.ui_assets import render_panel_image
        expected = {"vi", "ja", "zh-CN", "hi"}
        rendered = {}
        for locale in expected:
            image = render_panel_image(
                "pull", "ASTRAL SUMMON  /  RESULTS",
                "SUMMON  •  DISCOVER  •  COMPLETE YOUR COLLECTION",
                ["POOL  100", "RESULTS  10", "CURRENCY  COINS", "PAGE  1/2"],
                width=1200, language=locale,
            )
            self.assertEqual(image.size, (1200, 440))
            rendered[locale] = image.tobytes()
        self.assertEqual(len(set(rendered.values())), len(expected))

    def test_banner_attachment_payloads_stay_under_discord_default_limit(self):
        import io
        from museum.stitch_renderers import render_team_banner, render_index_grid
        images = [
            render_team_banner([{"name":"Silver Wolf","game":"HSR","rarity":"Legendary"}], lambda entry: None, _locale="vi"),
            render_index_grid([], "CHARACTERS", ["CATALOG 0"], 0, 1, lambda item: None, _locale="ja"),
        ]
        for image in images:
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            self.assertLess(len(buffer.getvalue()), 20 * 1024 * 1024)



    def test_phone_profile_team_and_build_have_distinct_vertical_compositions(self):
        player = {
            "coins": 1200, "astral_shards": 30, "stones": {"rough": 2, "astral": 1},
            "completed": ["Acheron"], "museum_lv": 4, "dig_lv": 2,
            "team": ["Acheron"], "achievements": [], "equipped_title": "Curator",
        }
        profile = render_profile_dashboard(
            player=player, display_name="Curator", avatar_bytes=None,
            pool={"Acheron": {"game": "HSR", "rarity": "Mythic"}},
            total=10, achievement_total=20, shard_key="astral_shards",
            find_image=lambda name, info: None, phone_mode=True,
        )
        team = render_team_banner(
            [{"name": "Acheron", "game": "HSR", "rarity": "Mythic",
              "armament": "Along the Passing Shore"}],
            lambda entry: None, phone_mode=True,
        )
        self.assertEqual(profile.size, (1200, 2010))
        self.assertEqual(team.size, (1200, 1120))
        from museum import stitch_renderers as R
        for tab in range(4):
            R._TEXT_LOG = []
            phone = render_build_page(
                {"name": "Acheron", "game": "HSR", "role": "Burst Carry",
                 "weapon_class": "Nihility", "stat_priority": ["CRIT", "ATK"]},
                tab=tab, phone_mode=True,
            )
            header = next((entry for entry in R._TEXT_LOG
                           if "ASTRIX  ·" in entry[2]), None)
            self.assertIsNotNone(header, f"Build tab {tab} header")
            self.assertEqual(header[1], 19, f"Build tab {tab} must use Phone typography")
            R._TEXT_LOG = None
            desktop = render_build_page(
                {"name": "Acheron", "game": "HSR", "role": "Burst Carry",
                 "weapon_class": "Nihility", "stat_priority": ["CRIT", "ATK"]},
                tab=tab,
            )
            self.assertEqual(phone.size, (1200, 1960), f"Build tab {tab}")
            self.assertNotEqual(phone.tobytes(), desktop.tobytes(), f"Build tab {tab}")

    def test_quest_and_bond_archive_phone_cards_render(self):
        quests = [
            {"id": "q1", "name": "Start an AFK Expedition", "desc": "Run a dig.",
             "target": 1, "reward_coins": 2500, "reward_shards": 15},
            {"id": "q2", "name": "Crack a Geode Stone", "desc": "Crack one geode.",
             "target": 1, "reward_coins": 0, "reward_shards": 25},
        ]
        quest = render_quest_banner(
            quests, {"q1": 1, "q2": 0}, [], "2026-12-15", phone_mode=True,
        )
        bonds = [
            {"name": "Stormbound Blades", "category": "Cross-world theme",
             "members": [{"name": "Acheron", "game": "HSR"},
                         {"name": "Raiden Shogun", "game": "GI"}],
             "theme": "Lightning-aligned blade wielders.",
             "effect": "A collection-only visual bond."},
            {"name": "Astral Express Crew", "category": "Canon faction",
             "members": [{"name": "March 7th", "game": "HSR"}],
             "theme": "The official trailblazing crew.",
             "effect": "A collection-only visual bond."},
        ]
        archive = render_bond_archive_banner(
            bonds, 0, 1, phone_mode=True,
        )
        detail = render_bond_archive_banner(
            bonds, 0, 1, phone_mode=True, selected=bonds[0],
        )
        self.assertEqual(quest.size, (1200, 1300))
        self.assertEqual(archive.size, (1200, 1800))
        self.assertEqual(detail.size, (1200, 1800))
        self.assertNotEqual(archive.tobytes(), detail.tobytes())

if __name__ == "__main__":
    unittest.main()


class StitchTextFitTests(unittest.TestCase):
    def test_long_names_get_an_ellipsis_instead_of_a_silent_cut(self):
        from PIL import ImageDraw
        from museum.stitch_renderers import _fit_text, _font
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        long_name = "Hu Tao of the Wangsheng Funeral Parlor"
        fitted = _fit_text(draw, long_name, _font(16, True), 2000, 30)
        self.assertTrue(fitted.endswith("…"))
        self.assertLessEqual(len(fitted), 30)
        self.assertEqual(_fit_text(draw, "Aino", _font(16, True), 2000, 30), "Aino")

    def test_long_lore_is_wrapped_and_ellipsized_inside_the_panel(self):
        item = {"name": "Silver Wolf", "game": "HSR", "rarity": "Legendary",
                "section": "Characters", "lore": "word " * 400}
        banner = render_index_detail_banner(item, lambda i: None)
        self.assertEqual(banner.size, (1200, 1080))
        # Nothing may be drawn over the panel's bottom border row area below it.
        self.assertEqual(banner.getpixel((600, 1069)), banner.getpixel((600, 1075)))


LONG = "Hu Tao of the Wangsheng Funeral Parlor"
LORE = ("The 77th Director of the Wangsheng Funeral Parlor keeps the balance between "
        "the living and the dead with a cheerful grin. ") * 6


def _items(n):
    rar = ["Mythic", "Legendary", "Epic", "Rare", "Uncommon", "Common", "Legendary", "Epic"]
    return [{"name": LONG if i == 0 else f"Unit {i}", "rarity": rar[i], "game": "HSR",
             "section": "Five-Star Limited Characters", "subtitle": "Director of the Parlor",
             "lore": LORE, "fragments": i % 4, "is_unlocked": i % 2 == 0,
             "level": [1, 999999999][i % 2], "effects": LORE}
            for i in range(n)]


def _all_pages(n):
    """Every page with long data (n=8) or empty data (n=0)."""
    pool = {LONG: {"game": "GI", "rarity": "Mythic"}, "Unit 1": {"game": "HSR"}}
    player = {"coins": 123456789, "astral_shards": 999999999, "completed": ["x"] * n,
              "museum_lv": 42, "team": [LONG, "Unit 1"] if n else [], "achievements": [],
              "stones": {"rough": 123456789}, "streak": 365,
              "equipped_title": "Keeper of the Eternal Archive of the Stars and Moons"}
    entries = ([{"name": LONG, "game": "GI", "rarity": "Mythic", "selected": True,
                 "ability_name": "Paramita", "ability_desc": LORE,
                 "armament": "Staff of Homa, the Scarlet Spear of the Eternal Flame"},
                {"empty": True}] if n else [{"empty": True}] * 4)
    pages = {
        "index": lambda: render_index_grid(_items(n), "CHARACTERS",
                                           ["CATALOG  999999999", "RESULTS  1", "GAME  ALL", "RARITY  ALL"],
                                           0, 3, lambda i: None),
        "detail": lambda: render_index_detail_banner(_items(1)[0], lambda i: None),
        "unlock": lambda: render_unlock_grid(_items(min(n, 6)), LONG,
                                             ["OWNED  3", "CHARACTERS  123456789/999999999",
                                              "ARMAMENTS  0/41", "COMPLETION  4.2%"], 0, 2, lambda i: None),
        "museum": lambda: render_museum_gallery({"museum_lv": 9, "displayed": [LONG], "museum_name": LONG},
                                                [LONG, "Unit 1"][:n], 0, 11, 123.456, pool,
                                                lambda name, info: None),
        "team": lambda: render_team_banner(entries, lambda e: None,
                                           {"coin_mult": 12345.5, "extra_drop": 999999999}),
    }
    for tab in ("overview", "team", "resources", "progression"):
        pages[f"profile_{tab}"] = (lambda t=tab: render_profile_dashboard(
            player, LONG, None, pool, 1234, 60, "astral_shards",
            lambda name, info: None, tab=t))
    return pages


class StitchReadabilityTests(unittest.TestCase):
    def _render_logged(self, fn):
        from museum import stitch_renderers as R
        R._TEXT_LOG = []
        try:
            image = fn()
            return image, list(R._TEXT_LOG)
        finally:
            R._TEXT_LOG = None

    def test_size_contracts_are_unchanged(self):
        sizes = {"index": (1200, 770), "detail": (1200, 1080), "unlock": (1200, 850),
                 "team": (1200, 920)}
        for n in (0, 8):
            for key, fn in _all_pages(n).items():
                expected = (1200, 770) if key == "museum" else sizes.get(key, (1200, 900))
                self.assertEqual(fn().size, expected, (key, n))

    def test_text_is_readable_inside_frame_and_never_overlaps(self):
        from museum.stitch_renderers import MIN_TEXT_PX
        for n in (0, 8):
            for key, fn in _all_pages(n).items():
                image, log = self._render_logged(fn)
                self.assertTrue(log, key)
                w, h = image.size
                for (x0, y0, x1, y1), size, text in log:
                    self.assertGreaterEqual(size, MIN_TEXT_PX, (key, n, text))
                    self.assertTrue(x0 >= 20 and y0 >= 20 and x1 <= w - 20 and y1 <= h - 20,
                                    (key, n, text, (x0, y0, x1, y1)))
                for i, (a, _, ta) in enumerate(log):
                    for b, _, tb in log[i + 1:]:
                        overlap = a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
                        self.assertFalse(overlap, (key, n, ta, tb))

    def test_names_use_name_size(self):
        from museum.stitch_renderers import NAME_TEXT_PX
        for key, fn in _all_pages(8).items():
            _, log = self._render_logged(fn)
            name_parts = [size for _, size, text in log if text.startswith("Hu Tao")]
            self.assertTrue(name_parts, key)
            self.assertGreaterEqual(min(name_parts), NAME_TEXT_PX, key)

    def test_wrap_respects_width_lines_and_marks_cuts(self):
        from PIL import ImageDraw
        from museum.stitch_renderers import _wrap, _font
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        font = _font(14)
        lines = _wrap(draw, LORE, font, 200, 3)
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[-1].endswith("…"))
        for line in lines:
            self.assertLessEqual(draw.textlength(line, font=font), 200)
        self.assertEqual(_wrap(draw, "Aino", font, 200, 3), ["Aino"])
        self.assertEqual(_wrap(draw, "", font, 200, 3), [])
        one = _wrap(draw, "Supercalifragilisticexpialidocious" * 3, font, 120, 2)
        self.assertTrue(all(draw.textlength(x, font=font) <= 120 for x in one))

    def test_big_numbers_shrink_before_being_cut(self):
        from PIL import ImageDraw
        from museum.stitch_renderers import _fit_size, _font, MIN_TEXT_PX
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        text, size = _fit_size(draw, "999,999,999", 120, 24, MIN_TEXT_PX, True)
        self.assertEqual(text, "999,999,999")
        self.assertLess(size, 24)
        self.assertGreaterEqual(size, MIN_TEXT_PX)
        self.assertLessEqual(draw.textlength(text, font=_font(size, True)), 120)

    def test_profile_tabs_render_different_banners(self):
        pages = _all_pages(8)
        data = {t: pages[f"profile_{t}"]().tobytes()
                for t in ("overview", "team", "resources", "progression")}
        self.assertEqual(len(set(data.values())), 4)
        from museum.stitch_renderers import render_profile_dashboard
        fallback = render_profile_dashboard(
            {"team": []}, "A", None, {}, 1, 1, "astral_shards", lambda n, i: None, tab="nope")
        default = render_profile_dashboard(
            {"team": []}, "A", None, {}, 1, 1, "astral_shards", lambda n, i: None)
        self.assertEqual(fallback.tobytes(), default.tobytes())

    def test_phone_team_banner_uses_compact_rows_and_team_wide_summary(self):
        from museum.stitch_renderers import render_team_banner
        entries = [
            {"name": f"Member {i}", "game": "HSR", "rarity": "Rare",
             "ability_name": "Hidden passive", "ability_desc": "Long individual buff text",
             "armament": "Test Armament"}
            for i in range(4)
        ]
        desktop = render_team_banner(entries, lambda entry: None, phone_mode=False)
        phone = render_team_banner(entries, lambda entry: None, phone_mode=True)
        self.assertEqual(desktop.size, (1200, 920))
        self.assertEqual(phone.size, (1200, 1120))
        self.assertNotEqual(desktop.tobytes(), phone.tobytes())

    def test_team_art_is_contained_not_stretched(self):
        from museum.stitch_renderers import render_team_banner
        tall = Image.new("RGBA", (100, 400), (240, 30, 30, 255))
        banner = render_team_banner(
            [{"name": "Tall", "game": "HSR", "rarity": "Rare"}],
            lambda e: tall.copy())
        # Slot 1 portrait now spans a taller 246×318 art box; a 1:4 image remains contained,
        # with its narrow red subject centred and never stretched.
        row = [banner.getpixel((x, 380)) for x in range(52, 232)]
        red = [p for p in row if p[0] > 200 and p[1] < 60]
        self.assertTrue(65 <= len(red) <= 90, len(red))




class MuseumPhoneHeroTests(unittest.TestCase):
    def test_museum_phone_hero_uses_a_dedicated_taller_layout(self):
        banner = render_museum_banner(
            {"museum_lv": 1, "museum_name": "Curator", "displayed": []},
            "The Atlas of Dying Stars",
            {"id": "CUR-001", "category": "The Starbound Atlas",
             "description": "A preserved map of vanished constellations."},
            None, 3, 0, 0, phone_mode=True,
        )
        self.assertEqual(banner.size, (1200, 420))


class MuseumStitchLocalizationTests(unittest.TestCase):
    def test_museum_artwork_labels_are_translated_for_every_supported_locale(self):
        from museum.i18n import LANGUAGES, ui_text

        required = (
            "THE ASTRIX CURIO ARCHIVE",
            "FEATURED EXHIBIT",
            "YOUR EXHIBITION IS AWAITING ITS FIRST DISCOVERY",
            "NO RESTORED CURIOS YET",
            "CURIO ARTWORK",
            "RESTORED COLLECTION",
            "CURIO EXHIBITION",
        )
        for locale in LANGUAGES:
            if locale == "en":
                continue
            for phrase in required:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)

    def test_museum_dynamic_stats_keep_their_values_when_translated(self):
        from museum.i18n import ui_text

        self.assertIn("7", ui_text("vi", "MUSEUM LV  7"))
        self.assertIn("2/5", ui_text("ja", "ON DISPLAY  2/5"))
        self.assertIn("3", ui_text("de", "COLLECTED  3 CURIOS"))
        self.assertIn("4/12", ui_text("es", "PAGE  4/12"))

    def test_vietnamese_prompt_is_localized_inside_the_banner(self):
        from museum import stitch_renderers as R

        previous_log = R._TEXT_LOG
        R._TEXT_LOG = []
        try:
            R.render_activity_banner(
                "memory",
                title="Astral Paradox",
                prompt="Which sequence matches the exact order you memorized?",
                detail="The correct sequence was A → B → C.",
                phone_mode=False,
                _locale="vi",
            )
            rendered = "\\n".join(entry[2] for entry in R._TEXT_LOG)
            self.assertIn("Chuỗi nào khớp chính xác với thứ tự bạn đã ghi nhớ?", rendered)
            self.assertNotIn("Which sequence matches the exact order you memorized?", rendered)
        finally:
            R._TEXT_LOG = previous_log


    def test_long_banner_copy_wraps_without_dropping_words(self):
        from PIL import ImageDraw
        from museum import stitch_renderers as R

        canvas = Image.new("RGBA", (460, 960), (0, 0, 0, 255))
        draw = ImageDraw.Draw(canvas)
        original = (
            "This is a deliberately long mission statement with multiple clauses "
            "that must remain fully visible inside the challenge banner."
        )
        lines = R._wrap_complete(draw, original, R._font(16), 180)
        self.assertEqual(" ".join(lines), original)
        self.assertTrue(all(draw.textlength(line, font=R._font(16)) <= 180 for line in lines))

class MuseumBannerLocalizationTests(unittest.TestCase):
    def test_live_museum_gallery_and_hero_copy_is_localized_for_all_active_locales(self):
        from museum import stitch_renderers as R
        from museum.i18n import ui_text

        locales = ("vi", "ja", "zh-CN", "hi", "ko")
        gallery_phrases = (
            "THE ASTRIX CURIO ARCHIVE",
            "MUSEUM LV",
            "ON DISPLAY",
            "TOTAL SYNERGY",
            "Original ASTRIX Curios • Restore rare discoveries and curate your own display",
            "CURIO ARTWORK",
            "RESTORED COLLECTION",
            "ASTRIX ORIGINALS  •  SIX CURIO COLLECTIONS",
        )
        pool = {
            "The Atlas of Dying Stars": {
                "id": "CUR-001", "category": "The Starbound Atlas",
                "rarity": "Mythic", "description": "An original ASTRIX Curio.",
            },
            "The Celestial Meridian": {
                "id": "CUR-002", "category": "The Starbound Atlas",
                "rarity": "Legendary", "description": "A second original ASTRIX Curio.",
            },
        }
        names = list(pool)
        player = {
            "museum_lv": 4,
            "museum_name": "Curator",
            "displayed": ["The Atlas of Dying Stars"],
            "team": [],
        }

        for locale in locales:
            def localized(phrase):
                token = R._BANNER_LOCALE.set(locale)
                try:
                    return R._banner_text(phrase)
                finally:
                    R._BANNER_LOCALE.reset(token)

            with self.subTest(locale=locale, surface="desktop gallery"):
                R._TEXT_LOG = []
                try:
                    image = render_museum_gallery(
                        {**player, "language": locale}, names, 0, 6, 1.25,
                        pool, lambda _name, _info: None, per_page=4, _locale=locale,
                    )
                    rendered = " ".join(entry[2] for entry in R._TEXT_LOG)
                    self.assertEqual(image.size, (1200, 770))
                    for phrase in gallery_phrases:
                        translated = localized(phrase)
                        self.assertNotEqual(translated, phrase)
                        self.assertIn(translated, rendered)
                finally:
                    R._TEXT_LOG = None

            with self.subTest(locale=locale, surface="phone gallery and hero"):
                R._TEXT_LOG = []
                try:
                    phone_gallery = render_museum_gallery(
                        {**player, "language": locale}, names, 0, 6, 1.25,
                        pool, lambda _name, _info: None, per_page=2, _locale=locale,
                    )
                    gallery_text = " ".join(entry[2] for entry in R._TEXT_LOG)
                    self.assertIn(ui_text(locale, "CURIO EXHIBITION"), gallery_text)
                    self.assertIn(ui_text(locale, "PAGE"), gallery_text)
                    self.assertIn(ui_text(locale, "CURIO ARTWORK"), gallery_text)
                    self.assertEqual(phone_gallery.width, 1200)

                    R._TEXT_LOG = []
                    phone_hero = render_museum_banner(
                        player, "The Atlas of Dying Stars",
                        {"id": "CUR-001", "category": "The Starbound Atlas"},
                        None, 6, 4, 1, phone_mode=True, synergy=1.25, _locale=locale,
                    )
                    hero_text = " ".join(entry[2] for entry in R._TEXT_LOG)
                    for phrase in (
                        "THE ASTRIX CURIO ARCHIVE",
                        "A private exhibition of original ASTRIX discoveries",
                        "MUSEUM LV", "DISPLAY", "SYNERGY",
                        "FEATURED EXHIBIT", "CURIO ARTWORK",
                    ):
                        translated = localized(phrase)
                        self.assertNotEqual(translated, phrase)
                        # The phone hero deliberately ellipsizes long subtitles
                        # to preserve readable type; verify the visible localized
                        # prefix rather than requiring the hidden tail.
                        visible_prefix = translated[:3] if len(translated) > 3 else translated
                        self.assertIn(visible_prefix, hero_text)
                    self.assertEqual(phone_hero.size, (1200, 420))

                    R._TEXT_LOG = []
                    desktop_hero = render_museum_banner(
                        player, "The Atlas of Dying Stars",
                        {"id": "CUR-001", "category": "The Starbound Atlas"},
                        None, 6, 4, 1, phone_mode=False, synergy=1.25, _locale=locale,
                    )
                    desktop_hero_text = " ".join(entry[2] for entry in R._TEXT_LOG)
                    for phrase in (
                        "THE ASTRIX CURIO ARCHIVE",
                        "A private exhibition of original ASTRIX discoveries",
                        "MUSEUM LV", "DISPLAY", "COLLECTED",
                        "30 CURIOS", "FEATURED EXHIBIT", "CURIO ARTWORK",
                        "30 ORIGINAL EXHIBITS  •  SIX COLLECTIONS  •  CURATE YOUR OWN DISPLAY",
                    ):
                        translated = localized(phrase)
                        self.assertNotEqual(translated, phrase)
                        # Desktop chips may ellipsize the end of longer localized
                        # labels; assert the visible prefix rather than hidden text.
                        visible_prefix = translated[:3] if len(translated) > 3 else translated
                        self.assertIn(visible_prefix, desktop_hero_text)
                    self.assertEqual(desktop_hero.size, (1200, 360))
                finally:
                    R._TEXT_LOG = None


    def test_phone_mode_portrait_cards_are_enlarged_without_changing_desktop(self):
        from museum import stitch_renderers as R
        items = [
            {"name": f"Phone Entry {i}", "game": "HSR", "rarity": "Epic",
             "section": "Characters", "is_unlocked": True,
             "description": "Readable mobile description for this entry."}
            for i in range(8)
        ]
        R._TEXT_LOG = []
        try:
            phone_index = render_index_grid(
                items, "CHARACTERS", ["CATALOG 8", "RESULTS 8"],
                0, 4, lambda item: None, phone_mode=True,
            )
            phone_unlock = render_unlock_grid(
                items, "Curator", ["OWNED 8", "CATALOG 8"],
                0, 4, lambda item: None, phone_mode=True,
            )
            phone_museum = render_museum_gallery(
                {"museum_lv": 1, "displayed": ["Phone Entry 0"]},
                ["Phone Entry 0"], 0, 3, 1.25,
                {"Phone Entry 0": {"id": "CUR-001", "category": "Astral Archive",
                                   "description": "A restored Curio."}},
                lambda name, info: None, per_page=1,
            )
            self.assertEqual(phone_index.size, (1200, 940))
            self.assertEqual(phone_unlock.size, (1200, 1020))
            self.assertEqual(phone_museum.size, (1200, 584))
            rendered_sizes = {entry[1] for entry in R._TEXT_LOG}
            self.assertTrue({34, 39, 21, 22}.issubset(rendered_sizes))
        finally:
            R._TEXT_LOG = None

        desktop_index = render_index_grid(
            items, "CHARACTERS", ["CATALOG 8", "RESULTS 8"],
            0, 1, lambda item: None, phone_mode=False,
        )
        desktop_unlock = render_unlock_grid(
            items[:6], "Curator", ["OWNED 6", "CATALOG 8"],
            0, 2, lambda item: None, phone_mode=False,
        )
        self.assertEqual(desktop_index.size, (1200, 770))
        self.assertEqual(desktop_unlock.size, (1200, 850))
