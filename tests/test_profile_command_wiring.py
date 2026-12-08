from pathlib import Path
import unittest


class ProfileCommandWiringTests(unittest.TestCase):
    def test_profile_command_uses_current_carousel_api(self):
        root = Path(__file__).resolve().parents[1]
        cog_source = (root / "museum" / "cog.py").read_text(encoding="utf-8")
        view_source = (root / "museum" / "views.py").read_text(encoding="utf-8")

        self.assertNotIn("view.add_accessible_summary(", cog_source)
        self.assertIn("await asyncio.to_thread(view._build_tab_payload)", cog_source)
        self.assertIn("def _build_tab_payload(", view_source)
        self.assertIn("asyncio.to_thread(self._build_tab_payload)", view_source)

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
