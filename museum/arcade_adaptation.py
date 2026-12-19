"""Deterministic, low-cost adaptation for ASTRAL ARCADE sessions.

Adaptation never changes an answer, evidence set, reward or scoring rule. It only
adds a small optional scaffold after a player needed retries/used hints, or an
optional verification lens after a short first-try streak.
"""
from __future__ import annotations

_ADAPTIVE_COPY = {
    "vi": {
        "support": "✦ HỖ TRỢ THÍCH ỨNG · Gợi ý trọng tâm: ",
        "stretch": "✦ THỬ THÁCH MỞ RỘNG · Tùy chọn: hãy kiểm chứng kết luận bằng một đường đi hoặc ràng buộc độc lập thứ hai. Không ảnh hưởng điểm số.",
    },
    "ja": {
        "support": "✦ 適応サポート · 注目点：",
        "stretch": "✦ 発展チャレンジ · 任意：別の経路または制約でも結論を独立して検証してください。スコアには影響しません。",
    },
    "zh-CN": {
        "support": "✦ 自适应辅助 · 重点提示：",
        "stretch": "✦ 进阶挑战 · 可选：尝试用第二条独立路径或约束验证结论，不影响得分。",
    },
    "hi": {
        "support": "✦ अनुकूल सहायता · मुख्य संकेत: ",
        "stretch": "✦ अतिरिक्त चुनौती · वैकल्पिक: दूसरे स्वतंत्र मार्ग या सीमा से निष्कर्ष की पुष्टि करें। इससे स्कोर प्रभावित नहीं होगा।",
    },
    "ko": {
        "support": "✦ 적응형 지원 · 핵심 단서: ",
        "stretch": "✦ 확장 도전 · 선택 사항: 두 번째 독립 경로 또는 제약으로 결론을 검증하세요. 점수에는 영향을 주지 않습니다.",
    },
    "es": {
        "support": "✦ APOYO ADAPTATIVO · Pista clave: ",
        "stretch": "✦ RETO EXTRA · Opcional: verifica la conclusión con una segunda ruta o restricción independiente. No afecta a la puntuación.",
    },
    "fr": {
        "support": "✦ AIDE ADAPTATIVE · Indice clé : ",
        "stretch": "✦ DÉFI SUPPLÉMENTAIRE · Facultatif : vérifiez la conclusion avec une seconde voie ou contrainte indépendante. Aucun effet sur le score.",
    },
    "de": {
        "support": "✦ ADAPTIVE HILFE · Kernhinweis: ",
        "stretch": "✦ ZUSATZCHALLENGE · Optional: Prüfe das Ergebnis mit einem zweiten unabhängigen Pfad oder einer weiteren Nebenbedingung. Ohne Einfluss auf die Wertung.",
    },
}


def adaptive_guidance_line(language: str | None, mode: str, observation_hint: str = "") -> str:
    """Return a localized, non-scoring cue for the current encounter."""
    locale = str(language or "en").strip().lower()
    locale = {"zh": "zh-CN", "zh-cn": "zh-CN"}.get(locale, locale)
    if mode not in {"support", "stretch"}:
        return ""
    copy = _ADAPTIVE_COPY.get(locale, {})
    if not copy:
        if mode == "support":
            return f"✦ ADAPTIVE SUPPORT · Focus: {observation_hint}"
        return "✦ OPTIONAL STRETCH · Verify the conclusion with a second independent route or constraint. No score impact."
    if mode == "support":
        return copy["support"] + str(observation_hint or "")
    return copy["stretch"]


def reasoning_profile_signature(encounter) -> str:
    """Compact cognitive-pattern identity used to avoid adjacent template repeats."""
    metadata = getattr(encounter, "metadata", {}) or {}
    archetype = str(metadata.get("reasoning_archetype") or "")
    variant = str(metadata.get("variant") or "")
    rules = tuple(sorted({str(item) for item in (metadata.get("rule_mix") or ()) if item}))
    primary = str(metadata.get("question_type") or "")
    doctrine = str(metadata.get("doctrine") or "")
    return "|".join((
        archetype or variant or str(getattr(encounter, "mechanic", "")),
        primary, ",".join(rules), doctrine,
    ))
