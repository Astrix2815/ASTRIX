import unittest

from museum.i18n import localize_embed, localize_view, ui_text
from museum.pity import format_line, format_probability_line, full_character_progress_line
from museum.views import PullBannerView
from museum.stitch_renderers import _banner_text, _localized_banner


LOCALES = ("vi", "ja", "zh-CN", "hi", "ko")


class SummonLocalizationTests(unittest.TestCase):
    def test_pity_components_are_localized_for_every_supported_offline_locale(self):
        counters = {"Epic": 0, "Legendary": 19, "Mythic": 47}
        caps = {"Epic": 10, "Legendary": 50, "Mythic": 100}
        probabilities = {
            "Common": 0.1367,
            "Rare": 0.4019,
            "Epic": 0.2605,
            "Legendary": 0.1459,
            "Mythic": 0.0551,
        }
        for locale in LOCALES:
            with self.subTest(locale=locale):
                pity = format_line(counters, caps, language=locale)
                odds = format_probability_line(probabilities, language=locale)
                progress = full_character_progress_line(200, language=locale)
                self.assertNotIn("Epic", pity)
                self.assertNotIn("Legendary", pity)
                self.assertNotIn("Mythic", pity)
                self.assertNotIn("Common:", odds)
                self.assertNotIn("Rare:", odds)
                self.assertNotIn("Full Character:", progress)
                self.assertNotIn("Soft pity at", progress)

    def test_full_character_rules_and_summon_summary_templates_are_translated(self):
        source_lines = (
            "Full Character Pity: Astral Shards only · soft pity starts at 900 (1% trigger chance, +1% per pull) · guaranteed complete Character at 1,000. Natural full drops do not reset this counter.",
            "Natural full drop chance after a Character is rolled (Coins / Shards): Common 1.80% / 2.25% · Rare 1.00% / 1.25% · Epic 0.40% / 0.50% · Legendary 0.18% / 0.225% · Mythic 0.08% / 0.10%.",
            "Combined Rare+ base chance: **86.33%**. Luck multiplies Rare+ weights; it does not add percentage points.",
        )
        for locale in LOCALES:
            with self.subTest(locale=locale):
                for source in source_lines:
                    translated = ui_text(locale, source)
                    self.assertNotEqual(translated, source)
                natural_rates = ui_text(locale, source_lines[1])
                for rarity in ("Common", "Rare", "Epic", "Legendary", "Mythic"):
                    self.assertNotIn(rarity, natural_rates)
                full_pity_rules = ui_text(locale, source_lines[0])
                self.assertNotIn("Astral Shards", full_pity_rules)
                rendered_summary = (
                    f"**x50** (-260 {ui_text(locale, 'Astral Shards')}) • "
                    f"{ui_text(locale, 'Pity:')} "
                    + format_line(
                        {"Epic": 0, "Legendary": 19, "Mythic": 47},
                        {"Epic": 10, "Legendary": 50, "Mythic": 100},
                        language=locale,
                    )
                )
                self.assertNotIn("Astral Shards", rendered_summary)
                self.assertNotIn("Pity:", rendered_summary)
                self.assertNotIn("Epic", rendered_summary)
                self.assertNotIn("Legendary", rendered_summary)
                self.assertNotIn("Mythic", rendered_summary)
                odds_prefix = ui_text(
                    locale, "Base odds after active Luck/Event modifiers (before pity):"
                )
                self.assertNotIn("Base odds after", odds_prefix)


    def test_shared_stitch_banners_translate_headings_and_dynamic_labels(self):
        render_text = _localized_banner(lambda value: _banner_text(value))
        phrases = (
            "CURIO EXHIBITION",
            "THE ASTRIX CURIO ARCHIVE",
            "BOND DETAIL",
            "TEAM SUMMARY",
            "COLLECTION COMPLETION",
            "PAGE  2/8",
            "SLOT 01  •  NO CHARACTER ASSIGNED",
            "STREAK  •  3 DAYS",
            "UP TO 30 AP  ·  AVAILABLE",
            "MAIN STAT PRIORITY",
            "BUILD ALTERNATIVES",
            "CURRENCIES & GEODES",
            "ASTRIX BOND ARCHIVE",
            "ACTIVE TEAM SHOWCASE",
            "CONNECTED CHARACTERS",
            "RULES / REWARD INTELLIGENCE",
            "SITUATIONAL / EQUIPMENT NOTES",
            "CIPHER · MULTI-LAYER ANALYSIS",
            "SCANNER ACTIVE · FOUR SECTORS",
            "SELECT GAME · THEN CHOOSE DIFFICULTY",
            "4 encounters · layered clues",
            "5 encounters · interacting rules",
            "8 encounters · full-system mastery",
            "THE STARBOUND ATLAS",
            "ACTIVE SLOTS  2/4",
            "Select a Bond from the menu below to inspect its members, shared theme and archive effect.",
            "ASTRAL ARCADE",
            "TEMPORAL ORDER AUDIT",
        )
        # Static headings and fallback copy collected from every Stitch
        # renderer family (Index, Unlock, Museum, Team, Profile, Build, Bond,
        # Quest and Arcade). These are the strings most likely to be missed
        # when a new banner is added.
        renderer_phrases = (
            "ARCHIVE INDEX", "MULTIVERSE CATALOG", "NO ART",
            "No short description available.", "NO ENTRIES MATCH THESE FILTERS",
            "CHARACTER DETAIL", "ARTWORK UNAVAILABLE", "ARCHIVE ENTRY",
            "No additional description available.", "UNLOCKED COLLECTION",
            "Unlocked characters, armaments & shard restoration progress",
            "NOTHING UNLOCKED ON THIS PAGE YET", "UNIT ART", "✓ RESTORED",
            "◈ NOT RESTORED", "30 ORIGINAL CURIOS", "THE ASTRIX CURIO ARCHIVE",
            "ASTRIX CURIO ARTWORK", "THE STARBOUND ATLAS",
            "30 ORIGINAL EXHIBITS  •  SIX COLLECTIONS  •  CURATE YOUR OWN DISPLAY",
            "CURIO EXHIBITION", "MUSEUM LEVEL", "ON DISPLAY", "TOTAL SYNERGY",
            "YOUR EXHIBITION IS AWAITING ITS FIRST DISCOVERY",
            "NO RESTORED CURIOS YET",
            "Your display cases will appear here when your collection grows.",
            "ASTRIX ARCHIVE", "CURIO ARTWORK", "RESTORED COLLECTION",
            "ASTRIX ORIGINALS  •  SIX CURIO COLLECTIONS",
            "No character assigned to this slot", "No Armament",
            "PASSIVE  /  ARMAMENT", "ACTIVE TEAM", "YOUR ACTIVE TEAM",
            "CHARACTER + ARMAMENT", "EDIT WITH DISCORD CONTROLS", "TEAM SUMMARY",
            "EMPTY SLOT", "TEAM-WIDE BONUSES", "DROP LUCK", "EXTRA DROP",
            "Character passive", "No individual buff description available.",
            "INDIVIDUAL BUFF", "COIN BUFF", "TEAM SYNERGY", "CURATOR PROFILE",
            "Daily Streak", "CURATOR IDENTITY", "CURATOR LEVEL",
            "COLLECTION COMPLETION", "COLLECTION & ACTIVITY", "TEAM & SHOWCASE",
            "ACTIVE TEAM SHOWCASE", "RESOURCES / VAULT", "PROGRESSION / ARCHIVE",
            "RESOURCES  /  VAULT", "PROGRESSION  /  ARCHIVE",
            "ACTIVE TEAM LINEUP", "Assign from Team Builder",
            "No verified weapon fit", "Not indexed yet", "BEST COMPATIBLE WEAPON",
            "CHARACTER ART", "No verified compatible candidate.", "WEAPON FAMILY",
            "RANKED ALTERNATIVES", "FIT SCORE BREAKDOWN", "CHARACTER PROFILE",
            "CHARACTER ARTWORK", "RECOMMENDED BUILD",
            "No verified weapon fit has been curated yet.", "BUILD SNAPSHOT",
            "GAMEPLAY FOCUS", "WEAPON RANKING", "No verified weapon fit.",
            "ALTERNATIVE WEAPONS", "EQUIPMENT AFFINITY & STAT PRIORITY",
            "No equipment affinity has been curated yet.", "CURATED EQUIPMENT SETS",
            "SUBSTAT PRIORITY", "BEST TEAM / SYNERGY LOGIC", "CURATED BEST TEAM",
            "ALTERNATIVE TEAMS", "Alternative team", "ASTRIX CROSS-GAME BONDS",
            "No Cross-Game Bond is recorded for this character.", "ASTRIX BOND",
            "Collection connection", "COMBAT ROTATION",
            "Combat loop has not been curated yet.", "SKILL PRIORITY",
            "SITUATIONAL / EQUIPMENT NOTES",
            "No situational or equipment notes have been curated yet.",
            "BUILD ALTERNATIVES", "ASTRIX QUEST LOG", "READY TO CLAIM",
            "BOND EXPLORER", "ASTRIX BOND ARCHIVE", "SHARED THEME",
            "BOND MEMBERS", "SUPPORTED ARCHIVE EFFECT",
            "No additional archive effect recorded.", "CONNECTED CHARACTERS",
            "ARCHIVE EFFECT", "NO BONDS MATCH THIS SEARCH", "INSPECT BELOW",
            "BOND DETAIL",
            "Select a Bond from the menu below to inspect its members, shared theme and archive effect.",
            "ARCHIVE NOTES", "WEAPON ARCHIVE", "ARMAMENT RESONANCE",
            "FAMILY UNVERIFIED", "TOP FIT", "BUILD OVERVIEW", "BUILD EQUIPMENT",
            "BUILD SYNERGY", "BUILD ADVANCED",
            "Weapon compatibility • equipment affinity • stat priorities",
            "Team role blueprint • synergy • cross-game bonds",
            "Combat loop • skill order • scoring methodology", "ASTRIX FIT",
            "Weapon family or candidate has not been verified.",
            "No compatible candidate is indexed.",
            "No verified compatible weapon candidates are available.", "WEAPON FIT",
            "EQUIPMENT  →  SYNERGY  →  ADVANCED",
            "No verified weapon-fit rationale.", "ASTRIX STAT PRIORITY",
            "FOCUS TAGS", "TEAM SYNERGY BLUEPRINT", "ASTRIX SYNERGY LOGIC",
            "CROSS-GAME BONDS", "Collection / lore connection",
            "COMBAT LOOP & SKILL PRIORITY", "ROTATION / COMBAT LOOP",
            "EQUIPMENT AFFINITY", "WEAPON FIT METHODOLOGY", "SCORE RUN",
            "ACTIVITIES HUB", "SELECT DIFFICULTY", "PLAYER STATISTICS",
            "CHALLENGE RESULTS", "GAME BRIEFING", "TOTAL AP", "DAILY ATTEMPTS",
            "SELECT GAME · THEN CHOOSE DIFFICULTY", "SELECT THIS DIFFICULTY",
            "MISSION BRIEFING", "RULES / REWARD INTELLIGENCE", "LIFETIME AP",
            "SPENDABLE AP", "GAME RECORDS", "PER-GAME RECORDS", "RUN RESULT",
            "REWARD / SESSION SUMMARY", "CONSTELLATION SEQUENCE",
            "RECALL / MATCHING LOGIC", "ENCRYPTED TRANSMISSION",
            "DECRYPTION INTELLIGENCE", "GEODE SCANNER READOUT", "SECTOR ANALYSIS",
            "TACTICAL ENCOUNTER", "WARDEN INTELLIGENCE",
            "THREE-TURN TACTICAL RUN", "ARCHIVE ENCRYPTION ACTIVE",
            "MEMORY SEQUENCE ACTIVE", "ASTRAL ARCADE", "LIFETIME / SPENDABLE AP",
            "TEMPORAL ORDER AUDIT", "CAUSAL CONSTRAINTS", "CRYSTAL LATTICE",
            "ENERGY ROUTING ANALYSIS", "MISSION / CHALLENGE",
            "TACTICAL PHASE ACTIVE", "CRYSTAL LATTICE ACTIVE",
            "TIMELINE ANALYSIS ACTIVE",
        )
        for locale in LOCALES:
            with self.subTest(locale=locale):
                for phrase in phrases + renderer_phrases:
                    translated = render_text(phrase, _locale=locale)
                    self.assertNotEqual(translated, phrase, msg=f"{locale}: {phrase}")

    def test_desktop_and_phone_pull_surfaces_localize_titles_fields_and_controls(self):
        for locale in LOCALES:
            for phone_mode in (False, True):
                with self.subTest(locale=locale, phone_mode=phone_mode):
                    view = PullBannerView(
                        cog=None,
                        user_id=123,
                        results=[{
                            "name": "Example Character",
                            "game": "HSR",
                            "rarity": "Mythic",
                            "section": "Characters",
                        }],
                        currency="shards",
                        phone_mode=phone_mode,
                        language=locale,
                    )
                    embed, _files = view.build_payload()
                    embed = localize_embed(embed, locale)
                    localize_view(view, locale)
                    self.assertNotIn("ASTRAL SUMMON", embed.title)
                    field_names = " ".join(field.name for field in embed.fields)
                    self.assertNotIn("Pity Tracker", field_names)
                    self.assertNotIn("Summon Rates", field_names)
                    placeholders = " ".join(
                        str(getattr(item, "placeholder", "") or "")
                        for item in view.children
                    )
                    self.assertNotIn("Choose Roll Currency", placeholders)
                    self.assertNotIn("Select an item to view detail", placeholders)


if __name__ == "__main__":
    unittest.main()
