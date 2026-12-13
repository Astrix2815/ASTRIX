"""Auditable reasoning helpers over authoritative ASTRIX configuration."""
from __future__ import annotations
import re
from museum.config import GEODE_STONES

_COMPOUND_CONNECTORS = (
    "and", "also", "plus", "as well as", "y", "e", "también", "tambien",
    "et", "aussi", "und", "sowie", "außerdem", "ausserdem",
    "và", "va", "còn", "con", "ngoài ra",
    "そして", "それに", "また", "和", "以及", "还有", "還有",
    "그리고", "또", "및", "और", "साथ ही",
)

def split_compound_question(text: str, *, max_parts: int = 3) -> list[str]:
    """Split a compound request for independent, separately grounded retrieval."""
    raw = str(text or "").strip()
    if not raw:
        return []
    connectors = "|".join(re.escape(x) for x in sorted(_COMPOUND_CONNECTORS, key=len, reverse=True))
    pieces = [p.strip(" ,，、。！？!?;；") for p in re.split(
        rf"(?<=[?!.;。！？；])\s*|\s+(?:{connectors})\s+",
        raw, flags=re.IGNORECASE,
    ) if p.strip(" ,，、。！？!?;；")]
    return pieces if 1 < len(pieces) <= max(1, int(max_parts)) else [raw]

