"""Deterministic quality benchmark for ASTRIX repository knowledge retrieval.

This benchmark has no model/provider dependency. It reports ranking metrics
against a versioned, human-curated golden set and explicit abstention cases.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from museum.community_retrieval import retrieve_repository_documents, retrieval_cache_stats


GOLDEN_CASES = (
    {"id": "geode-en", "query": "astral geode", "language": "en", "expected": "astrix:geode:astral"},
    {"id": "geode-vi", "query": "đá astral", "language": "vi", "expected": "astrix:geode:astral"},
    {"id": "geode-ja", "query": "アストラルジオード", "language": "ja", "expected": "astrix:geode:astral"},
    {"id": "geode-zh", "query": "星界晶石", "language": "zh-CN", "expected": "astrix:geode:astral"},
    {"id": "geode-ko", "query": "아스트랄 지오드", "language": "ko", "expected": "astrix:geode:astral"},
    {"id": "geode-hi", "query": "एस्ट्रल जियोड", "language": "hi", "expected": "astrix:geode:astral"},
    {"id": "geode-es", "query": "geoda astral", "language": "es", "expected": "astrix:geode:astral"},
    {"id": "geode-fr", "query": "géode astrale", "language": "fr", "expected": "astrix:geode:astral"},
    {"id": "geode-de", "query": "Astral-Geode", "language": "de", "expected": "astrix:geode:astral"},
    {"id": "geode-code-switch-vi-en", "query": "cho minh biet astral geode cost bao nhieu", "language": "en", "expected": "astrix:geode:astral"},
    {"id": "geode-code-switch-en-vi", "query": "how much la astral geode vay", "language": "vi", "expected": "astrix:geode:astral"},
    {"id": "geode-code-switch-es-en", "query": "cuanto cuesta astral geode rn", "language": "es", "expected": "astrix:geode:astral"},
    {"id": "geode-code-switch-ja-en", "query": "Astral Geode の price はいくら", "language": "ja", "expected": "astrix:geode:astral"},
    {"id": "shop-radar", "query": "What does the AFK Expedition Radar do?", "language": "en", "expected": "astrix:shop:afk_radar"},
    {"id": "pull-system", "query": "Explain the Supply Crate pity system", "language": "en", "expected": "astrix:pull-system"},
    {"id": "rarity", "query": "ASTRIX rarity tiers common epic mythic", "language": "en", "expected": "astrix:rarity-tiers"},
    {"id": "shards", "query": "Astral Shards excavation and Geode drop chance", "language": "en", "expected": "astrix:astral-shards"},
    {"id": "guide-hsr", "query": "Honkai Star Rail character build archive", "language": "en", "expected": "game-guide:hsr"},
    {"id": "guide-genshin", "query": "Genshin Impact weapon and artifact build guides", "language": "en", "expected": "game-guide:gi"},
    {"id": "guide-wuwa", "query": "Wuthering Waves weapon and Echo build archive", "language": "en", "expected": "game-guide:wuwа"},
    {"id": "guide-zzz", "query": "Zenless Zone Zero W-Engine and Drive Disc builds", "language": "en", "expected": "game-guide:zzz"},
    {"id": "guide-endfield", "query": "Arknights Endfield weapon and gear set builds", "language": "en", "expected": "game-guide:ae"},
)

ABSTENTION_CASES = (
    {"id": "personal-preference", "query": "What is my favorite color?", "language": "en"},
    {"id": "unknown-live-data", "query": "What is the live banner right now?", "language": "en"},
    {"id": "private-save", "query": "How many characters have I personally unlocked?", "language": "en"},
)


def _dcg(relevances: list[int]) -> float:
    import math
    return sum(value / math.log2(index + 2) for index, value in enumerate(relevances))


def evaluate(*, k: int = 5) -> dict:
    rows = []
    reciprocal_ranks = []
    hit_at_1 = 0
    hit_at_k = 0
    precision_at_k = []
    ndcg_at_k = []
    for case in GOLDEN_CASES:
        ranked = retrieve_repository_documents(
            case["query"], case["language"], limit=k
        )
        ids = [document.id for _, document in ranked]
        expected = case["expected"]
        rank = ids.index(expected) + 1 if expected in ids else None
        hit_at_1 += int(rank == 1)
        hit_at_k += int(rank is not None)
        reciprocal_ranks.append(1.0 / rank if rank else 0.0)
        precision_at_k.append((1.0 / k) if rank and rank <= k else 0.0)
        dcg = _dcg([int(document_id == expected) for document_id in ids])
        ideal = 1.0
        ndcg_at_k.append(dcg / ideal)
        rows.append({
            "id": case["id"], "language": case["language"],
            "expected": expected, "ranked_ids": ids, "rank": rank,
        })

    abstentions = []
    false_positive = 0
    for case in ABSTENTION_CASES:
        ranked = retrieve_repository_documents(case["query"], case["language"], limit=k)
        ids = [document.id for _, document in ranked]
        false_positive += int(bool(ids))
        abstentions.append({"id": case["id"], "returned_ids": ids, "abstained": not bool(ids)})

    total = len(GOLDEN_CASES)
    abstention_total = len(ABSTENTION_CASES)
    return {
        "benchmark": "ASTRIX repository retrieval golden set",
        "version": 1,
        "k": k,
        "cases": total,
        "metrics": {
            "hit_rate_at_1": round(hit_at_1 / total, 4),
            "recall_at_k": round(hit_at_k / total, 4),
            "mrr": round(sum(reciprocal_ranks) / total, 4),
            "precision_at_k": round(sum(precision_at_k) / total, 4),
            "ndcg_at_k": round(sum(ndcg_at_k) / total, 4),
            "abstention_accuracy": round((abstention_total - false_positive) / abstention_total, 4),
            "false_positive_abstentions": false_positive,
        },
        "retrieval_index_cache": retrieval_cache_stats(),
        "results": rows,
        "abstention_results": abstentions,
        "limitations": [
            "This evaluates retrieval ranking and abstention, not generated-answer faithfulness.",
            "Golden labels are a small curated baseline and must grow from real failure cases.",
            "No external model, network, player data or provider is used.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--json", dest="json_path")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be positive")
    report = evaluate(k=args.k)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.json_path:
        Path(args.json_path).write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    metrics = report["metrics"]
    return 0 if (
        metrics["recall_at_k"] >= 0.90
        and metrics["hit_rate_at_1"] >= 0.80
        and metrics["abstention_accuracy"] == 1.0
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
