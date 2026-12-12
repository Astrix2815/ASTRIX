import unittest

from museum.community import _role_changes


class CommunityRoleMenuTests(unittest.TestCase):
    def test_adding_a_game_role_preserves_existing_other_game_roles(self):
        to_add, to_remove = _role_changes({"hsr"}, {"genshin", "wuwa"}, "add")
        self.assertEqual(to_add, {"hsr"})
        self.assertEqual(to_remove, set())

    def test_removing_a_game_role_only_removes_the_explicit_selection(self):
        to_add, to_remove = _role_changes({"hsr"}, {"hsr", "genshin", "wuwa"}, "remove")
        self.assertEqual(to_add, set())
        self.assertEqual(to_remove, {"hsr"})

    def test_unknown_role_values_are_ignored(self):
        to_add, to_remove = _role_changes({"hsr", "unknown"}, set(), "add")
        self.assertEqual(to_add, {"hsr"})
        self.assertEqual(to_remove, set())


if __name__ == "__main__":
    unittest.main()
