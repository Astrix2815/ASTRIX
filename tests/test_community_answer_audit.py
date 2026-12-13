from museum.community_answer_audit import audit_generated_answer


def test_factual_question_without_evidence_is_high_risk():
    result = audit_generated_answer(
        "How many pulls guarantee the character?",
        "You are guaranteed the character after 90 pulls.",
        None,
    )
    assert result["risk_level"] == "high"
    assert result["verification_status"] == "no_evidence"
    assert result["risk_score"] >= 65
    assert result["hard_claims"]


def test_unsupported_numeric_claim_is_flagged_against_evidence():
    result = audit_generated_answer(
        "How many coins do I get?",
        "You receive 5000 Coins.",
        "Players can receive 2500 Coins from this reward.",
    )
    assert result["risk_level"] == "high"
    assert result["verification_status"] == "unsupported_claims"


def test_grounded_hard_claim_passes_limited_check():
    result = audit_generated_answer(
        "How many fragments are needed?",
        "You need 3 fragments.",
        "A full unlock requires 3 fragments.",
    )
    assert result["verification_status"] == "passed"
    assert result["risk_level"] == "low"


def test_casual_chat_is_not_misclassified_as_factual():
    result = audit_generated_answer(
        "That was a great pull!",
        "Haha, congrats! That's exciting.",
        None,
    )
    assert result["verification_status"] == "not_applicable"
    assert result["risk_level"] == "low"


def test_absolute_claims_raise_review_signal():
    result = audit_generated_answer(
        "Is this always guaranteed?",
        "This is always guaranteed.",
        "This reward is usually available.",
    )
    assert result["risk_score"] >= 65
    assert result["risk_level"] == "high"
