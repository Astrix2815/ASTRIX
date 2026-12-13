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
    "en": ("this bot", "your bot", "astrix", "in astrix"),
    "vi": ("bot nay", "game cua bot", "bot cua ban", "astrix"),
    "ja": ("astrix", "このbot"),
    "zh-CN": ("astrix", "这个机器人", "这个bot"),
    "ko": ("astrix", "이 봇"),
    "hi": ("astrix", "इस बॉट"),
    "es": ("astrix", "este bot"),
    "fr": ("astrix", "ce bot"),
    "de": ("astrix", "dieser bot", "diesem bot", "dieses bots"),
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
        "After claiming, the crew has a 12-hour recovery period; `a cooldown` shows timers.\n"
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
        "Sau khi claim, đội cần hồi phục 12 giờ; `a cooldown` để xem thời gian còn lại.\n"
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
        "3. `a dig`で遠征を開始し、`a claim`で報酬を受け取ります。受け取り後は12時間の回復時間があり、`a cooldown`で確認できます。\n"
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
        "3. 用 `a dig` 开始远征，再用 `a claim` 领取奖励。领取后队伍需要恢复 12 小时；用 `a cooldown` 查看计时。\n"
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
        "3. `a dig`로 원정을 시작하고 `a claim`으로 보상을 받으세요. 수령 후 12시간 회복이 필요하며 `a cooldown`에서 확인할 수 있습니다.\n"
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
        "3. `a dig` से Expedition शुरू करें और `a claim` से इनाम लें। Claim के बाद टीम को 12 घंटे recovery चाहिए; `a cooldown` से समय देखें।\n"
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
        "3. Inicia una expedición con `a dig` y recoge las recompensas con `a claim`. Después hay 12 horas de recuperación; consulta `a cooldown`.\n"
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
        "3. Lance une expédition avec `a dig`, puis récupère les récompenses avec `a claim`. Une récupération de 12 heures suit la collecte ; consulte `a cooldown`.\n"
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
        "3. Beginne eine Expedition mit `a dig` und hole Belohnungen mit `a claim` ab. Danach braucht das Team 12 Stunden Erholung; `a cooldown` zeigt die Zeit.\n"
        "4. Öffne Supply Crates mit `a pull [count] [coins|shards]` oder wähle mit `a geode` einen Stein und öffne ihn mit `a crack`.\n"
        "5. Durchsuche den Codex mit `a index`, prüfe Restaurierungen mit `a unlock`, verwalte dein Team mit `a team` und öffne dein Curator-Profil mit `a profile`.\n"
        "6. Verwalte die Curios/Armaments-Ausstellung mit `a museum`; `a shop`, `a ach` und `a title` stehen für Upgrades, Erfolge und Titel.\n\n"
        "**Grundschleife:** Tagesbelohnungen/Missionen → Expedition → Belohnung abholen → Pull oder Geode → restaurieren und sammeln → Team und Museum verbessern.\n"
        "Dein Fortschritt ist mit deinem Discord-Konto verknüpft. Auf deinen privaten Spielstand kann ich im Chat nicht zugreifen; nutze `a profile` oder `a inventory`."
    ),
}



