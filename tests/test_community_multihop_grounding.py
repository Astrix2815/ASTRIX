import unittest
from unittest.mock import patch
from types import SimpleNamespace
from museum.community import LocalContextAssistant

def message(text):
    return SimpleNamespace(
        content=text, guild=SimpleNamespace(id=501),
        channel=SimpleNamespace(id=502, name="general", parent_id=None),
        author=SimpleNamespace(id=503),
    )

class MultiHopGroundingTests(unittest.TestCase):
    def test_compound_question_retrieves_each_subquestion(self):
        assistant = LocalContextAssistant()
        with patch("museum.community.community_retrieval.retrieve_repository_context") as retrieve, patch(
            "museum.community.community_knowledge.retrieve_game_knowledge"
        ) as knowledge:
            knowledge.return_value = SimpleNamespace(text=None)
            retrieve.side_effect = [
                "EVIDENCE: cost is 1,800 Coins",
                "EVIDENCE: full unlock chance is 45%",
            ]
            result = assistant.model_grounding(message(
                "What does the Astral Geode cost and what is its full unlock chance?"
            ), "en", "en")
        self.assertIn("1,800 Coins", result)
        self.assertIn("45%", result)
        self.assertEqual(retrieve.call_count, 2)

if __name__ == "__main__":
    unittest.main()
