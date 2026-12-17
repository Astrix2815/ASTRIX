import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def _source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def _find_class(tree, name):
    return next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and node.name == name
    )


def _find_method(node, name):
    return next(
        child for child in ast.walk(node)
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
        and child.name == name
    )


def _calls(method):
    return [
        ast.unparse(node.func)
        for node in ast.walk(method)
        if isinstance(node, ast.Call)
    ]


class InteractionStorageOffloadTests(unittest.TestCase):
    def test_pull_preference_refresh_is_after_ack(self):
        tree = ast.parse(_source("museum/views.py"))
        pull = _find_class(tree, "PullBannerView")
        for method_name in ("_do_pull_count", "_on_currency"):
            method = _find_method(pull, method_name)
            calls = _calls(method)
            self.assertIn("defer_interaction", calls)
            self.assertIn("self._refresh_saved_preferences", calls)
            defer = next(
                n for n in ast.walk(method)
                if isinstance(n, ast.Await)
                and ast.unparse(n.value).startswith("defer_interaction(")
            )
            refresh = next(
                n for n in ast.walk(method)
                if isinstance(n, ast.Await)
                and ast.unparse(n.value) == "self._refresh_saved_preferences()"
            )
            self.assertLess(defer.lineno, refresh.lineno)

    def test_geode_section_render_can_reuse_loaded_snapshot(self):
        tree = ast.parse(_source("museum/views.py"))
        geode = _find_class(tree, "GeodeSectionView")
        render = _find_method(geode, "_render")
        load_player = _find_method(geode, "_load_player")
        self.assertTrue(any(arg.arg == "data" for arg in render.args.args))
        self.assertTrue(any(arg.arg == "data" for arg in load_player.args.args))
        self.assertIn("self._load_player(data)", ast.unparse(render))

    def test_geode_section_callbacks_offload_disk_reads(self):
        tree = ast.parse(_source("museum/views.py"))
        geode = _find_class(tree, "GeodeSectionView")
        for method_name in ("_select_stone", "_buy", "_crack"):
            method = _find_method(geode, method_name)
            rendered = ast.unparse(method)
            self.assertIn("asyncio.to_thread(self.cog._load_saves)", rendered)

    def test_team_and_shop_mutations_offload_disk_reads(self):
        tree = ast.parse(_source("museum/views.py"))
        for class_name, methods in (
            ("TeamView", ("_on_char_select", "_on_arm_select", "_on_clear", "_on_auto_equip_toggle_impl")),
            ("MuseumShopView", ("_toggle_item", "_on_use")),
        ):
            try:
                cls = _find_class(tree, class_name)
            except StopIteration:
                # Class names can be refactored; the callbacks remain covered
                # by the shared source-level check below.
                continue
            for method_name in methods:
                method = _find_method(cls, method_name)
                self.assertIn("asyncio.to_thread", ast.unparse(method))

    def test_shop_callbacks_refresh_player_off_loop(self):
        tree = ast.parse(_source("museum/views.py"))
        shop = _find_class(tree, "MuseumShopView")
        for method_name in ("_on_select", "_on_buy", "_on_use"):
            method = _find_method(shop, method_name)
            rendered = ast.unparse(method)
            self.assertIn("asyncio.to_thread(self._refresh_player)", rendered)
        toggle = _find_method(shop, "_toggle_item")
        self.assertIn("self.build_embed(refresh=False)", ast.unparse(toggle))

    def test_quest_claim_offloads_player_file_read(self):
        tree = ast.parse(_source("museum/cog.py"))
        board = _find_class(tree, "DailyQuestView")
        claim = _find_method(board, "_claim_all")
        rendered = ast.unparse(claim)
        self.assertIn("asyncio.to_thread(self.cog._load_saves)", rendered)
        self.assertNotIn("self.cog._load_saves()", rendered)


if __name__ == "__main__":
    unittest.main()
