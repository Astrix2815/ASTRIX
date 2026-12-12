import unittest

from museum.views import GeodeCrackResultsView


class GeodeCrackResultsViewTests(unittest.TestCase):
    def _view(self, count=5):
        results = [
            {
                "name": f"Relic {index}",
                "game": "HSR",
                "rarity": "Epic",
                "result": f"+1x [Relic {index}] (1/3)",
                "image": None,
            }
            for index in range(1, count + 1)
        ]
        return GeodeCrackResultsView(
            owner_id=123,
            stone_name="Rough Geode Stone",
            stone_emoji="🪨",
            results=results,
            summary="💠 +2 Astral Shards",
            language="en",
        )

    def test_five_crack_results_are_shown_one_at_a_time(self):
        view = self._view()
        embed, files = view.build_payload()
        self.assertEqual(len(view.results), 5)
        self.assertEqual(len(files), 0)
        self.assertIn("Relic 1", embed.title)
        self.assertIn("1/5", embed.author.name)
        self.assertEqual(len(embed.fields), 2)
        self.assertEqual(view.page, 0)

    def test_next_result_page_keeps_artwork_detail_and_hides_first_page_summary(self):
        view = self._view()
        view.page = 1
        embed, _ = view.build_payload()
        self.assertIn("Relic 2", embed.title)
        self.assertIn("2/5", embed.author.name)
        self.assertEqual(len(embed.fields), 1)
        self.assertEqual(embed.fields[0].name, "Discovery")

    def test_single_crack_has_no_enabled_navigation(self):
        view = self._view(count=1)
        buttons = [item for item in view.children if hasattr(item, "disabled")]
        self.assertEqual(len(buttons), 3)
        self.assertTrue(buttons[0].disabled)
        self.assertTrue(buttons[2].disabled)


if __name__ == "__main__":
    unittest.main()
