"""Grounded beginner guidance for the ASTRIX Multiverse Museum game.

This module answers broad "how do I play this bot?" questions using the
repository's documented game loop. It is intentionally offline and read-only:
it never reads or mutates a player's save, inventory, currency, or progression.
"""
from __future__ import annotations

import re
import unicodedata


_SUPPORTED = ("en", "vi", "ja", "zh-CN", "ko", "hi", "es", "fr", "de")


def _fold(value: str) -> str:
    value = unicodedata.normalize("NFKC", str(value or "")).casefold()
    value = value.replace("đ", "d")
    return "".join(
        char for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)
    )


_SELF_REFERENCES = {
    "en": (
        "this bot", "your bot", "this game", "astrix", "in astrix",
        "how do i play", "how to play", "how do you play",
        "how does this game work", "get started", "beginner guide",
        "what should i do first",
    ),
    "vi": (
        "bot nay", "game nay", "game cua bot", "bot cua ban", "astrix",
        "choi game", "cach choi", "huong dan choi", "bat dau choi",
        "choi nhu the nao", "choi sao", "lam sao de choi", "nen lam gi dau tien",
    ),
    "ja": (
        "astrix", "このbot", "このゲーム", "遊び方", "どうやって遊ぶ",
        "始め方", "最初に何をすれば",
    ),
    "zh-CN": (
        "astrix", "这个机器人", "这个bot", "这个游戏", "怎么玩",
        "如何开始", "新手指南", "第一步做什么",
    ),
    "ko": (
        "astrix", "이 봇", "이 게임", "플레이 방법", "어떻게 플레이",
        "시작하는 방법", "처음에 뭐",
    ),
    "hi": (
        "astrix", "इस बॉट", "इस गेम", "कैसे खेलें", "कैसे शुरू करें",
        "शुरुआत कैसे",
    ),
    "es": (
        "astrix", "este bot", "este juego", "como jugar", "cómo jugar",
        "como empiezo", "cómo empiezo", "guia para principiantes",
    ),
    "fr": (
        "astrix", "ce bot", "ce jeu", "comment jouer", "comment commencer",
        "guide debutant", "guide débutant",
    ),
    "de": (
        "astrix", "dieser bot", "dieses spiel", "wie spielt man",
        "wie fange ich an", "anfanger guide", "anfänger guide",
    ),
}


