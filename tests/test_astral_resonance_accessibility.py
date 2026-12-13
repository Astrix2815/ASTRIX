import pathlib
import unittest

from museum.buff_research import get_active_cross_game_bonds
from museum.abilities import compute_team_loadout_buffs, evaluate_slot_loadout


ROOT = pathlib.Path(__file__).resolve().parents[1]


class AstralResonanceAccessibilityTests(unittest.TestCase):
    def test_cross_game_bond_requires_both_members(self):
        self.assertEqual(get_active_cross_game_bonds(["acheron"]), [])
        bonds = get_active_cross_game_bonds(["acheron", "raiden"])
        self.assertEqual([bond["id"] for bond in bonds], ["cross_stormbound_blades"])

    def test_cross_game_bonds_are_collection_only(self):
        for bond in get_active_cross_game_bonds(["kafka", "burnice"]):
            self.assertEqual(bond["effect_type"], "collection_visual")
            self.assertIn("visual", bond["effect_type"])

    def test_signature_equipment_activates_perfect_synchronization(self):
        result = evaluate_slot_loadout("acheron", "Along the Passing Shore")
        self.assertEqual(
            result["special_bond"]["name"],
            "Perfect Synchronization",
        )
        self.assertEqual(result["special_bond"]["effect_type"], "collection_visual")

    def test_team_calculation_exposes_cross_game_bond_metadata(self):
        result = compute_team_loadout_buffs(["acheron", "raiden"], {})
        self.assertEqual(
            [bond["id"] for bond in result["cross_game_bonds"]],
            ["cross_stormbound_blades"],
        )

    def test_roster_lookup_has_search_fuzzy_match_and_clear(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("class RosterSearchModal", source)
        self.assertIn("difflib.get_close_matches", source)
        self.assertIn('label="Search"', source)
        self.assertIn('label="Clear search"', source)
        self.assertIn("self.all_stems", source)
        self.assertIn("ROSTER_PER_PAGE = 20", source)

    def test_search_is_scoped_to_the_user_who_opened_the_roster(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("str(interaction.user.id) != view.uid", source)


if __name__ == "__main__":
    unittest.main()
