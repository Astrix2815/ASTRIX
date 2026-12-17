import unittest
from types import SimpleNamespace

from museum.ui_policy import single_flight_view_callback
from museum.views import _localized_interaction_send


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


class InteractionAcknowledgementRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def test_localized_send_uses_followup_after_defer(self):
        response = _Response(done=True)
        followup = _Followup()
        interaction = SimpleNamespace(response=response, followup=followup)

        await _localized_interaction_send(
            interaction, "vi", "This action is already being processed.",
            ephemeral=True,
        )

        self.assertEqual(response.messages, [])
        self.assertEqual(len(followup.messages), 1)
        self.assertEqual(
            followup.messages[0][0],
            "Thao tác này đang được xử lý. Vui lòng chờ.",
        )
        self.assertTrue(followup.messages[0][1]["ephemeral"])

    async def test_localized_send_uses_initial_response_before_ack(self):
        response = _Response(done=False)
        followup = _Followup()
        interaction = SimpleNamespace(response=response, followup=followup)

        await _localized_interaction_send(
            interaction, "en", "Please try again.", ephemeral=True,
        )

        self.assertEqual(len(response.messages), 1)
        self.assertEqual(response.messages[0][0], "Please try again.")
        self.assertEqual(followup.messages, [])

    async def test_duplicate_click_after_defer_gets_private_followup(self):
        class View:
            def __init__(self):
                self._astrix_interaction_processing = True
                self.calls = 0

            @single_flight_view_callback
            async def mutate(self, interaction):
                self.calls += 1

        response = _Response(done=True)
        followup = _Followup()
        interaction = SimpleNamespace(response=response, followup=followup)
        view = View()

        result = await view.mutate(interaction)

        self.assertIsNone(result)
        self.assertEqual(view.calls, 0)
        self.assertEqual(response.messages, [])
        self.assertEqual(len(followup.messages), 1)
        self.assertTrue(followup.messages[0][1]["ephemeral"])
        self.assertIn("already being processed", followup.messages[0][0])


if __name__ == "__main__":
    unittest.main()
