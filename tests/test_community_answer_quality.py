import pytest

from museum.community_answer_quality import AnswerQualityStore


def test_feedback_votes_and_owner_summary(tmp_path):
    store = AnswerQualityStore(str(tmp_path / "quality.sqlite3"))
    assert store.record_answer(10, 100, "How does pity work?", "Pity increases after each pull.")
    assert store.record_answer(10, 101, "How many Geodes?", "You get 99 Geodes.",
        {"risk_score": 80, "risk_level": "high", "verification_status": "no_evidence", "risk_reasons": ["No source evidence."]})
    assert store.vote(10, 100, "incorrect")
    assert store.vote(10, 101, "helpful")

    summary = store.summary()
    assert summary == {
        "available": True,
        "total": 2,
        "helpful": 1,
        "incorrect": 1,
        "incomplete": 0,
        "pending": 0,
    }
    flagged = store.list_flagged()
    assert len(flagged) == 2
    assert {item["response_id"] for item in flagged} == {100, 101}
    automatic = next(item for item in flagged if item["response_id"] == 101)
    assert automatic["risk_level"] == "high"
    flagged_incorrect = next(item for item in flagged if item["response_id"] == 100)
    assert flagged_incorrect["question"] == "How does pity work?"


def test_feedback_isolated_by_guild_and_resolvable(tmp_path):
    store = AnswerQualityStore(str(tmp_path / "quality.sqlite3"))
    store.record_answer(10, 200, "Question", "Answer")
    assert not store.vote(11, 200, "incorrect")
    assert store.vote(10, 200, "incomplete")
    assert store.summary(11)["total"] == 0
    assert store.resolve(10, 200)
    store.record_answer(10, 201, "How many days?", "Always 7 days.",
        {"risk_score": 75, "risk_level": "high", "verification_status": "no_evidence"})
    assert store.resolve(10, 201)
    assert store.list_flagged(guild_id=10) == []


def test_invalid_votes_are_rejected(tmp_path):
    store = AnswerQualityStore(str(tmp_path / "quality.sqlite3"))
    store.record_answer(10, 300, "Question", "Answer")
    assert not store.vote(10, 300, "maybe")
    assert store.summary(10)["pending"] == 1


def test_unconfigured_storage_is_safe():
    store = AnswerQualityStore("")
    assert not store.available
    assert store.summary()["available"] is False
    assert store.list_flagged() == []