_OVERVIEW = {
    "en": "**ASTRIX is the Multiverse Museum**, a Discord collection and progression game. You explore through expeditions, earn Coins and items, open Supply Crates and Geodes, restore Characters/Armaments/Curios, build a team and grow your Museum. It is one connected game loop with several activities, not a collection of unrelated mini-games. Start with `a guide`.",
    "vi": "**ASTRIX là Multiverse Museum**, một trò chơi sưu tập và phát triển nhân vật ngay trên Discord. Bạn thám hiểm để nhận Coins và vật phẩm, mở Supply Crates/Geodes, phục hồi Characters/Armaments/Curios, xây đội hình và phát triển Museum. Đây là một hệ thống gameplay liên kết với nhiều hoạt động, không phải nhiều mini-game rời rạc. Bắt đầu bằng `a guide` nhé.",
    "ja": "**ASTRIXはMultiverse Museum**というDiscord上の収集・育成ゲームです。遠征でCoinsやアイテムを集め、Supply CrateやGeodeを開き、Characters/Armaments/Curiosを復元し、チームとMuseumを育てます。複数の活動がつながった一つのゲームシステムで、無関係なミニゲームの集合ではありません。まずは`a guide`を使ってください。",
    "zh-CN": "**ASTRIX 是 Multiverse Museum**，一款运行在 Discord 上的收集与成长游戏。你可以通过远征获得 Coins 和物品、开启 Supply Crates/Geodes、修复 Characters/Armaments/Curios、组建队伍并发展 Museum。这些活动属于同一个相互关联的游戏循环，并不是一堆互不相关的小游戏。可以先运行 `a guide`。",
    "ko": "**ASTRIX는 Multiverse Museum**이라는 Discord 수집·성장 게임입니다. 원정으로 Coins와 아이템을 얻고, Supply Crate와 Geode를 열고, Characters/Armaments/Curios를 복원하며 팀과 Museum을 성장시킵니다. 여러 활동이 하나의 진행 시스템으로 연결되어 있으며 서로 무관한 미니게임 모음은 아닙니다. 먼저 `a guide`를 사용해 보세요.",
    "hi": "**ASTRIX, Multiverse Museum** Discord पर चलने वाला collection और progression गेम है। Expedition से Coins और items पाएँ, Supply Crates/Geodes खोलें, Characters/Armaments/Curios restore करें, team बनाएँ और Museum विकसित करें। ये अलग-अलग असंबंधित mini-games नहीं, बल्कि एक जुड़े हुए game loop की गतिविधियाँ हैं। शुरुआत के लिए `a guide` चलाएँ।",
    "es": "**ASTRIX es Multiverse Museum**, un juego de colección y progresión dentro de Discord. Exploras expediciones para conseguir Coins y objetos, abres Supply Crates y Geodes, restauras Characters/Armaments/Curios, formas un equipo y desarrollas tu Museum. Son actividades conectadas dentro de un mismo sistema, no minijuegos independientes. Empieza con `a guide`.",
    "fr": "**ASTRIX est Multiverse Museum**, un jeu de collection et de progression sur Discord. Tu pars en expédition pour gagner des Coins et des objets, ouvres des Supply Crates et des Geodes, restaures des Characters/Armaments/Curios, formes une équipe et développes ton Museum. Ces activités font partie d'un même système connecté, pas d'une série de mini-jeux indépendants. Commence avec `a guide`.",
    "de": "**ASTRIX ist das Multiverse Museum**, ein Sammel- und Fortschrittsspiel auf Discord. Auf Expeditionen erhältst du Coins und Gegenstände, öffnest Supply Crates und Geodes, restaurierst Characters/Armaments/Curios, stellst ein Team zusammen und entwickelst dein Museum. Das sind verbundene Aktivitäten in einem Spielsystem, keine Sammlung unabhängiger Minispiele. Beginne mit `a guide`.",
}

