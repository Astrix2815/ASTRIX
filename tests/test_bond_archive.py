import unittest

from museum.build_guides import GUIDE_ROSTERS
from museum.buff_research import BOND_MEMBER_ALIASES, CROSS_GAME_BONDS


def _slug(value):
    return "".join(character for character in str(value).casefold() if character.isalnum())


class BondArchiveDataTests(unittest.TestCase):
    def test_every_bond_member_resolves_in_its_declared_game(self):
        roster_slugs = {
            game: {_slug(name) for name in names}
            for game, names in GUIDE_ROSTERS.items()
        }
        for bond in CROSS_GAME_BONDS:
            self.assertEqual(
                len(bond["members"]), len(bond["games"]),
                msg=f"Member/game count mismatch in {bond['id']}",
            )
            for member, game in zip(bond["members"], bond["games"]):
                slug = _slug(member)
                slug = BOND_MEMBER_ALIASES.get(slug, slug)
                self.assertIn(
                    slug, roster_slugs.get(game, set()),
                    msg=f"{bond['id']}: {member} is not in {game}",
                )

    def test_archive_covers_all_five_games_with_four_member_same_game_squads(self):
        games = set(GUIDE_ROSTERS)
        for game in games:
            self.assertTrue(
                any(
                    len(bond["members"]) >= 4
                    and set(bond["games"]) == {game}
                    for bond in CROSS_GAME_BONDS
                ),
                msg=f"No four-member same-game Bond for {game}",
            )

    def test_archive_contains_a_five_world_bond(self):
        self.assertTrue(
            any(set(bond["games"]) == set(GUIDE_ROSTERS) for bond in CROSS_GAME_BONDS)
        )

    def test_archive_includes_serious_three_member_bonds(self):
        trios = [
            bond for bond in CROSS_GAME_BONDS
            if len(bond["members"]) == 3
            and bond.get("bond_type") == "CROSS-WORLD THEME"
        ]
        self.assertGreaterEqual(len(trios), 3)

    def test_canon_faction_records_are_explicitly_labelled(self):
        factions = [
            bond for bond in CROSS_GAME_BONDS
            if bond.get("bond_type") == "CANON FACTION"
        ]
        self.assertGreaterEqual(len(factions), 5)
        self.assertTrue(all(len(bond["members"]) >= 4 for bond in factions))

    def test_bond_ids_are_unique(self):
        ids = [bond["id"] for bond in CROSS_GAME_BONDS]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