def compare_geodes(language: str = "en") -> str | None:
    """Compare configured Geodes without treating chance ratios as expected value."""
    rows = []
    for key, stone in GEODE_STONES.items():
        try:
            chance, cost = float(stone["full_item_chance"]), int(stone["cost"])
            fragments, tier, name = int(stone["bonus_fragments"]), str(stone["min_tier"]), str(stone["name"])
        except (KeyError, TypeError, ValueError):
            return None
        if not 0 < chance <= 1 or cost <= 0:
            return None
        rows.append({"key":key,"name":name,"cost":cost,"tier":tier,
                     "chance_percent":chance*100,"fragments":fragments,
                     "event_only":bool(stone.get("event_only")),
                     "cost_per_point":cost/(chance*100)})
    if len(rows) < 2:
        return None
    templates = {
      "en":("**Geode comparison — ASTRIX configuration**","• **{name}** — {cost:,} Coins · guaranteed {tier}+ · {chance_percent:.0f}% full unlock · +{fragments} fragments on failure{event} · {cost_per_point:,.1f} Coins/%","Cost per 1 percentage point of full-unlock chance: **{ratio:,.1f} Coins**.","This is a cost/chance ratio, not expected value or proof that one option is universally best. Each Geode has a different guaranteed rarity floor and fragment outcome.","Source: museum.config.GEODE_STONES."," · event-only"),
      "vi":("**So sánh Geode theo cấu hình ASTRIX**","• **{name}** — {cost:,} Coins · bảo đảm {tier}+ · {chance_percent:.0f}% mở nguyên món · trượt nhận +{fragments} mảnh{event} · {cost_per_point:,.1f} Coins/%","Chi phí trên mỗi 1 điểm phần trăm cơ hội mở nguyên món: **{ratio:,.1f} Coins**.","Đây chỉ là tỷ lệ chi phí/cơ hội, không phải giá trị kỳ vọng hay kết luận món nào lời nhất. Mỗi Geode có mức phẩm bảo đảm và phần thưởng mảnh khác nhau.","Nguồn: museum.config.GEODE_STONES."," · chỉ có trong event"),
      "ja":("**Geode比較 — ASTRIX設定値**","• **{name}** — {cost:,} Coins · {tier}+保証 · 完全解放率 {chance_percent:.0f}% · 失敗時 +{fragments}フラグメント{event} · {cost_per_point:,.1f} Coins/%","完全解放率1ポイントあたりのコスト: **{ratio:,.1f} Coins**。","これはコストと確率の比率であり、期待値や絶対的な最適解を示すものではありません。保証レア度と失敗時の報酬はGeodeごとに異なります。","出典: museum.config.GEODE_STONES。"," · イベント限定"),
      "zh-CN":("**Geode 对比 — ASTRIX 配置数据**","• **{name}** — {cost:,} Coins · 保底 {tier}+ · 完整解锁概率 {chance_percent:.0f}% · 未完整解锁时获得 +{fragments} 碎片{event} · {cost_per_point:,.1f} Coins/%","每 1 个百分点完整解锁概率对应的成本：**{ratio:,.1f} Coins**。","这只是成本与概率的比值，不代表期望收益，也不能证明某一种选择在所有情况下都最好。不同 Geode 的保底稀有度和失败奖励不同。","数据来源：museum.config.GEODE_STONES。"," · 限时活动"),
      "ko":("**Geode 비교 — ASTRIX 설정 데이터**","• **{name}** — {cost:,} Coins · {tier}+ 보장 · 완전 해제 확률 {chance_percent:.0f}% · 실패 시 조각 +{fragments}{event} · {cost_per_point:,.1f} Coins/%","완전 해제 확률 1%p당 비용: **{ratio:,.1f} Coins**.","이는 비용과 확률의 비율일 뿐 기대값이나 언제나 가장 좋은 선택을 뜻하지 않습니다. Geode마다 보장 등급과 실패 보상이 다릅니다.","출처: museum.config.GEODE_STONES."," · 이벤트 한정"),
      "hi":("**Geode तुलना — ASTRIX कॉन्फ़िगरेशन**","• **{name}** — {cost:,} Coins · {tier}+ की गारंटी · पूरा अनलॉक होने की संभावना {chance_percent:.0f}% · असफल होने पर +{fragments} fragments{event} · {cost_per_point:,.1f} Coins/%","पूरे अनलॉक की संभावना के प्रत्येक 1 प्रतिशत अंक की लागत: **{ratio:,.1f} Coins**।","यह केवल लागत और संभावना का अनुपात है, expected value या हर स्थिति में सबसे अच्छे विकल्प का प्रमाण नहीं। हर Geode की गारंटीकृत rarity और असफलता पर मिलने वाले fragments अलग हैं।","स्रोत: museum.config.GEODE_STONES।"," · केवल इवेंट में"),
      "es":("**Comparación de Geodes — configuración de ASTRIX**","• **{name}** — {cost:,} Coins · mínimo garantizado {tier}+ · {chance_percent:.0f}% de desbloqueo completo · +{fragments} fragmentos si falla{event} · {cost_per_point:,.1f} Coins/%","Coste por cada punto porcentual de probabilidad de desbloqueo completo: **{ratio:,.1f} Coins**.","Es una relación entre coste y probabilidad, no un valor esperado ni una prueba de que una opción sea siempre mejor. Cada Geode tiene una rareza mínima y una recompensa de fragmentos distintas.","Fuente: museum.config.GEODE_STONES."," · exclusivo de evento"),
      "fr":("**Comparaison des Geodes — configuration ASTRIX**","• **{name}** — {cost:,} Coins · rareté minimale garantie : {tier}+ · {chance_percent:.0f}% de déblocage complet · +{fragments} fragments en cas d'échec{event} · {cost_per_point:,.1f} Coins/%","Coût par point de pourcentage de chance de déblocage complet : **{ratio:,.1f} Coins**.","Il s'agit d'un ratio coût/probabilité, pas d'une valeur espérée ni de la preuve qu'une option est toujours meilleure. Chaque Geode a un seuil de rareté garanti et une récompense d'échec différents.","Source : museum.config.GEODE_STONES."," · exclusif à un événement"),
      "de":("**Geode-Vergleich — ASTRIX-Konfiguration**","• **{name}** — {cost:,} Coins · garantiert {tier}+ · {chance_percent:.0f}% vollständige Freischaltung · +{fragments} Fragmente bei Fehlschlag{event} · {cost_per_point:,.1f} Coins/%","Kosten pro Prozentpunkt Chance auf vollständige Freischaltung: **{ratio:,.1f} Coins**.","Dies ist ein Kosten-/Chancenverhältnis, kein Erwartungswert und kein Beweis dafür, dass eine Option immer am besten ist. Garantierte Seltenheitsstufe und Fragmentbelohnung unterscheiden sich je Geode.","Quelle: museum.config.GEODE_STONES."," · nur im Event"),
    }
    title,row_template,ratio_template,note,source,event_label=templates.get(str(language or "en").strip(),templates["en"])
    lines=[title]
    for row in rows:
        lines.append(row_template.format(**row,event=event_label if row["event_only"] else ""))
    lines.extend((note,source))
    return "\n".join(lines)