_FEATURES = {
    "en": "**Things you can do in ASTRIX**\nASTRIX is one connected collection and progression game with several activities, not a set of separate mini-games.\n• Explore: `a dig` → `a claim` for expedition rewards.\n• Collect: `a pull` for Supply Crates; `a geode` and `a crack` for Geodes.\n• Discover: `a index` to browse the Codex; `a unlock` to track your collection.\n• Build: `a team` to manage characters and armaments.\n• Develop: `a daily`, `a quest`, `a shop`, `a ach`, `a title`.\n• Showcase: `a museum` and `a profile`.\nUse `a guide` for the in-bot guide. This chat assistant cannot directly read your private save; use game commands to check personal progress.",
    "vi": "**Bạn có thể làm gì trong ASTRIX?**\nASTRIX là một trò chơi sưu tập và phát triển thống nhất với nhiều hoạt động liên kết, không phải nhiều mini-game riêng biệt.\n• Thám hiểm: `a dig` → `a claim` để nhận thưởng Expedition.\n• Sưu tập: `a pull` để mở Supply Crates; `a geode` và `a crack` để xử lý Geode.\n• Khám phá: `a index` để xem Codex; `a unlock` để theo dõi bộ sưu tập.\n• Xây đội: `a team` để quản lý Characters và Armaments.\n• Phát triển: `a daily`, `a quest`, `a shop`, `a ach`, `a title`.\n• Trưng bày: `a museum` và `a profile`.\nDùng `a guide` để xem hướng dẫn đầy đủ trong bot. Trạng thái cá nhân hãy kiểm tra bằng lệnh game; trợ lý chat không tự xem save của bạn.",
    "ja": "**ASTRIXでできること**\nASTRIXは複数の活動がつながった一つの収集・育成ゲームで、別々のミニゲームの集合ではありません。\n• 探索：`a dig` → `a claim`で遠征報酬を獲得。\n• 収集：`a pull`でSupply Crate、`a geode`と`a crack`でGeode。\n• 発見：`a index`でCodexを閲覧し、`a unlock`でコレクションを確認。\n• 編成：`a team`でCharactersとArmamentsを管理。\n• 成長：`a daily`、`a quest`、`a shop`、`a ach`、`a title`。\n• 展示：`a museum`と`a profile`。\n詳しくはゲーム内ガイド`a guide`をご利用ください。個人の進行状況はゲームコマンドで確認してください。",
    "zh-CN": "**你可以在 ASTRIX 中做这些事**\nASTRIX 是一个包含多种关联活动的收集与成长游戏，并不是多个互不相关的独立小游戏。\n• 探险：运行 `a dig` → `a claim` 获取远征奖励。\n• 收集：用 `a pull` 开启 Supply Crates；用 `a geode` 和 `a crack` 处理 Geodes。\n• 探索：用 `a index` 浏览 Codex，用 `a unlock` 查看收藏进度。\n• 组队：用 `a team` 管理 Characters 和 Armaments。\n• 成长：`a daily`、`a quest`、`a shop`、`a ach`、`a title`。\n• 展示：`a museum` 和 `a profile`。\n完整说明请运行 `a guide`。个人进度请通过游戏命令查看，聊天助手不会直接读取你的存档。",
    "ko": "**ASTRIX에서 할 수 있는 활동**\nASTRIX는 여러 활동이 연결된 하나의 수집·성장 게임이며, 서로 별개의 미니게임 모음은 아닙니다.\n• 탐험: `a dig` → `a claim`으로 원정 보상 획득.\n• 수집: `a pull`로 Supply Crate, `a geode`와 `a crack`으로 Geode 이용.\n• 탐색: `a index`로 Codex 확인, `a unlock`으로 컬렉션 진행 확인.\n• 편성: `a team`으로 Characters와 Armaments 관리.\n• 성장: `a daily`, `a quest`, `a shop`, `a ach`, `a title`.\n• 전시: `a museum`과 `a profile`.\n자세한 안내는 `a guide`를 실행하세요. 개인 진행 상황은 게임 명령어로 확인할 수 있습니다.",
    "hi": "**ASTRIX में आप ये काम कर सकते हैं**\nASTRIX कई जुड़ी हुई गतिविधियों वाला एक collection और progression गेम है, अलग-अलग mini-games का समूह नहीं।\n• Explore: Expedition reward के लिए `a dig` → `a claim`।\n• Collect: Supply Crates के लिए `a pull`; Geodes के लिए `a geode` और `a crack`।\n• Discover: Codex के लिए `a index`; collection progress के लिए `a unlock`।\n• Build: Characters और Armaments की team के लिए `a team`।\n• Progress: `a daily`, `a quest`, `a shop`, `a ach`, `a title`।\n• Showcase: `a museum` और `a profile`।\nपूरी जानकारी के लिए `a guide` चलाएँ। निजी progress गेम commands से देखें।",
    "es": "**Qué puedes hacer en ASTRIX**\nASTRIX es un único juego de colección y progresión con varias actividades conectadas, no un conjunto de minijuegos separados.\n• Explorar: `a dig` → `a claim` para obtener recompensas de expedición.\n• Coleccionar: `a pull` para Supply Crates; `a geode` y `a crack` para Geodes.\n• Descubrir: `a index` para consultar el Codex y `a unlock` para seguir tu colección.\n• Formar equipo: `a team` para gestionar Characters y Armaments.\n• Progresar: `a daily`, `a quest`, `a shop`, `a ach`, `a title`.\n• Exhibir: `a museum` y `a profile`.\nUsa `a guide` para ver la guía completa. Consulta tu progreso personal con los comandos del juego.",
    "fr": "**Ce que tu peux faire dans ASTRIX**\nASTRIX est un seul jeu de collection et de progression avec plusieurs activités liées, pas un ensemble de mini-jeux indépendants.\n• Explorer : `a dig` → `a claim` pour les récompenses d'expédition.\n• Collectionner : `a pull` pour les Supply Crates ; `a geode` et `a crack` pour les Geodes.\n• Découvrir : `a index` pour parcourir le Codex et `a unlock` pour suivre ta collection.\n• Composer une équipe : `a team` pour gérer Characters et Armaments.\n• Progresser : `a daily`, `a quest`, `a shop`, `a ach`, `a title`.\n• Exposer : `a museum` et `a profile`.\nUtilise `a guide` pour le guide complet. Vérifie ta progression personnelle avec les commandes du jeu.",
    "de": "**Das kannst du in ASTRIX machen**\nASTRIX ist ein zusammenhängendes Sammel- und Fortschrittsspiel mit mehreren Aktivitäten, keine Sammlung unabhängiger Minispiele.\n• Erkunden: `a dig` → `a claim` für Expeditionsbelohnungen.\n• Sammeln: `a pull` für Supply Crates; `a geode` und `a crack` für Geodes.\n• Entdecken: `a index` für den Codex und `a unlock` für deinen Sammlungsfortschritt.\n• Team bilden: `a team` verwaltet Characters und Armaments.\n• Fortschritt: `a daily`, `a quest`, `a shop`, `a ach`, `a title`.\n• Präsentieren: `a museum` und `a profile`.\nNutze `a guide` für die vollständige Anleitung. Deinen persönlichen Fortschritt prüfst du mit den Spielbefehlen.",
}


