import unittest
from types import SimpleNamespace

from museum.ui_policy import (
    claim_view_interaction,
    accessible_button_label,
    defer_interaction,
    interaction_is_done,
    disable_view,
    plan_action_rows,
    release_view_interaction,
    resolve_phone_mode,
    single_flight_view_callback,
    single_flight_callback,
)
from museum.phone_mode import is_phone_mode, set_phone_mode


class UiPolicyTests(unittest.TestCase):
    def test_phone_mode_is_explicit_and_string_false_is_false(self):
        self.assertTrue(is_phone_mode({"phone_mode": True}))
        self.assertFalse(is_phone_mode({"phone_mode": "false"}))
        self.assertTrue(is_phone_mode({"phone_mode": "ON"}))
        record = {}
        self.assertFalse(set_phone_mode(record, "false"))
        self.assertTrue(record["phone_mode_choice_v1"])
        self.assertTrue(resolve_phone_mode(player={"phone_mode": True}))
        self.assertTrue(resolve_phone_mode(player={"phone_mode": "on"}))
        self.assertFalse(resolve_phone_mode(player={"phone_mode": "false"}))
        self.assertFalse(resolve_phone_mode(player={}))
        self.assertFalse(resolve_phone_mode())

    def test_action_rows_fit_discord_limits_in_both_modes(self):
        actions = list(range(31))
        for phone_mode, row_capacity in ((True, 1), (False, 4)):
            pages = plan_action_rows(actions, phone_mode=phone_mode)
            self.assertEqual([item for page in pages for row in page for item in row], actions)
            for page in pages:
                self.assertLessEqual(len(page), 5)
                for row in page:
                    self.assertLessEqual(len(row), row_capacity)

    def test_invalid_row_count_is_rejected(self):
        for count in (0, 6):
            with self.assertRaises(ValueError):
                plan_action_rows([], phone_mode=False, max_rows=count)

    def test_view_callback_is_single_flight(self):
        view = SimpleNamespace()
        self.assertTrue(claim_view_interaction(view))
        self.assertFalse(claim_view_interaction(view))
        release_view_interaction(view)
        self.assertTrue(claim_view_interaction(view))

    def test_single_flight_decorator_rejects_overlapping_callbacks_and_releases(self):
        import asyncio

        class Response:
            def __init__(self):
                self.messages = []
                self.done = False

            def is_done(self):
                return self.done

            async def send_message(self, content, **kwargs):
                self.messages.append((content, kwargs))
                self.done = True

        class View:
            def __init__(self):
                self.started = asyncio.Event()
                self.finish = asyncio.Event()
                self.calls = 0

            @single_flight_view_callback
            async def mutate(self, interaction):
                self.calls += 1
                self.started.set()
                await self.finish.wait()
                return "committed"

        async def run():
            view = View()
            view.language = "vi"
            first = SimpleNamespace(response=Response())
            second = SimpleNamespace(response=Response())
            task = asyncio.create_task(view.mutate(first))
            await view.started.wait()
            self.assertIsNone(await view.mutate(second))
            self.assertEqual(view.calls, 1)
            self.assertEqual(len(second.response.messages), 1)
            self.assertEqual(
                second.response.messages[0][0],
                "Thao tác này đang được xử lý. Vui lòng chờ.",
            )
            view.finish.set()
            self.assertEqual(await task, "committed")
            self.assertFalse(getattr(view, "_astrix_interaction_processing", False))
            view.finish.clear()
            view.started.clear()
            retry = asyncio.create_task(view.mutate(first))
            await view.started.wait()
            view.finish.set()
            self.assertEqual(await retry, "committed")
            self.assertEqual(view.calls, 2)

        asyncio.run(run())

    def test_single_flight_releases_claim_after_callback_exception(self):
        import asyncio

        class View:
            @single_flight_view_callback
            async def mutate(self, interaction):
                raise RuntimeError("storage failure")

        async def run():
            view = View()
            with self.assertRaisesRegex(RuntimeError, "storage failure"):
                await view.mutate(SimpleNamespace(response=object()))
            self.assertFalse(getattr(view, "_astrix_interaction_processing", False))

            # A failed operation must not leave the view permanently locked.
            calls = {"count": 0}

            async def retry(self, interaction):
                calls["count"] += 1
                return "retry-ok"

            view.mutate = single_flight_view_callback(retry).__get__(view, View)
            self.assertEqual(await view.mutate(SimpleNamespace(response=object())), "retry-ok")
            self.assertEqual(calls["count"], 1)

        asyncio.run(run())

    def test_disable_view_disables_all_interactive_children(self):
        view = SimpleNamespace(children=[
            SimpleNamespace(disabled=False),
            SimpleNamespace(disabled=True),
            SimpleNamespace(label="label only"),
        ])
        self.assertEqual(disable_view(view), 1)
        self.assertTrue(view.children[0].disabled)
        self.assertTrue(view.children[1].disabled)

    def test_disable_view_walks_nested_layout_children(self):
        nested = SimpleNamespace(disabled=False)
        view = SimpleNamespace(
            children=[],
            walk_children=lambda: iter([nested]),
        )
        self.assertEqual(disable_view(view), 1)
        self.assertTrue(nested.disabled)

    def test_interaction_is_done_tolerates_missing_or_broken_response_checker(self):
        self.assertFalse(interaction_is_done(SimpleNamespace(response=object())))
        self.assertFalse(interaction_is_done(SimpleNamespace(response=None)))
        self.assertFalse(interaction_is_done(SimpleNamespace()))
        broken = SimpleNamespace(is_done=lambda: (_ for _ in ()).throw(RuntimeError("mock")))
        self.assertFalse(interaction_is_done(SimpleNamespace(response=broken)))
        completed = SimpleNamespace(is_done=lambda: True)
        self.assertTrue(interaction_is_done(SimpleNamespace(response=completed)))

    def test_defer_acknowledges_once(self):
        class Response:
            def __init__(self):
                self.done = False
                self.calls = []

            def is_done(self):
                return self.done

            async def defer(self, **kwargs):
                self.calls.append(kwargs)
                self.done = True

        async def run():
            response = Response()
            interaction = SimpleNamespace(response=response)
            self.assertTrue(await defer_interaction(interaction))
            self.assertFalse(await defer_interaction(interaction))
            self.assertEqual(len(response.calls), 1)
            self.assertEqual(response.calls[0], {})

            private_response = Response()
            private_interaction = SimpleNamespace(response=private_response)
            self.assertTrue(await defer_interaction(
                private_interaction, ephemeral=True, thinking=True
            ))
            self.assertEqual(
                private_response.calls[0],
                {"ephemeral": True, "thinking": True},
            )

        import asyncio
        asyncio.run(run())


    def test_defer_survives_broken_acknowledgement_checker(self):
        import asyncio

        class Response:
            def __init__(self):
                self.calls = []

            def is_done(self):
                raise RuntimeError("mock response checker failed")

            async def defer(self, **kwargs):
                self.calls.append(kwargs)

        async def run():
            response = Response()
            interaction = SimpleNamespace(response=response)
            self.assertTrue(await defer_interaction(interaction, thinking=True))
            self.assertEqual(response.calls, [{"ephemeral": False, "thinking": True}])

        asyncio.run(run())


    def test_single_flight_guard_serializes_dynamic_component_callbacks(self):
        import asyncio

        class Response:
            def __init__(self):
                self.messages = []
                self.done = False

            def is_done(self):
                return self.done

            async def send_message(self, content, **kwargs):
                self.messages.append((content, kwargs))
                self.done = True

        class View:
            language = "vi"

        async def run():
            view = View()
            started = asyncio.Event()
            finish = asyncio.Event()
            calls = {"count": 0}

            async def callback(interaction):
                calls["count"] += 1
                started.set()
                await finish.wait()
                return "saved"

            guarded = single_flight_callback(view, callback)
            first = SimpleNamespace(response=Response())
            second = SimpleNamespace(response=Response())
            task = asyncio.create_task(guarded(first))
            await started.wait()

            self.assertIsNone(await guarded(second))
            self.assertEqual(calls["count"], 1)
            self.assertEqual(len(second.response.messages), 1)
            self.assertEqual(
                second.response.messages[0][0],
                "Thao tác này đang được xử lý. Vui lòng chờ.",
            )

            finish.set()
            self.assertEqual(await task, "saved")
            self.assertFalse(getattr(view, "_astrix_interaction_processing", False))

            async def failing_callback(interaction):
                raise RuntimeError("save failed")

            with self.assertRaisesRegex(RuntimeError, "save failed"):
                await single_flight_callback(view, failing_callback)(first)
            self.assertFalse(getattr(view, "_astrix_interaction_processing", False))

        asyncio.run(run())


