"""Runtime command documentation retrieval for ASTRIX's offline assistant."""
from __future__ import annotations
import re
from collections.abc import Iterable, Mapping

_SUPPORTED=("en","vi","ja","zh-CN","ko","hi","es","fr","de")
_COMMAND_MARKERS={
 "en":("command","commands","how do i use","how to use","usage","syntax","which command","run the command"),
 "vi":("lệnh","cách dùng","cách sử dụng","dùng lệnh","cú pháp","chạy lệnh"),
 "ja":("コマンド","使い方","実行方法","構文"),
 "zh-CN":("命令","指令","怎么用","用法","语法"),
 "ko":("명령어","사용법","어떻게 사용","실행 방법","문법"),
 "hi":("कमांड","आदेश","कैसे चलाएं","उपयोग","सिंटैक्स"),
 "es":("comando","comandos","cómo usar","como usar","sintaxis","uso"),
 "fr":("commande","commandes","comment utiliser","syntaxe","utilisation"),
 "de":("befehl","befehle","wie benutze","verwenden","syntax","nutzung"),
}
_LABELS={
 "en":("Command","Usage","Details","Other matches"),"vi":("Lệnh","Cú pháp","Mô tả","Lệnh liên quan"),
 "ja":("コマンド","使い方","説明","関連コマンド"),"zh-CN":("命令","用法","说明","相关命令"),
 "ko":("명령어","사용법","설명","관련 명령어"),"hi":("कमांड","उपयोग","विवरण","संबंधित कमांड"),
 "es":("Comando","Uso","Detalles","Comandos relacionados"),"fr":("Commande","Utilisation","Détails","Commandes associées"),
 "de":("Befehl","Verwendung","Details","Ähnliche Befehle"),
}

def build_command_catalog(bot) -> tuple[dict[str,str],...]:
    """Snapshot public command metadata from a discord.py Bot."""
    if bot is None or not callable(getattr(bot,"walk_commands",None)): return ()
    rows=[]; seen=set()
    try:
        for command in bot.walk_commands():
            if bool(getattr(command,"hidden",False)): continue
            parent=getattr(command,"parent",None); hidden_parent=False
            while parent is not None:
                if bool(getattr(parent,"hidden",False)): hidden_parent=True; break
                parent=getattr(parent,"parent",None)
            if hidden_parent: continue
            name=str(getattr(command,"qualified_name","") or "").strip().casefold()
            if not name or name in seen: continue
            seen.add(name)
            aliases=tuple(str(x).strip().casefold() for x in (getattr(command,"aliases",()) or ()) if str(x).strip())
            description=str(getattr(command,"help",None) or getattr(command,"brief",None) or "").strip()
            if not description:
                description=str(getattr(getattr(command,"callback",None),"__doc__","") or "").strip()
            rows.append({"name":name,"aliases":" ".join(aliases),
                         "signature":str(getattr(command,"signature","") or "").strip(),
                         "description":re.sub(r"\s+"," ",description)[:500],
                         "category":str(getattr(command,"cog_name","") or "").strip()})
    except (AttributeError,TypeError,RuntimeError): return ()
    return tuple(rows)

def _command_question(text: str, language: str) -> bool:
    value=str(text or "").casefold()
    if re.match(r"^\s*(?:<@!?\d+>\s*)?a\s+[a-z][a-z0-9_-]*",value): return True
    return any(marker in value for marker in _COMMAND_MARKERS.get(language,_COMMAND_MARKERS["en"]))

def answer_command_question(text: str,catalog: Iterable[Mapping[str,str]]=(),language: str="en") -> str|None:
    """Find a documented public command only when the user asks about commands."""
    lang=language if language in _SUPPORTED else "en"
    query=str(text or "").casefold().strip()
    if not query or not _command_question(query,lang): return None
    tokens=set(re.findall(r"[a-z0-9_'-]+",query)); ranked=[]
    for row in catalog or ():
        name=str(row.get("name","")).casefold().strip()
        if not name: continue
        aliases=tuple(x for x in str(row.get("aliases","")).casefold().split() if x)
        name_tokens=set(name.replace("-"," ").replace("_"," ").split())
        score=0; explicit=bool(re.match(r"^\s*(?:<@!?\d+>\s*)?a\s+"+re.escape(name)+r"(?!\w)",query))
        if name in query: score+=12+min(len(name.split()),3)
        if explicit: score+=12
        for alias in aliases:
            if re.search(r"(?<!\w)"+re.escape(alias)+r"(?!\w)",query): score+=8
        score+=2*len(tokens & name_tokens)
        description_tokens=set(re.findall(r"[a-z0-9_'-]+",str(row.get("description","")).casefold()))
        score+=min(4,len(tokens & description_tokens))
        if score: ranked.append((score,explicit,row))
    if not ranked: return None
    ranked.sort(key=lambda item:(item[0],item[1],len(str(item[2].get("name","")))),reverse=True)
    best_score,explicit,best=ranked[0]
    if best_score<4: return None
    usage="a "+best["name"]
    if best.get("signature"): usage+=" "+best["signature"]
    command_label,usage_label,detail_label,related_label=_LABELS[lang]
    lines=[f"**{command_label}:** `{usage}`",f"**{usage_label}:** `{usage}`"]
    description=str(best.get("description","")).strip()
    if description: lines.append(f"**{detail_label}:** {description}")
    if not explicit and len(ranked)>1 and ranked[1][0]>=best_score-2:
        alternatives=[]
        for _score,_explicit,row in ranked[1:4]:
            alt="a "+str(row.get("name","")).strip()
            if alt not in alternatives: alternatives.append(alt)
        if alternatives: lines.append(f"**{related_label}:** "+", ".join(f"`{item}`" for item in alternatives))
    return "\n".join(lines)[:1700]