_GUIDES = {
    "en": (
        "**Welcome to ASTRIX — Multiverse Museum!** The goal is to explore, "
        "collect and restore Characters, Armaments and Curios, then build your "
        "team and develop your Museum.\n\n"
        "**Start here**\n"
        "1. Run `a start` to begin, then `a guide` for the in-bot Field Guide. "
        "You can also use the matching slash commands.\n"
        "2. Claim your daily reward with `a daily`; use `a quest` to see missions.\n"
        "3. Start an expedition with `a dig`, then use `a claim` to collect its rewards. "
        "After claiming, the crew has a 12-hour recovery period; `a cd` shows timers.\n"
        "4. Use `a pull [count] [coins|shards]` to open Supply Crates, or `a geode` "
        "to choose a stone and `a crack` to open it.\n"
        "5. Browse the Codex with `a index`, track your restored entries with `a unlock`, "
        "manage your lineup with `a team`, and view your Curator dashboard with `a profile`.\n"
        "6. Use `a museum` to manage your Curios/Armaments exhibition; `a shop`, "
        "`a ach` and `a title` cover upgrades, achievements and titles.\n\n"
        "**The basic loop:** daily reward/quests → expedition → claim → pull or crack "
        "Geodes → restore and collect → improve your team and Museum.\n"
        "Your progress is tied to your Discord account. I can't see your personal save "
        "from chat, so use `a profile` or `a inventory` to check your own status."
    ),
    "vi": (
        "**Chào mừng đến với ASTRIX — Multiverse Museum!** Mục tiêu là khám phá, "
        "thu thập và phục hồi Characters, Armaments, Curios, sau đó phát triển đội hình "
        "và bảo tàng của bạn.\n\n"
        "**Bắt đầu như sau**\n"
        "1. Dùng `a start` để bắt đầu, sau đó `a guide` để mở Field Guide ngay trong bot. "
        "Bạn cũng có thể dùng slash command tương ứng.\n"
        "2. Dùng `a daily` để nhận thưởng hằng ngày; `a quest` để xem nhiệm vụ.\n"
        "3. Dùng `a dig` để bắt đầu Expedition, rồi `a claim` để thu hoạch phần thưởng. "
        "Sau khi claim, đội cần hồi phục 12 giờ; `a cd` để xem thời gian còn lại.\n"
        "4. Dùng `a pull [số lượt] [coins|shards]` để mở Supply Crates; hoặc `a geode` "
        "để chọn đá rồi `a crack` để mở.\n"
        "5. Dùng `a index` để khám phá Codex, `a unlock` để theo dõi bộ sưu tập đã phục hồi, "
        "`a team` để quản lý đội hình và `a profile` để xem hồ sơ Curator.\n"
        "6. Dùng `a museum` để quản lý khu trưng bày Curios/Armaments; `a shop`, "
        "`a ach` và `a title` dành cho nâng cấp, thành tựu và danh hiệu.\n\n"
        "**Vòng lặp cơ bản:** nhận thưởng/nhiệm vụ → Expedition → claim → Pull hoặc "
        "mở Geode → phục hồi và sưu tập → nâng cấp đội hình và Museum.\n"
        "Tiến trình gắn với tài khoản Discord của bạn. Mình không tự xem được save cá nhân "
        "qua chat; hãy dùng `a profile` hoặc `a inventory` để kiểm tra."
    ),
    "ja": (
        "**ASTRIX — Multiverse Museumへようこそ！** キャラクター、Armaments、Curiosを "
        "探索・収集・復元し、チームとMuseumを発展させるゲームです。\n\n"
        "**始め方**\n"
        "1. `a start`で開始し、`a guide`でゲーム内Field Guideを開きます。対応するSlash Commandも使えます。\n"
        "2. `a daily`でデイリー報酬を受け取り、`a quest`でミッションを確認します。\n"
        "3. `a dig`で遠征を開始し、`a claim`で報酬を受け取ります。受け取り後は12時間の回復時間があり、`a cd`で確認できます。\n"
        "4. `a pull [count] [coins|shards]`でSupply Crateを開くか、`a geode`で石を選び、`a crack`で開けます。\n"
        "5. `a index`でCodexを閲覧し、`a unlock`で復元状況、`a team`で編成、`a profile`でCuratorプロフィールを確認します。\n"
        "6. `a museum`でCurios/Armamentsの展示を管理します。`a shop`、`a ach`、`a title`は強化・実績・称号用です。\n\n"
        "**基本ループ：** デイリー/ミッション → 遠征 → 報酬受取 → PullまたはGeode → 復元・収集 → チームとMuseumを強化。\n"
        "進行状況はDiscordアカウントに紐づきます。個人データはチャットから見えないため、`a profile`または`a inventory`で確認してください。"
    ),
    "zh-CN": (
        "**欢迎来到 ASTRIX — Multiverse Museum！** 这是一个探索、收集并修复 Characters、"
        "Armaments 和 Curios，再逐步发展队伍与博物馆的游戏。\n\n"
        "**新手入门**\n"
        "1. 运行 `a start` 开始游戏，再运行 `a guide` 查看机器人内的 Field Guide；也可以使用对应的斜杠命令。\n"
        "2. 用 `a daily` 领取每日奖励，用 `a quest` 查看任务。\n"
        "3. 用 `a dig` 开始远征，再用 `a claim` 领取奖励。领取后队伍需要恢复 12 小时；用 `a cd` 查看计时。\n"
        "4. 用 `a pull [count] [coins|shards]` 开启 Supply Crates，或用 `a geode` 选择晶石，再用 `a crack` 开启。\n"
        "5. 用 `a index` 浏览 Codex，`a unlock` 查看修复进度，`a team` 管理队伍，`a profile` 查看 Curator 档案。\n"
        "6. 用 `a museum` 管理 Curios/Armaments 展览；`a shop`、`a ach` 和 `a title` 分别用于升级、成就和称号。\n\n"
        "**基本循环：** 每日奖励/任务 → 远征 → 领取 → Pull 或开启 Geode → 修复与收藏 → 强化队伍和博物馆。\n"
        "进度绑定 Discord 账号。聊天助手无法直接查看你的个人存档，请用 `a profile` 或 `a inventory` 查看。"
    ),
    "ko": (
        "**ASTRIX — Multiverse Museum에 오신 것을 환영합니다!** 캐릭터, Armaments, Curios를 "
        "탐험하고 수집·복원한 뒤 팀과 Museum을 성장시키는 게임입니다.\n\n"
        "**시작하기**\n"
        "1. `a start`로 시작하고 `a guide`로 봇 안의 Field Guide를 확인하세요. 해당 Slash Command도 사용할 수 있습니다.\n"
        "2. `a daily`로 일일 보상을 받고 `a quest`로 임무를 확인하세요.\n"
        "3. `a dig`로 원정을 시작하고 `a claim`으로 보상을 받으세요. 수령 후 12시간 회복이 필요하며 `a cd`에서 확인할 수 있습니다.\n"
        "4. `a pull [count] [coins|shards]`로 Supply Crate를 열거나 `a geode`에서 돌을 선택한 뒤 `a crack`으로 여세요.\n"
        "5. `a index`로 Codex를 보고, `a unlock`으로 복원 진행을 확인하고, `a team`으로 팀을 관리하고, `a profile`로 Curator 프로필을 확인하세요.\n"
        "6. `a museum`에서 Curios/Armaments 전시를 관리하세요. `a shop`, `a ach`, `a title`은 업그레이드·업적·칭호 기능입니다.\n\n"
        "**기본 진행:** 일일 보상/임무 → 원정 → 보상 수령 → Pull 또는 Geode 개봉 → 복원·수집 → 팀과 Museum 강화.\n"
        "진행 상황은 Discord 계정에 연결됩니다. 채팅 도우미는 개인 저장 데이터를 직접 볼 수 없으니 `a profile` 또는 `a inventory`를 사용하세요."
    ),
    "hi": (
        "**ASTRIX — Multiverse Museum में आपका स्वागत है!** यह Characters, Armaments और Curios "
        "को खोजने, इकट्ठा करने और restore करने, फिर अपनी टीम और Museum को विकसित करने वाला गेम है।\n\n"
        "**शुरुआत करें**\n"
        "1. `a start` चलाकर शुरू करें और `a guide` से bot के अंदर Field Guide देखें। संबंधित Slash Commands भी उपलब्ध हैं।\n"
        "2. `a daily` से दैनिक इनाम लें और `a quest` से मिशन देखें।\n"
        "3. `a dig` से Expedition शुरू करें और `a claim` से इनाम लें। Claim के बाद टीम को 12 घंटे recovery चाहिए; `a cd` से समय देखें।\n"
        "4. `a pull [count] [coins|shards]` से Supply Crates खोलें, या `a geode` से पत्थर चुनकर `a crack` चलाएँ।\n"
        "5. `a index` से Codex देखें, `a unlock` से restoration progress, `a team` से lineup और `a profile` से Curator dashboard खोलें।\n"
        "6. `a museum` में Curios/Armaments exhibition संभालें; `a shop`, `a ach`, `a title` upgrades, achievements और titles के लिए हैं।\n\n"
        "**मुख्य चक्र:** daily reward/quests → expedition → claim → pull या Geode crack → restore और collect → team तथा Museum बेहतर करें।\n"
        "Progress आपके Discord account से जुड़ी है। Chat assistant आपका निजी save नहीं देख सकता; `a profile` या `a inventory` चलाएँ।"
    ),
    "es": (
        "**¡Bienvenido a ASTRIX — Multiverse Museum!** Explora, reúne y restaura Characters, "
        "Armaments y Curios; después desarrolla tu equipo y tu Museum.\n\n"
        "**Cómo empezar**\n"
        "1. Ejecuta `a start` para comenzar y `a guide` para abrir la Field Guide dentro del bot. También puedes usar los comandos slash.\n"
        "2. Usa `a daily` para reclamar la recompensa diaria y `a quest` para ver misiones.\n"
        "3. Inicia una expedición con `a dig` y recoge las recompensas con `a claim`. Después hay 12 horas de recuperación; consulta `a cd`.\n"
        "4. Usa `a pull [count] [coins|shards]` para abrir Supply Crates, o `a geode` para elegir una piedra y `a crack` para abrirla.\n"
        "5. Explora el Codex con `a index`, revisa restauraciones con `a unlock`, administra tu equipo con `a team` y consulta tu perfil con `a profile`.\n"
        "6. Gestiona la exposición de Curios/Armaments con `a museum`; `a shop`, `a ach` y `a title` sirven para mejoras, logros y títulos.\n\n"
        "**Ciclo básico:** recompensas/misiones → expedición → reclamar → pull o Geode → restaurar y coleccionar → mejorar equipo y Museum.\n"
        "El progreso está vinculado a tu cuenta de Discord. No puedo ver tu partida privada desde el chat; usa `a profile` o `a inventory`."
    ),
    "fr": (
        "**Bienvenue dans ASTRIX — Multiverse Museum !** Explore, collectionne et restaure des Characters, "
        "Armaments et Curios, puis développe ton équipe et ton Museum.\n\n"
        "**Pour commencer**\n"
        "1. Lance `a start`, puis `a guide` pour ouvrir le Field Guide intégré au bot. Les commandes slash correspondantes fonctionnent aussi.\n"
        "2. Utilise `a daily` pour récupérer la récompense quotidienne et `a quest` pour consulter les missions.\n"
        "3. Lance une expédition avec `a dig`, puis récupère les récompenses avec `a claim`. Une récupération de 12 heures suit la collecte ; consulte `a cd`.\n"
        "4. Utilise `a pull [count] [coins|shards]` pour ouvrir les Supply Crates, ou `a geode` pour choisir une pierre puis `a crack` pour l'ouvrir.\n"
        "5. Parcours le Codex avec `a index`, suis tes restaurations avec `a unlock`, gère ton équipe avec `a team` et consulte ton profil avec `a profile`.\n"
        "6. Gère l'exposition Curios/Armaments avec `a museum` ; `a shop`, `a ach` et `a title` servent aux améliorations, succès et titres.\n\n"
        "**Boucle principale :** récompenses/missions → expédition → collecte → pull ou Geode → restauration et collection → amélioration de l'équipe et du Museum.\n"
        "La progression est liée à ton compte Discord. Je ne peux pas consulter ta sauvegarde privée depuis le chat ; utilise `a profile` ou `a inventory`."
    ),
    "de": (
        "**Willkommen bei ASTRIX — Multiverse Museum!** Erkunde, sammle und restauriere Characters, "
        "Armaments und Curios und entwickle anschließend dein Team und dein Museum.\n\n"
        "**So startest du**\n"
        "1. Starte mit `a start` und öffne danach mit `a guide` den Field Guide im Bot. Die passenden Slash-Befehle funktionieren ebenfalls.\n"
        "2. Hole deine tägliche Belohnung mit `a daily` ab und sieh Missionen mit `a quest` an.\n"
        "3. Beginne eine Expedition mit `a dig` und hole Belohnungen mit `a claim` ab. Danach braucht das Team 12 Stunden Erholung; `a cd` zeigt die Zeit.\n"
        "4. Öffne Supply Crates mit `a pull [count] [coins|shards]` oder wähle mit `a geode` einen Stein und öffne ihn mit `a crack`.\n"
        "5. Durchsuche den Codex mit `a index`, prüfe Restaurierungen mit `a unlock`, verwalte dein Team mit `a team` und öffne dein Curator-Profil mit `a profile`.\n"
        "6. Verwalte die Curios/Armaments-Ausstellung mit `a museum`; `a shop`, `a ach` und `a title` stehen für Upgrades, Erfolge und Titel.\n\n"
        "**Grundschleife:** Tagesbelohnungen/Missionen → Expedition → Belohnung abholen → Pull oder Geode → restaurieren und sammeln → Team und Museum verbessern.\n"
        "Dein Fortschritt ist mit deinem Discord-Konto verknüpft. Auf deinen privaten Spielstand kann ich im Chat nicht zugreifen; nutze `a profile` oder `a inventory`."
    ),
}


