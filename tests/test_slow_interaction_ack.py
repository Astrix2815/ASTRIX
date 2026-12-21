import ast
import pathlib
import unittest
from types import SimpleNamespace

from museum.community import AnswerFeedbackView
from museum.community_reports import PulseSelect


ROOT = pathlib.Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, events):
        self.events = events
        self.done = False

    def is_done(self):
        return self.done

    async def defer(self, **kwargs):
        self.events.append(("defer", kwargs))
        self.done = True

    async def send_message(self, *args, **kwargs):
        self.events.append(("initial", args, kwargs))
        self.done = True


class FakeFollowup:
    def __init__(self, events):
        self.events = events

    async def send(self, *args, **kwargs):
        self.events.append(("followup", args, kwargs))


class SlowCallbackAcknowledgementTests(unittest.IsolatedAsyncioTestCase):
    async def test_answer_feedback_defers_before_storage_and_uses_followup(self):
        events = []

        class Store:
            def vote(self, guild_id, response_id, value):
                self.assert_deferred()
                events.append(("stored", guild_id, response_id, value))
                return True

            @staticmethod
            def assert_deferred():
                if not any(event[0] == "defer" for event in events):
                    raise AssertionError("feedback storage started before ACK")

        view = AnswerFeedbackView(Store(), 123, "en")
        view.response_id = 456
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=789),
            response=FakeResponse(events),
            followup=FakeFollowup(events),
        )

        await view._vote(interaction, "helpful")

        self.assertEqual(events[0][0], "defer")
        self.assertEqual(events[1], ("stored", 123, 456, "helpful"))
        self.assertEqual(events[2][0], "followup")
        self.assertTrue(events[2][2]["ephemeral"])

    async def test_pulse_vote_defers_before_storage_and_uses_followup(self):
        events = []

        class Store:
            def cast_pulse_vote(self, guild_id, pulse_id, user_id, choice):
                if not any(event[0] == "defer" for event in events):
                    raise AssertionError("pulse storage started before ACK")
                events.append(("stored", guild_id, pulse_id, user_id, choice))

        select = PulseSelect(Store(), {"id": "pulse-1", "options": ["A", "B"]}, "en")
        select._values = ["1"]
        interaction = SimpleNamespace(
            guild=SimpleNamespace(id=123),
            user=SimpleNamespace(id=789),
            response=FakeResponse(events),
            followup=FakeFollowup(events),
        )

        await select.callback(interaction)

        self.assertEqual(events[0][0], "defer")
        self.assertEqual(events[1], ("stored", 123, "pulse-1", 789, 1))
        self.assertEqual(events[2][0], "followup")
        self.assertTrue(events[2][2]["ephemeral"])

    def test_private_moderator_hybrid_commands_defer_ephemerally(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)

        private_names = next(
            node for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "_PRIVATE_HYBRID_COMMANDS"
                    for target in node.targets)
        )
        self.assertIsInstance(private_names.value, ast.Call)
        self.assertEqual(ast.unparse(private_names.value.func), "frozenset")
        configured = {
            item.value for item in private_names.value.args[0].elts
            if isinstance(item, ast.Constant)
        }
        self.assertEqual(
            configured,
            {
                "report", "reports", "pulse_results", "pulse_end",
                "runtime_errors", "report_status", "report_channel",
            },
        )

        handler = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "_defer_slash_commands"
        )
        calls = [node for node in ast.walk(handler) if isinstance(node, ast.Call)]
        defer = next(node for node in calls if ast.unparse(node.func) == "ctx.defer")
        self.assertEqual(
            {kw.arg: ast.unparse(kw.value) for kw in defer.keywords},
            {"ephemeral": "ephemeral"},
        )
        self.assertIn("_PRIVATE_HYBRID_COMMANDS", ast.unparse(handler))
        self.assertIn("qualified_name", ast.unparse(handler))

    def test_timezone_save_defers_before_loading_and_saving_player_data(self):
        source = (ROOT / "museum" / "cog.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        callback = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "save_personal_timezone"
        )
        calls = [node for node in ast.walk(callback) if isinstance(node, ast.Call)]
        defer = next(node for node in calls if ast.unparse(node.func) == "defer_interaction")
        load = next(node for node in calls if ast.unparse(node.func) == "asyncio.to_thread")
        self.assertLess(defer.lineno, load.lineno)
        self.assertIn("interaction.followup.send", ast.unparse(callback))

    def test_museum_language_settings_defers_before_save_lookup(self):
        source = (ROOT / "museum" / "views.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        callback = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "_open_language_settings"
        )
        calls = [node for node in ast.walk(callback) if isinstance(node, ast.Call)]
        defer = next(node for node in calls if ast.unparse(node.func) == "defer_interaction")
        load = next(node for node in calls if ast.unparse(node.func) == "asyncio.to_thread")
        self.assertLess(defer.lineno, load.lineno)


    def test_arcade_cog_checks_do_not_gate_public_channels_or_load_storage(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "museum" / "activities.py").read_text(encoding="utf-8")
        cog_check = source.split("async def cog_check", 1)[1].split("async def interaction_check", 1)[0]
        interaction_check = source.split("async def interaction_check", 1)[1].split("def _game", 1)[0]
        for check in (cog_check, interaction_check):
            with self.subTest(check=check[:40]):
                self.assertIn("return True", check)
                self.assertNotIn("is_allowed_gameplay_channel", check)
                self.assertNotIn("designated ASTRIX game categories", check)
                self.assertNotIn("await self._language", check)
                self.assertNotIn("await defer_interaction", check)

    def test_owner_reload_button_defers_before_loading_extension(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        view = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "OwnerSecretView"
        )
        method = next(
            node for node in view.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "btn_reload"
        )
        calls = [
            node for node in ast.walk(method)
            if isinstance(node, ast.Call)
        ]
        defer = next(
            node for node in calls
            if ast.unparse(node.func) == "defer_interaction"
        )
        reload_call = next(
            node for node in calls
            if ast.unparse(node.func) == "bot.load_museum_extension"
        )
        self.assertLess(defer.lineno, reload_call.lineno)
        rendered = ast.unparse(method)
        self.assertIn("interaction.followup.send", rendered)


if __name__ == "__main__":
    unittest.main()