class AccessibleButtonNameTests(unittest.TestCase):
    def test_known_icon_only_navigation_buttons_get_semantic_names(self):
        cases = [
            ("◀️", "Previous"), ("▶️", "Next"), ("🔎", "Search"),
            ("✖️", "Clear"), ("🔙", "Back"), ("🏠", "Home"),
            ("🔄", "Refresh"), ("📖", "Details"),
        ]
        for emoji, expected in cases:
            with self.subTest(emoji=emoji):
                button = SimpleNamespace(label=None, emoji=emoji, custom_id=None)
                self.assertEqual(accessible_button_label(button), expected)

    def test_arrow_only_visible_labels_become_semantic_names(self):
        cases = [("◀", "Previous"), ("▶", "Next"), ("←", "Back"), ("→", "Next"), ("✕", "Clear")]
        for label, expected in cases:
            with self.subTest(label=label):
                button = SimpleNamespace(label=label, emoji=None, custom_id=None)
                self.assertEqual(accessible_button_label(button), expected)

    def test_semantic_custom_id_takes_precedence_over_unknown_emoji(self):
        button = SimpleNamespace(label=None, emoji="🌀", custom_id="astrix_previous_page")
        self.assertEqual(accessible_button_label(button), "Previous")

    def test_existing_labels_and_unknown_icons_are_preserved(self):
        named = SimpleNamespace(label="Open archive", emoji="🔎", custom_id="search")
        unknown = SimpleNamespace(label=None, emoji="🌌", custom_id=None)
        self.assertIsNone(accessible_button_label(named))
        self.assertIsNone(accessible_button_label(unknown))


class AccessibleButtonLocalizationTests(unittest.TestCase):
    def test_icon_only_button_gets_localized_name_on_first_render(self):
        import discord
        from museum.i18n import localize_view, ui_text

        view = discord.ui.View()
        button = discord.ui.Button(emoji="🔎")
        view.add_item(button)
        localize_view(view, "vi")
        self.assertEqual(button.label, ui_text("vi", "Search"))


if __name__ == "__main__":
    unittest.main()
