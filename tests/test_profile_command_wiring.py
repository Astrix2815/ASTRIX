from pathlib import Path
import unittest


class ProfileCommandWiringTests(unittest.TestCase):
    def test_profile_command_uses_full_dashboard_and_multi_select(self):
        root = Path(__file__).resolve().parents[1]
        cog_source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        view_source = (root / "museum" / "views.py").read_text(encoding="utf-8")
        renderer_source = (root / "museum" / "stitch_renderers.py").read_text(encoding="utf-8")

        self.assertNotIn("view.add_accessible_summary(", cog_source)
        self.assertIn('aliases=["p"]', cog_source)
        self.assertIn("member: discord.Member | None = None", cog_source)
        self.assertIn("await asyncio.to_thread(view._build_tab_payload)", cog_source)
        self.assertIn("def _build_tab_payload(", view_source)
        self.assertIn("DETAIL_OPTIONS", view_source)
        self.assertIn("max_values=len(options)", view_source)
        self.assertIn("render_profile_dashboard", renderer_source)
        self.assertIn("ACTIVE TEAM LINEUP", renderer_source)

    def test_profile_navigation_does_not_call_removed_summary_api(self):
        root = Path(__file__).resolve().parents[1]
        runtime_sources = [
            root / "museum" / "cog.py",
            root / "museum" / "views.py",
            root / "museum" / "extra_cog.py",
        ]
        for path in runtime_sources:
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertNotIn(".add_accessible_summary(", source)


if __name__ == "__main__":
    unittest.main()
