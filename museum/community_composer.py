"""Deterministic, multilingual response composition for ASTRIX."""
from __future__ import annotations

_CLARIFICATIONS = {
 "en":"I don't have a verified answer for that yet. Could you name the game, command, item, character or feature? I'll avoid guessing.",
 "vi":"Mình chưa có câu trả lời đã xác minh cho câu hỏi này. Bạn cho mình biết game, lệnh, vật phẩm, nhân vật hoặc tính năng cụ thể nhé; mình sẽ tránh đoán sai.",
 "ja":"この質問について、まだ確認済みの回答がありません。ゲーム、コマンド、アイテム、キャラクター、機能を具体的に教えてください。推測は避けます。",
 "zh-CN":"这个问题目前没有经过验证的答案。请具体说明游戏、命令、物品、角色或功能，我会避免猜测。",
 "ko":"이 질문에 대해 아직 검증된 답변이 없습니다. 게임, 명령어, 아이템, 캐릭터 또는 기능을 구체적으로 알려주세요. 추측하지 않겠습니다.",
 "hi":"इस प्रश्न का सत्यापित उत्तर अभी उपलब्ध नहीं है। कृपया गेम, कमांड, आइटम, किरदार या सुविधा स्पष्ट करें। मैं अनुमान नहीं लगाऊँगा。",
 "es":"Todavía no tengo una respuesta verificada. Indica el juego, comando, objeto, personaje o función concreta; evitaré inventar datos.",
 "fr":"Je n'ai pas encore de réponse vérifiée. Précise le jeu, la commande, l'objet, le personnage ou la fonction ; je préfère ne pas deviner.",
 "de":"Dazu habe ich noch keine verifizierte Antwort. Nenne bitte das Spiel, den Befehl, den Gegenstand, den Charakter oder die Funktion; ich werde nichts erfinden.",
}
_SUPPORTED=frozenset(_CLARIFICATIONS)

def compose_response(answer: str | None, language: str="en", *, status: str="verified", max_chars: int=1850) -> str:
    """Clean Discord-safe output without rewriting verified factual content."""
    lang=str(language or "en")
    if lang not in _SUPPORTED: lang="en"
    if status=="unsupported" or status not in {"verified","live_unavailable","clarification","social"}:
        answer=_CLARIFICATIONS[lang]
    text="".join(c for c in str(answer or "") if c in "\n\t" or (ord(c)>=32 and ord(c)!=127))
    text=text.replace("\r\n","\n").replace("\r","\n")
    lines=[]; blanks=0; previous=None
    for line in text.split("\n"):
        line=line.rstrip()
        if not line:
            if lines and blanks==0: lines.append("")
            blanks+=1; previous=None; continue
        blanks=0
        if line==previous: continue
        lines.append(line); previous=line
    text="\n".join(lines).strip()
    if not text: text=_CLARIFICATIONS[lang]
    try: limit=max(1,min(1900,int(max_chars)))
    except (TypeError,ValueError,OverflowError): limit=1850
    if len(text)<=limit: return text
    prefix=text[:max(1,limit-1)]
    boundary=max(prefix.rfind("\n\n"),prefix.rfind("\n"),prefix.rfind(". "),prefix.rfind("。"),prefix.rfind("! "),prefix.rfind("? "))
    prefix=prefix[:boundary].rstrip() if boundary>=int(limit*0.55) else prefix.rstrip()
    return prefix+"…"
