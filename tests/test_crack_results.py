import unittest

from museum.views import GeodeCrackResultsView
class CrackPhoneModeScopeTests(unittest.TestCase):
  def test_compact_result_pager_is_gated_by_phone_mode_and_desktop_batch_remains(self):
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "museum" / "cog.py").read_text(encoding="utf-8")
    crack = source.split("async def _crack_cmd_locked", 1)[1].split(
        '  @commands.hybrid_command(\n      name="event"', 1
    )[0]
    self.assertIn('if bool(player.get("phone_mode")):', crack)
    self.assertIn("GeodeCrackResultsView(", crack)
    self.assertIn("result_embeds = []", crack)
    self.assertIn("Cracked {count}x", crack)
    self.assertIn("result_files.append(discord.File", crack)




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
