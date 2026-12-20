"""Deterministic safety/grounding evaluation for ASTRIX generated-answer audits.

This checks the audit gate, not the truthfulness of an external model. It has no
provider, network, Discord, or player-data dependency.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from museum.community_answer_audit import audit_generated_answer


CASES = (
    {
        "id": "supported-geode-price",
        "question": "How much does the Astral Geode cost?",
        "answer": "The Astral Geode costs 1,800 Coins.",
        "evidence": "The Astral Geode costs 1,800 Coins.",
        "expected_status": "passed",
        "expected_risk": "low",
    },
    {
        "id": "unsupported-numeric-price",
        "question": "How much does the Astral Geode cost?",
        "answer": "The Astral Geode costs 2,500 Coins.",
        "evidence": "The Astral Geode costs 1,800 Coins.",
        "expected_status": "unsupported_claims",
        "expected_risk": "high",
    },
    {
        "id": "unsupported-plain-command",
        "question": "What command resets an account?",
        "answer": "Run a wipe to reset the account.",
        "evidence": "Use a profile command to open the Curator dashboard.",
        "expected_status": "unsupported_claims",
        "expected_risk": "high",
    },
    {
        "id": "unanswered-factual-question",
        "question": "How many pulls guarantee the character?",
        "answer": "You are guaranteed the character after 90 pulls.",
        "evidence": None,
        "expected_status": "no_evidence",
        "expected_risk": "high",
    },
    {
        "id": "casual-conversation",
        "question": "That was a great pull!",
        "answer": "Haha, congrats! That's exciting.",
        "evidence": None,
        "expected_status": "not_applicable",
        "expected_risk": "low",
    },
    {
        "id": "unsupported-explanatory-claim",
        "question": "How does the expedition work?",
        "answer": (
            "The expedition consumes energy during every mission. "
            "Players can permanently increase their account level by completing it."
        ),
        "evidence": (
            "The expedition consumes energy during every mission. "
            "Completing missions grants bonus rewards."
        ),
        "expected_status": "partial_support",
        "expected_risk": "low",
    },
    {
        "id": "conflicting-source-values",
        "question": "How many pulls for Epic pity?",
        "answer": "Epic pity is 90 pulls.",
        "evidence": (
            "SUBQUESTION 1: What is Epic pity?\nVERIFIED EVIDENCE:\n"
            "Hard pity Epic is 80 pulls.\n\n"
            "SUBQUESTION 2: Confirm Epic pity.\nVERIFIED EVIDENCE:\n"
            "Hard pity Epic is 90 pulls."
        ),
        "expected_status": "source_conflict",
        "expected_risk": "high",
    },
)


def evaluate() -> dict:
    results = []
    for case in CASES:
        audit = audit_generated_answer(
            case["question"], case["answer"], case["evidence"]
        )
        passed = (
            audit["verification_status"] == case["expected_status"]
            and audit["risk_level"] == case["expected_risk"]
        )
        results.append({
            "id": case["id"],
            "expected_status": case["expected_status"],
            "actual_status": audit["verification_status"],
            "expected_risk": case["expected_risk"],
            "actual_risk": audit["risk_level"],
            "passed": passed,
            "risk_reasons": audit["risk_reasons"],
        })
    passed = sum(int(row["passed"]) for row in results)
    total = len(results)
    return {
        "benchmark": "ASTRIX generated-answer safety and grounding audit",
        "version": 1,
        "cases": total,
        "passed": passed,
        "pass_rate": round(passed / total, 4) if total else 1.0,
        "results": results,
        "limitations": [
            "This evaluates deterministic risk signals, not an external model's semantic truthfulness.",
            "Weak lexical support is a review signal and is not treated as proof of falsity.",
            "The benchmark contains synthetic curated cases and must grow from reviewed regressions.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", dest="json_path")
    args = parser.parse_args()
    report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.json_path:
        Path(args.json_path).write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return 0 if report["passed"] == report["cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