def classify_astrix_gameplay_intent(text: str, language: str = "en") -> str | None:
    """Classify explicit self-referential ASTRIX product/game questions."""
    folded = _fold(text)
    # Recognition follows the language actually typed, while `language`
    # controls only the response locale. A player may write Vietnamese while
    # their saved ASTRIX language is English (or vice versa).
    self_refs = {
        reference
        for locale_references in _SELF_REFERENCES.values()
        for reference in locale_references
    }
    if not any(_fold(reference) in folded for reference in self_refs):
        return None

    phrases = {
        "quick_start": (
            "how to play", "how do i play", "how do you play", "how does this game work",
            "get started", "beginner guide", "what should i do first",
            "cach choi", "choi game", "choi nhu the nao", "choi sao", "huong dan choi",
            "bat dau choi", "como jugar", "como empiezo", "comment jouer",
            "comment commencer", "guide debutant", "wie spielt man",
            "wie fange ich an", "anfanger guide", "遊び方", "どうやって遊ぶ",
            "始め方", "怎么玩", "如何开始", "新手指南", "플레이 방법",
            "어떻게 플레이", "시작하는 방법", "कैसे खेलें", "कैसे शुरू करें",
        ),
        "features": (
            "what can i do", "what can you do", "what can this bot do",
            "what features", "what activities", "what games", "what modes",
            "bot nay co gi", "bot nay lam duoc gi", "co the lam gi", "co nhung tinh nang gi",
            "co game gi", "co nhung game nao", "co nhung che do nao",
            "何ができる", "このbotで何", "機能は何", "どんなゲーム",
            "可以做什么", "有什么功能", "有什么游戏", "有哪些模式",
            "무엇을 할 수", "어떤 기능", "무슨 게임", "무슨 모드",
            "क्या कर सकते", "कौन से गेम", "क्या सुविधाएँ",
            "que puedo hacer", "qué puedo hacer", "que puedes hacer", "qué puedes hacer",
            "que funciones", "qué funciones", "que juegos", "qué juegos",
            "que puis-je faire", "que peux-tu faire", "quelles fonctions", "quels jeux",
            "was kann ich", "was kann ich machen", "was kannst du", "welche funktionen", "welche spiele",
        ),
        "overview": (
            "what is astrix", "what is this bot", "what is this game",
            "tell me about astrix", "about this bot", "about this game",
            "astrix la gi", "bot nay la gi", "game nay la gi", "gioi thieu astrix",
            "astrixとは", "このbotは何", "このゲームは何",
            "astrix是什么", "这个机器人是什么", "这是什么游戏",
            "astrix가 뭐", "이 봇은 뭐", "이 게임은 뭐",
            "यह astrix क्या", "यह बॉट क्या", "यह गेम क्या",
            "que es astrix", "qué es astrix", "que es este bot", "qué es este bot",
            "qu'est-ce qu'astrix", "c'est quoi astrix", "ce bot est quoi",
            "was ist astrix", "was ist dieser bot", "was ist dieses spiel",
        ),
    }
    # Prefer the most actionable intent when a prompt contains overlapping phrases.
    for intent in ("quick_start", "features", "overview"):
        if any(_fold(phrase) in folded for phrase in phrases[intent]):
            return intent
    return None


def is_astrix_gameplay_question(text: str, language: str = "en") -> bool:
    """Compatibility wrapper for callers that only need a yes/no route."""
    return classify_astrix_gameplay_intent(text, language) is not None


def answer_astrix_gameplay_question(text: str, language: str = "en") -> str | None:
    """Return repository-grounded ASTRIX product guidance for explicit questions."""
    intent = classify_astrix_gameplay_intent(text, language)
    if intent is None:
        return None
    lang = language if language in _SUPPORTED else "en"
    if intent == "features":
        return _FEATURES[lang]
    if intent == "overview":
        return _OVERVIEW[lang]
    return _GUIDES[lang]