def is_astrix_gameplay_question(text: str, language: str = "en") -> bool:
    """Return true for self-referential ASTRIX play/how-to-start questions."""
    raw = str(text or "").casefold()
    folded = _fold(raw)
    markers = _SELF_REFERENCES.get(language, _SELF_REFERENCES["en"])
    if any(marker.casefold() in raw for marker in markers if not marker.isascii()):
        return True
    if any(_fold(marker) in folded for marker in markers if marker.isascii()):
        return True
    # Generic "how do I play?" is only about ASTRIX when the bot/game is named.
    generic = (
        "how to play", "how do i play", "cach choi", "choi nhu the nao",
        "como jugar", "comment jouer", "wie spielt man", "遊び方", "怎么玩",
        "플레이 방법", "कैसे खेलें",
    )
    self_ref = ("astrix", "this bot", "this game", "bot nay", "game nay",
                "game cua bot", "este bot", "ce bot", "dieser bot")
    return any(_fold(x) in folded for x in generic) and any(
        _fold(x) in folded for x in self_ref
    )


def answer_astrix_gameplay_question(text: str, language: str = "en") -> str | None:
    """Return the repository-grounded quick-start only for ASTRIX gameplay questions."""
    if not is_astrix_gameplay_question(text, language):
        return None
    lang = language if language in _SUPPORTED else "en"
    return _GUIDES[lang]
