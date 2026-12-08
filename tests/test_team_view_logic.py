import unittest

from museum.abilities import compute_team_loadout_buffs, get_character_ability
from museum.views import _normalize_team_slots, _team_banner_cache_signature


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
        "Signature (Moderate Gap)",
    )


if __name__ == "__main__":
  unittest.main()
