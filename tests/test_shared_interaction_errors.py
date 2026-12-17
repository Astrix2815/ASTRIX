import unittest

import discord
from types import SimpleNamespace

from museum.i18n import ui_text
from museum.interaction_ui import AstrixModal, AstrixView


class _Response:
    def __init__(self, done=False):
        self.done = done
        self.messages = []

    def is_done(self):
        return self.done

    async def send_message(self, content=None, **kwargs):
        self.messages.append((content, kwargs))
        self.done = True


class _Followup:
    def __init__(self):
        self.messages = []

    async def send(self, content=None, **kwargs):
        self.messages.append((content, kwargs))


class SharedInteractionErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_view_error_after_ack_uses_private_followup(self):
        view = AstrixView(timeout=30)
        view.language = "vi"
        response = _Response(done=True)
        followup = _Followup()
        interaction = SimpleNamespace(response=response, followup=followup)

        await view.on_error(interaction, RuntimeError("private details"), SimpleNamespace(custom_id="save"))

        expected = ui_text("vi", "Something went wrong.") + " " + ui_text("vi", "Please try again.")
        self.assertEqual(response.messages, [])
        self.assertEqual(len(followup.messages), 1)
        self.assertEqual(followup.messages[0][0], expected)
        self.assertTrue(followup.messages[0][1]["ephemeral"])


    async def test_view_timeout_disables_controls_and_edits_original_message(self):
        view = AstrixView(timeout=30)
        button = discord.ui.Button(label="Continue")
        view.add_item(button)

        class Message:
            def __init__(self):
                self.edited_view = None

            async def edit(self, *, view):
                self.edited_view = view

        message = Message()
        view.message = message

        await view.on_timeout()

        self.assertTrue(button.disabled)
        self.assertIs(message.edited_view, view)

    async def test_view_timeout_without_message_still_disables_controls(self):
        view = AstrixView(timeout=30)
        button = discord.ui.Button(label="Continue")
        view.add_item(button)

        await view.on_timeout()

        self.assertTrue(button.disabled)

    async def test_modal_error_before_ack_uses_private_initial_response(self):
        modal = AstrixModal(title="Test")
        modal.language = "en"
        response = _Response(done=False)
        followup = _Followup()
        interaction = SimpleNamespace(response=response, followup=followup)

        await modal.on_error(interaction, ValueError("private details"))

        self.assertEqual(len(response.messages), 1)
        self.assertEqual(
            response.messages[0][0],
            "Something went wrong. Please try again.",
        )
        self.assertTrue(response.messages[0][1]["ephemeral"])
        self.assertEqual(followup.messages, [])


if __name__ == "__main__":
    unittest.main()
