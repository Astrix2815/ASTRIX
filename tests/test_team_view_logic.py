import os
import tempfile
import unittest

from PIL import Image

from museum.abilities import compute_team_loadout_buffs, get_character_ability
from museum.views import TeamView, _normalize_team_slots, _team_banner_cache_signature, _render_clean_team_banner


class TeamViewLogicTests(unittest.TestCase):
  def test_cache_signature_ignores_unhashable_slot_detail_payload(self):
    signature = _team_banner_cache_signature(
        [{"name": "Silver Wolf Lv.999", "game": "HSR", "empty": False}],
        {
            "coin_mult": 0.35,
            "luck_mult": 0.63,
            "synergy_flat": 0.15,
            "extra_drop": 1,
            "team_amp": 0.0,
            "slots": [{"slot": 1, "slug": "silverwolflv999"}],
        },
    )
    # This used to raise TypeError: unhashable type: 'list' because the entire
    # buff dictionary (including its nested slots list) was used as a cache key.
    self.assertIsInstance(hash(signature), int)

  def test_populated_team_payload_keeps_character_banner(self):
    with tempfile.TemporaryDirectory() as temp_dir:
      art_path = os.path.join(temp_dir, "SilverWolf.png")
      Image.new("RGBA", (80, 160), (220, 180, 90, 255)).save(art_path)

      class FakeCog:
        artifact_pool = {
            "Silver Wolf Lv.999": {
                "game": "HSR",
                "rarity": "Mythic",
                "section": "Characters",
                "local_image": art_path,
            }
        }

        def _compute_synergy(self, player):
          return 1.0

        def _load_saves(self):
          return {}

        def _get_player(self, user_id, data):
          return {"language": "vi"}

      player = {
          "team": ["Silver Wolf Lv.999"],
          "completed": ["Silver Wolf Lv.999"],
          "equipped_armaments": {},
      }
      view = TeamView(FakeCog(), 123, player, display_name="Tester")
      embed, files = view.build_payload(player=player)

      self.assertEqual(len(files), 1)
      self.assertEqual(files[0].filename, "team_banner.png")
      self.assertEqual(embed.image.url, "attachment://team_banner.png")
      self.assertGreater(len(files[0].fp.getvalue()), 1000)

  def test_clean_team_banner_accepts_locale_without_view_instance(self):
    raw = _render_clean_team_banner([{"empty": True}], language="vi")
    self.assertIsInstance(raw, bytes)
    self.assertGreater(len(raw), 1000)

  def test_empty_slots_do_not_shift_later_characters(self):
    self.assertEqual(
        _normalize_team_slots(["Silver Wolf Lv.999", "", "Zhongli"]),
        ["Silver Wolf Lv.999", "", "Zhongli", ""],
    )
    self.assertEqual(_normalize_team_slots([]), ["", "", "", ""])

  def test_display_name_resolves_to_variant_ability(self):
    ability = get_character_ability("Silver Wolf Lv.999")
    self.assertEqual(ability["name"], "Lv.999 Root Access")

  def test_display_name_armament_key_contributes_to_loadout(self):
    result = compute_team_loadout_buffs(
        ["Silver Wolf Lv.999"],
        {"Silver Wolf Lv.999": "Admin Overflow Override"},
    )
    self.assertTrue(result["slots"][0]["loadout"]["equipped"])
    self.assertEqual(
        result["slots"][0]["loadout"]["label"],
        "Alt / F2P Match",
    )


  def test_armament_search_finds_owned_items_beyond_initial_dropdown_page(self):
    class FakeCog:
      artifact_pool = {
          "Firefly": {"section": "Characters"},
          "Alpha Blade": {"section": "Armaments"},
          "Beta Sword": {"section": "Weapons"},
          "Gamma W-Engine": {"section": "W-Engines"},
      }

    player = {
        "team": ["Firefly"],
        "completed": ["Firefly", "Alpha Blade", "Beta Sword", "Gamma W-Engine"],
        "equipped_armaments": {},
    }
    view = TeamView(FakeCog(), 123, player, display_name="Tester")
    results = view._get_unlocked_by_sections(
        {"armaments", "weapons", "w-engines"}, query="gamma", limit=None
    )
    self.assertEqual(results, ["Gamma W-Engine"])

  def test_team_view_serializes_slot_selection_and_team_mutations(self):
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "museum" / "views.py").read_text(
        encoding="utf-8"
    )
    team_view = source.split("class TeamView(", 1)[1].split(
        "class _UnlockNameSearchModal", 1
    )[0]
    for assignment in (
        "slot_select.callback = single_flight_callback(self, _on_slot_select)",
        "char_select.callback = single_flight_callback(self, _on_char_select)",
        "arm_select.callback = single_flight_callback(self, _on_arm_select)",
        "clear_btn.callback = single_flight_callback(self, _on_clear)",
        "refresh_btn.callback = single_flight_callback(self, _on_refresh)",
    ):
        with self.subTest(assignment=assignment):
            self.assertIn(assignment, team_view)


if __name__ == "__main__":
  unittest.main()


  def test_equipped_armament_grants_trait_driven_archaeology_rewards(self):
    result = compute_team_loadout_buffs(
        ["Silver Wolf Lv.999"],
        {"Silver Wolf Lv.999": "Admin Overflow Override"},
    )
    slot = result["slots"][0]["loadout"]
    self.assertTrue(slot["equipped"])
    self.assertTrue(slot["archaeology_buff"])
    self.assertFalse(slot["combat_effect"])
    self.assertIn("geode_chance", result)
    self.assertIn("armament_bonus", result)

  def test_incompatible_armament_has_no_archaeology_reward(self):
    result = compute_team_loadout_buffs(
        ["Silver Wolf Lv.999"],
        {"Silver Wolf Lv.999": "Aquila Favonia"},
    )
    slot = result["slots"][0]["loadout"]
    self.assertEqual(slot["archaeology_buff"]["luck_mult"], 0.0)
    self.assertEqual(slot["archaeology_buff"]["geode_chance"], 0.0)

  def test_armament_rewards_obey_independent_team_caps(self):
    result = compute_team_loadout_buffs(
        ["Silver Wolf Lv.999", "Acheron", "Kafka", "Sampo"],
        {
          "Silver Wolf Lv.999": "Admin Overflow Override",
          "Acheron": "Along the Passing Shore",
          "Kafka": "Reforged Remembrance",
          "Sampo": "Incessant Rain",
        },
    )
    bonus = result["armament_bonus"]
    self.assertLessEqual(bonus["coin_mult"], 0.12)
    self.assertLessEqual(bonus["luck_mult"], 0.12)
    self.assertLessEqual(bonus["synergy_flat"], 0.08)
    self.assertLessEqual(bonus["geode_chance"], 0.08)
    self.assertLessEqual(bonus["bonus_fragment_chance"], 0.08)
    self.assertLessEqual(bonus["extra_drop"], 2)