# Dialogue control-flow helpers. These are deliberately separate from factual NLU.
_PENDING_QUESTIONS = (
    (("game", "character"), (
        "which game and character", "what game and character",
        "which character and game", "what character and game",
        "which character and which game", "which game and which character",
        "game nào và nhân vật nào", "game va nhan vat nao",
        "nhân vật nào và thuộc game nào", "nhan vat nao va thuoc game nao",
        "どのゲーム", "哪个游戏", "어떤 게임", "कौन सा गेम",
        "qué juego", "quel jeu", "welches spiel",
    )),
    (("game",), (
        "which game", "what game", "game nào", "thuộc game nào",
        "どのゲーム", "哪个游戏", "어떤 게임", "कौन सा गेम",
        "qué juego", "quel jeu", "welches spiel",
    )),
    (("character",), (
        "which character", "what character", "which one", "who do you mean",
        "nhân vật nào", "nhan vat nao", "bạn muốn nói đến ai",
        "どのキャラクター", "哪个角色", "哪位角色", "어떤 캐릭터",
        "कौन सा किरदार", "qué personaje", "quel personnage", "welche figur",
    )),
    (("aspect",), (
        "which aspect", "what aspect", "what would you like to know about",
        "muốn tìm hiểu phần nào", "muốn bàn về phần nào",
        "どの点", "哪方面", "어떤 부분", "किस पहलू",
        "qué aspecto", "quel aspect", "welcher aspekt",
    )),
    (("detail",), (
        "which part", "what part", "which point", "what point",
        "ý nào", "phần nào", "điểm nào", "どの部分", "哪一点",
        "어떤 부분", "कौन सा हिस्सा", "qué parte", "quel point",
        "welcher punkt",
    )),
)

_RETURN_CUES = (
    "back to", "go back to", "return to", "let's go back", "lets go back",
    "quay lại", "trở lại", "nói tiếp chuyện", "quay về chủ đề",
    "volvamos a", "retomemos", "revenons à", "zurück zu",
    "話を戻", "さっきの話に戻", "回到", "接着刚才",
    "다시 돌아가", "아까 이야기로 돌아", "वापस उसी", "फिर से उसी",
)


def pending_slots_from_assistant(text: str) -> tuple[str, ...]:
    """Extract only explicit missing-information slots from an assistant question."""
    value = re.sub(r"\\s+", " ", str(text or "").casefold()).strip()
    if not value or not value.endswith(("?", "？")):
        return ()
    for slots, phrases in _PENDING_QUESTIONS:
        if any(phrase in value for phrase in phrases):
            return slots
    return ()


def remaining_pending_slots(
    slots,
    *,
    explicit_game: bool = False,
    character: str | None = None,
    item: str | None = None,
    intents=(),
) -> tuple[str, ...]:
    """Resolve only the slots supported by explicit evidence in this turn."""
    filled = set()
    if explicit_game:
        filled.add("game")
    if character or item:
        filled.add("character")
    intent_set = set(intents or ())
    if intent_set.intersection({"design", "personality", "story", "gameplay", "voice", "build"}):
        filled.add("aspect")
    if intent_set - {"social_greet", "social_thanks", "social_bye"}:
        filled.add("detail")
    return tuple(slot for slot in (slots or ()) if slot not in filled)


def is_return_to_topic(text: str) -> bool:
    value = re.sub(r"\\s+", " ", str(text or "").casefold()).strip()
    return any(cue in value for cue in _RETURN_CUES)


def return_target(text: str) -> str | None:
    """Extract a named subject after a return cue; generic cues return None."""
    value = str(text or "").strip()
    patterns = (
        r"(?:back to|go back to|return to)\\s+(.+?)[?.! ]*$",
        r"(?:quay lại|trở lại|quay về chủ đề)\\s+(.+?)[?.! ]*$",
        r"(?:volvamos a|retomemos|revenons à|zurück zu)\\s+(.+?)[?.! ]*$",
        r"(?:回到|接着刚才的?)\\s*(.+?)[。！？? ]*$",
        r"(?:다시 돌아가|아까 이야기로 돌아)\\s*(.+?)[.!? ]*$",
    )
    for pattern in patterns:
        match = re.search(pattern, value, flags=re.IGNORECASE)
        if match:
            target = match.group(1).strip(" \\"'「」『』")
            return target[:80] or None
    return None
