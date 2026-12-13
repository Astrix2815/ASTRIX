"""Grounded offline knowledge and lightweight social dialogue for ASTRIX.

Answers are generated only from repository-owned game configuration and reviewed
guide indexes. Live game facts are deliberately not guessed.
"""
from __future__ import annotations

import re
from functools import lru_cache
from dataclasses import dataclass
from collections.abc import Sequence

from museum.config import DAILY_QUESTS, DIG_REST_HOURS, GEODE_STONES, PULL_CONFIG, SHARD_CURRENCY, SHOP_ITEMS
from museum.build_guides import GUIDE_ROSTERS, GAME_GUIDE_SOURCES, resolve_build_guide


_LANG = {
    "en": {
        "geode_all": "ASTRIX has three Geode types:\n{items}\nRough and Astral are permanent; Primordial is event-exclusive. Use `a geode` to choose one, then `a crack` to open it.",
        "geode_one": "**{name}** costs **{cost:,} Coins**. It guarantees **{tier}+**, has a **{chance}%** chance to unlock the full item, and otherwise grants **+{fragments} fragments**. {event}Use `a geode` to select it and `a crack` to open it.",
        "pull": "ASTRIX Supply Crate costs:\n• Coins: **{coins1:,}** for 1, **{coins10:,}** for 10, **{coins50:,}** for 50.\n• Astral Shards: **{shards1}** for 1, **{shards10}** for 10, **{shards50}** for 50.\nHard pity: Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**. Shards also have Mythic soft pity from pull **{soft_start}** (+{soft_step:g}% per pull); Coins do not. Use `a pull <count> [coins|shards]`.",
        "daily": "Daily loop: `a daily` claims your daily reward; `a quest` shows these tasks:\n{items}",
        "dig": "Expeditions use `a dig` to start and `a claim` to claim rewards. After claiming, the crew has a **{hours}-hour recovery** before another expedition. Check `a cd` for the remaining time.",
        "currency": "Astral Shards are ASTRIX's premium currency. Pull costs are **{one} / {ten} / {fifty}** for 1/10/50 pulls. They can also drop from expeditions and Geodes. Check your amount with `a balance` or `a inventory`.",
        "roster": "{game} is indexed in ASTRIX's Build Archive with **{count}** character names. Examples: {names}. The index is a lookup roster, not a claim that every name has a complete build. Source directory: {url}",
        "build": "I found **{name}** in the {game} Build Archive. I won't invent a build: here are curated lookup sources for equipment and team recommendations:\n{links}\nGuides can change with patches, so check the publication/update date on the source.",
        "build_ambiguous": "I couldn't uniquely identify that character. Tell me the game (HSR, Genshin, WuWa, ZZZ or Endfield) and the character's name.",
        "shop": "The ASTRIX shop contains toggleable passes and buffs. Use `a shop` to browse current items and prices, and `a shop toggle <item_id>` to switch a toggleable item. I won't guess your current owned items.",
        "not_live": "I can explain ASTRIX's built-in mechanics, but this offline assistant can't verify live banners, patch changes, current tier lists or event schedules. If you share an official notice or screenshot text, I can help interpret it.",
    },
    "vi": {
        "geode_all": "ASTRIX hiện có 3 loại Geode:\n{items}\nRough và Astral là loại thường trực; Primordial chỉ xuất hiện trong event. Dùng `a geode` để chọn đá, rồi `a crack` để mở.",
        "geode_one": "**{name}** có giá **{cost:,} Coins**. Đảm bảo phẩm **{tier}+**, có **{chance}%** cơ hội mở khóa nguyên món; nếu không sẽ nhận **+{fragments} mảnh**. {event}Dùng `a geode` để chọn và `a crack` để mở.",
        "pull": "Chi phí Supply Crate trong ASTRIX:\n• Coins: **{coins1:,}** cho 1, **{coins10:,}** cho 10, **{coins50:,}** cho 50 lượt.\n• Astral Shards: **{shards1}** cho 1, **{shards10}** cho 10, **{shards50}** cho 50 lượt.\nPity cứng: Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**. Shards có soft pity Mythic từ lượt **{soft_start}** (tăng {soft_step:g}% mỗi lượt); Coins không có. Dùng `a pull <số lượt> [coins|shards]`.",
        "daily": "Vòng lặp hằng ngày: `a daily` để nhận thưởng; `a quest` để xem nhiệm vụ:\n{items}",
        "dig": "Dùng `a dig` để bắt đầu Expedition và `a claim` để nhận thưởng. Sau khi thu hoạch, đội thám hiểm cần **{hours} giờ hồi phục** trước chuyến tiếp theo. Dùng `a cd` để xem thời gian còn lại.",
        "currency": "Astral Shards là tiền tệ cao cấp trong ASTRIX. Chi phí Pull là **{one} / {ten} / {fifty}** cho 1/10/50 lượt. Shards cũng có thể rơi từ Expedition và Geode. Dùng `a balance` hoặc `a inventory` để kiểm tra số dư.",
        "roster": "{game} đang có **{count} tên nhân vật** trong Build Archive của ASTRIX. Ví dụ: {names}. Đây là danh sách tra cứu, không có nghĩa mọi nhân vật đều đã có build hoàn chỉnh. Nguồn: {url}",
        "build": "Mình tìm thấy **{name}** trong Build Archive của {game}. Mình không tự bịa build; đây là các nguồn tra cứu trang bị và đội hình:\n{links}\nBuild có thể đổi theo phiên bản, nên hãy xem ngày cập nhật trên nguồn.",
        "build_ambiguous": "Mình chưa xác định duy nhất được nhân vật. Bạn cho mình biết game (HSR, Genshin, WuWa, ZZZ hoặc Endfield) và tên nhân vật nhé.",
        "shop": "Shop ASTRIX có các Pass và Buff có thể bật/tắt. Dùng `a shop` để xem vật phẩm và giá hiện tại; dùng `a shop toggle <item_id>` để bật/tắt món hỗ trợ. Mình không đoán những món bạn đang sở hữu.",
        "not_live": "Mình có thể giải thích cơ chế có sẵn trong ASTRIX, nhưng trợ lý offline không xác minh được banner, patch, tier list hay lịch event hiện tại. Nếu bạn gửi thông báo chính thức hoặc nội dung ảnh, mình có thể giúp phân tích.",
    },
    "ja": {
        "geode_all": "ASTRIXのGeodeは3種類です：\n{items}\nRoughとAstralは常設、Primordialはイベント限定です。`a geode`で選び、`a crack`で開けます。",
        "geode_one": "**{name}**は**{cost:,} Coins**です。**{tier}+**が確定し、**{chance}%**でアイテム全体を解放、それ以外は**+{fragments}フラグメント**を獲得します。{event}`a geode`で選択し、`a crack`で開けてください。",
        "pull": "Supply Crateの費用：Coinsは1/10/50回で**{coins1:,}/{coins10:,}/{coins50:,}**、Astral Shardsは**{shards1}/{shards10}/{shards50}**です。Hard pity：Epic **{epic}**、Legendary **{legendary}**、Mythic **{mythic}**。ShardsのみMythic soft pityが**{soft_start}回目**から始まり、毎回{soft_step:g}%上昇します。`a pull <count> [coins|shards]`を使用してください。",
        "daily": "`a daily`でデイリー報酬を受け取り、`a quest`でタスクを確認できます：\n{items}",
        "dig": "`a dig`で遠征を開始し、`a claim`で報酬を受け取ります。受け取り後、次の遠征まで**{hours}時間**の回復時間が必要です。`a cd`で確認できます。",
        "currency": "Astral ShardsはASTRIXのプレミアム通貨です。Pullは1/10/50回で**{one}/{ten}/{fifty}**です。遠征やGeodeからも入手できます。`a balance`または`a inventory`で残高を確認できます。",
        "roster": "ASTRIXの{game} Build Archiveには**{count}人分の名前**が登録されています。例：{names}。全員に完全なビルドがあるという意味ではありません。参照先：{url}",
        "build": "**{name}**を{game} Build Archiveで見つけました。ビルドを推測せず、装備やチームの参照先を案内します：\n{links}\nパッチで変わるため、各サイトの更新日を確認してください。",
        "build_ambiguous": "キャラクターを一意に特定できませんでした。ゲーム（HSR、Genshin、WuWa、ZZZ、Endfield）と名前を教えてください。",
        "shop": "ASTRIX Shopには切り替え可能なPassとBuffがあります。`a shop`で確認し、`a shop toggle <item_id>`で切り替えます。",
        "not_live": "ASTRIX内の仕組みは説明できますが、このオフラインアシスタントは現在のバナー、パッチ、Tier List、イベント日程を確認できません。公式情報を共有してくれれば一緒に確認します。",
    },
    "zh-CN": {
        "geode_all": "ASTRIX有3种Geode：\n{items}\nRough和Astral为常驻类型；Primordial仅限活动。`a geode`选择，`a crack`开启。",
        "geode_one": "**{name}**需要**{cost:,} Coins**，保证获得**{tier}+**，有**{chance}%**概率直接解锁完整物品，否则获得**+{fragments}碎片**。{event}使用`a geode`选择，再用`a crack`开启。",
        "pull": "Supply Crate费用：Coins单抽/十连/五十连为**{coins1:,}/{coins10:,}/{coins50:,}**；Astral Shards为**{shards1}/{shards10}/{shards50}**。硬保底：Epic **{epic}**、Legendary **{legendary}**、Mythic **{mythic}**。只有Shards有Mythic软保底，从第**{soft_start}**抽开始，每抽增加{soft_step:g}%。使用`a pull <count> [coins|shards]`。",
        "daily": "使用`a daily`领取每日奖励，使用`a quest`查看任务：\n{items}",
        "dig": "使用`a dig`开始远征，使用`a claim`领取奖励。领取后需要**{hours}小时**恢复才能再次远征。使用`a cd`查看剩余时间。",
        "currency": "Astral Shards是ASTRIX的高级货币。1/10/50次Pull分别需要**{one}/{ten}/{fifty}**。远征和Geode也可能掉落。使用`a balance`或`a inventory`查看余额。",
        "roster": "ASTRIX的{game} Build Archive收录了**{count}个角色名称**。例如：{names}。这只是检索名单，不代表每个角色都有完整配装。来源：{url}",
        "build": "我在{game} Build Archive中找到了**{name}**。我不会编造配装，以下是装备和队伍参考来源：\n{links}\n配装会随版本变化，请查看来源的更新时间。",
        "build_ambiguous": "无法唯一确定角色。请告诉我游戏（HSR、Genshin、WuWa、ZZZ或Endfield）和角色名称。",
        "shop": "ASTRIX商店包含可切换的Pass和Buff。使用`a shop`查看，使用`a shop toggle <item_id>`切换。",
        "not_live": "我可以解释ASTRIX内置机制，但离线助手无法核实当前卡池、版本更新、实时强度榜或活动日程。你可以分享官方公告，我会帮你分析。",
    },
    "ko": {
        "geode_all": "ASTRIX에는 세 종류의 Geode가 있습니다:\n{items}\nRough와 Astral은 상시, Primordial은 이벤트 전용입니다. `a geode`로 선택하고 `a crack`으로 여세요.",
        "geode_one": "**{name}** 비용은 **{cost:,} Coins**입니다. **{tier}+** 등급을 보장하며, **{chance}%** 확률로 전체 아이템을 해금하고 실패 시 **+{fragments} 조각**을 얻습니다. {event}`a geode`로 선택한 뒤 `a crack`을 사용하세요.",
        "pull": "Supply Crate 비용: Coins는 1/10/50회 **{coins1:,}/{coins10:,}/{coins50:,}**, Astral Shards는 **{shards1}/{shards10}/{shards50}**입니다. 하드 천장: Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**. Shards만 Mythic 소프트 천장이 {soft_start}회부터 시작하며 매회 {soft_step:g}% 증가합니다. `a pull <count> [coins|shards]`를 사용하세요.",
        "daily": "`a daily`로 일일 보상을 받고 `a quest`로 임무를 확인하세요:\n{items}",
        "dig": "`a dig`로 원정을 시작하고 `a claim`로 보상을 받으세요. 수령 후 다음 원정까지 **{hours}시간** 회복이 필요합니다. `a cd`에서 확인하세요.",
        "currency": "Astral Shards는 ASTRIX의 프리미엄 재화입니다. Pull 1/10/50회 비용은 **{one}/{ten}/{fifty}**입니다. 원정과 Geode에서도 획득할 수 있습니다. `a balance` 또는 `a inventory`를 사용하세요.",
        "roster": "ASTRIX {game} Build Archive에는 **{count}개 캐릭터 이름**이 등록되어 있습니다. 예: {names}. 모든 캐릭터의 완성된 빌드가 있다는 뜻은 아닙니다. 출처: {url}",
        "build": "{game} Build Archive에서 **{name}**을(를) 찾았습니다. 빌드를 지어내지 않고 장비와 팀 구성을 확인할 출처를 안내할게요:\n{links}\n패치에 따라 달라질 수 있으니 업데이트 날짜를 확인하세요.",
        "build_ambiguous": "캐릭터를 하나로 특정하지 못했습니다. 게임(HSR, Genshin, WuWa, ZZZ, Endfield)과 캐릭터 이름을 알려주세요.",
        "shop": "ASTRIX 상점에는 켜고 끌 수 있는 Pass와 Buff가 있습니다. `a shop`으로 확인하고 `a shop toggle <item_id>`로 전환하세요.",
        "not_live": "ASTRIX 내장 시스템은 설명할 수 있지만, 이 오프라인 도우미는 현재 배너, 패치, 실시간 티어표, 이벤트 일정을 확인할 수 없습니다. 공식 공지를 공유하면 함께 살펴볼게요.",
    },
    "hi": {
        "geode_all": "ASTRIX में तीन Geode प्रकार हैं:\n{items}\nRough और Astral स्थायी हैं; Primordial केवल इवेंट में मिलता है। `a geode` से चुनें और `a crack` से खोलें।",
        "geode_one": "**{name}** की कीमत **{cost:,} Coins** है। **{tier}+** की गारंटी है, पूरा आइटम अनलॉक होने की संभावना **{chance}%** है; अन्यथा **+{fragments} fragments** मिलते हैं। {event}`a geode` से चुनें और `a crack` से खोलें।",
        "pull": "Supply Crate लागत: Coins से 1/10/50 pull **{coins1:,}/{coins10:,}/{coins50:,}**, Astral Shards से **{shards1}/{shards10}/{shards50}**। Hard pity: Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**। Shards में Mythic soft pity **{soft_start}** pull से शुरू होकर हर pull पर {soft_step:g}% बढ़ती है। `a pull <count> [coins|shards]` चलाएँ।",
        "daily": "`a daily` से दैनिक इनाम लें और `a quest` से मिशन देखें:\n{items}",
        "dig": "`a dig` से expedition शुरू करें और `a claim` से इनाम लें। दावा करने के बाद अगली expedition से पहले **{hours} घंटे** recovery चाहिए। `a cd` देखें।",
        "currency": "Astral Shards ASTRIX की premium currency है। 1/10/50 Pull की लागत **{one}/{ten}/{fifty}** है। Expedition और Geode से भी मिल सकती है। `a balance` या `a inventory` चलाएँ।",
        "roster": "ASTRIX {game} Build Archive में **{count} character नाम** हैं। उदाहरण: {names}। यह lookup सूची है, हर character का पूरा build होने का दावा नहीं। स्रोत: {url}",
        "build": "{game} Build Archive में **{name}** मिला। मैं build नहीं गढ़ूँगा; equipment और team के लिए ये स्रोत देखें:\n{links}\nPatch के साथ build बदल सकता है, इसलिए अपडेट तारीख देखें।",
        "build_ambiguous": "किरदार की पहचान स्पष्ट नहीं है। गेम (HSR, Genshin, WuWa, ZZZ या Endfield) और नाम बताइए।",
        "shop": "ASTRIX Shop में toggleable Pass और Buff हैं। `a shop` से देखें और `a shop toggle <item_id>` से बदलें।",
        "not_live": "मैं ASTRIX के अंदरूनी सिस्टम समझा सकता हूँ, लेकिन offline assistant मौजूदा banner, patch, tier list या event schedule सत्यापित नहीं कर सकता। आधिकारिक सूचना साझा करें, मैं समझने में मदद करूँगा।",
    },

    "es": {
        "geode_all": "ASTRIX tiene tres tipos de Geode:\n{items}\nRough y Astral son permanentes; Primordial es exclusivo de eventos. Usa `a geode` para elegir y `a crack` para abrir.",
        "geode_one": "**{name}** cuesta **{cost:,} Coins**. Garantiza **{tier}+**, tiene un **{chance}%** de probabilidad de desbloquear el objeto completo y, si no, otorga **+{fragments} fragmentos**. {event}Usa `a geode` para elegirlo y `a crack` para abrirlo.",
        "pull": "Costes de Supply Crate en ASTRIX:\n• Coins: **{coins1:,}** por 1, **{coins10:,}** por 10 y **{coins50:,}** por 50.\n• Astral Shards: **{shards1} / {shards10} / {shards50}** por 1/10/50.\nHard pity: Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**. Solo Shards tiene soft pity Mythic desde el pull **{soft_start}** (+{soft_step:g}% por pull). Usa `a pull <count> [coins|shards]`.",
        "daily": "Rutina diaria: `a daily` reclama la recompensa diaria y `a quest` muestra estas misiones:\n{items}",
        "dig": "Usa `a dig` para iniciar una expedición y `a claim` para recoger las recompensas. Después de reclamar, el equipo necesita **{hours} horas de recuperación**. Consulta `a cd`.",
        "currency": "Astral Shards es la moneda prémium de ASTRIX. Los pulls de 1/10/50 cuestan **{one}/{ten}/{fifty}**. También pueden obtenerse en expediciones y Geodes. Consulta tu saldo con `a balance` o `a inventory`.",
        "roster": "{game} está indexado en el Build Archive de ASTRIX con **{count} nombres de personajes**. Ejemplos: {names}. Es una lista de consulta, no significa que todos tengan una build completa. Fuente: {url}",
        "build": "He encontrado a **{name}** en el Build Archive de {game}. No inventaré una build; aquí tienes fuentes seleccionadas para consultar equipo y equipos:\n{links}\nLas guías pueden cambiar con los parches; revisa su fecha de actualización.",
        "build_ambiguous": "No he podido identificar al personaje con seguridad. Dime el juego (HSR, Genshin, WuWa, ZZZ o Endfield) y su nombre.",
        "shop": "La tienda de ASTRIX contiene pases y mejoras que se pueden activar o desactivar. Usa `a shop` para ver artículos y precios, y `a shop toggle <item_id>` para cambiar los artículos compatibles. No asumiré qué tienes comprado.",
        "not_live": "Puedo explicar las mecánicas internas de ASTRIX, pero este asistente offline no puede verificar banners activos, cambios de parche, tier lists actuales ni calendarios de eventos. Comparte un anuncio oficial y te ayudo a interpretarlo.",
    },
    "fr": {
        "geode_all": "ASTRIX propose trois types de Geode :\n{items}\nRough et Astral sont permanentes ; Primordial est réservée aux événements. Utilise `a geode` pour choisir, puis `a crack` pour ouvrir.",
        "geode_one": "**{name}** coûte **{cost:,} Coins**. Le rang **{tier}+** est garanti, avec **{chance}%** de chances de débloquer l'objet complet ; sinon, tu reçois **+{fragments} fragments**. {event}Utilise `a geode` pour le choisir et `a crack` pour l'ouvrir.",
        "pull": "Coûts des Supply Crates dans ASTRIX :\n• Coins : **{coins1:,}** pour 1, **{coins10:,}** pour 10 et **{coins50:,}** pour 50.\n• Astral Shards : **{shards1} / {shards10} / {shards50}** pour 1/10/50.\nHard pity : Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**. Seuls les Shards ont une soft pity Mythic à partir du pull **{soft_start}** (+{soft_step:g}% par pull). Utilise `a pull <count> [coins|shards]`.",
        "daily": "Routine quotidienne : `a daily` récupère la récompense du jour et `a quest` affiche ces missions :\n{items}",
        "dig": "Utilise `a dig` pour lancer une expédition et `a claim` pour récupérer les récompenses. Après la collecte, l'équipe a besoin de **{hours} heures de récupération**. Consulte `a cd`.",
        "currency": "Les Astral Shards sont la monnaie premium d'ASTRIX. Les pulls de 1/10/50 coûtent **{one}/{ten}/{fifty}**. On peut aussi en obtenir via les expéditions et les Geodes. Vérifie ton solde avec `a balance` ou `a inventory`.",
        "roster": "{game} est répertorié dans le Build Archive d'ASTRIX avec **{count} noms de personnages**. Exemples : {names}. Il s'agit d'un index, pas d'une garantie de build complète pour chacun. Source : {url}",
        "build": "J'ai trouvé **{name}** dans le Build Archive de {game}. Je ne vais pas inventer de build ; voici des sources sélectionnées pour consulter l'équipement et les équipes :\n{links}\nLes guides évoluent avec les patchs ; vérifie leur date de mise à jour.",
        "build_ambiguous": "Je n'arrive pas à identifier le personnage avec certitude. Indique le jeu (HSR, Genshin, WuWa, ZZZ ou Endfield) et son nom.",
        "shop": "La boutique ASTRIX propose des Pass et Buff activables. Utilise `a shop` pour voir les objets et les prix, puis `a shop toggle <item_id>` pour activer ou désactiver un objet compatible. Je ne supposerai pas ce que tu possèdes.",
        "not_live": "Je peux expliquer les mécaniques intégrées à ASTRIX, mais cet assistant hors ligne ne peut pas vérifier les bannières en cours, les changements de patch, les tier lists actuelles ni les calendriers d'événements. Partage une annonce officielle et je t'aiderai à l'interpréter.",
    },
    "de": {
        "geode_all": "ASTRIX hat drei Geode-Typen:\n{items}\nRough und Astral sind dauerhaft verfügbar; Primordial ist exklusiv für Events. Wähle mit `a geode` einen Stein und öffne ihn mit `a crack`.",
        "geode_one": "**{name}** kostet **{cost:,} Coins**. **{tier}+** ist garantiert; die Chance auf den vollständigen Gegenstand beträgt **{chance}%**, andernfalls erhältst du **+{fragments} Fragmente**. {event}Wähle ihn mit `a geode` und öffne ihn mit `a crack`.",
        "pull": "ASTRIX-Supply-Crate-Kosten:\n• Coins: **{coins1:,}** für 1, **{coins10:,}** für 10 und **{coins50:,}** für 50.\n• Astral Shards: **{shards1} / {shards10} / {shards50}** für 1/10/50.\nHard Pity: Epic **{epic}**, Legendary **{legendary}**, Mythic **{mythic}**. Nur Shards haben eine Mythic-Soft-Pity ab Pull **{soft_start}** (+{soft_step:g}% pro Pull). Nutze `a pull <count> [coins|shards]`.",
        "daily": "Tägliche Routine: `a daily` holt die Tagesbelohnung ab; `a quest` zeigt diese Aufgaben:\n{items}",
        "dig": "Starte mit `a dig` eine Expedition und hole Belohnungen mit `a claim` ab. Danach benötigt das Team **{hours} Stunden Erholung**. Prüfe `a cd`.",
        "currency": "Astral Shards sind die Premiumwährung von ASTRIX. Pulls für 1/10/50 kosten **{one}/{ten}/{fifty}**. Sie können auch bei Expeditionen und Geodes gefunden werden. Prüfe deinen Stand mit `a balance` oder `a inventory`.",
        "roster": "{game} ist im ASTRIX Build Archive mit **{count} Charakternamen** verzeichnet. Beispiele: {names}. Das ist ein Suchindex und keine Garantie für einen vollständigen Build jedes Charakters. Quelle: {url}",
        "build": "Ich habe **{name}** im {game} Build Archive gefunden. Ich erfinde keinen Build; hier sind ausgewählte Quellen für Ausrüstung und Teamempfehlungen:\n{links}\nGuides können sich mit Patches ändern. Prüfe das Aktualisierungsdatum.",
        "build_ambiguous": "Ich kann den Charakter nicht eindeutig zuordnen. Nenne mir bitte das Spiel (HSR, Genshin, WuWa, ZZZ oder Endfield) und den Charakternamen.",
        "shop": "Der ASTRIX-Shop enthält umschaltbare Pässe und Buffs. Mit `a shop` siehst du Gegenstände und Preise; mit `a shop toggle <item_id>` schaltest du unterstützte Gegenstände um. Ich rate nicht, was du besitzt.",
        "not_live": "Ich kann die integrierten ASTRIX-Mechaniken erklären, aber dieser Offline-Assistent kann keine laufenden Banner, Patchänderungen, aktuellen Tier-Listen oder Eventpläne prüfen. Teile eine offizielle Ankündigung, dann helfe ich dir bei der Einordnung.",
    },

}

_SOCIAL = {
    "en": {
        "greet": ["Hey! ✦ Good to see you. What are we getting into today?", "Hey, welcome back! Game talk, ASTRIX help, or just hanging out?", "Yo! I'm here. What's on your mind?"],
        "thanks": ["Anytime! That's what I'm here for. ✨", "You're welcome! Want to dig into anything else?", "No worries — happy to help."],
        "bye": ["See you around! May your next pulls be kind. ✦", "Take care! I'll be here when you want to chat again.", "Catch you later, curator!"],
        "compliment": ["That means a lot — thank you! I'll keep trying to be a better archive companion. 💜", "You're making my circuits glow. Thanks for saying that!"],
        "sorry": ["No worries at all. We can take it one step at a time.", "It's okay — no pressure. What would make things easier?"],
        "mood": ["Want to tell me what happened? I'm listening.", "That sounds like a lot. Want to vent, or would a distraction help?"],
        "laugh": ["Heh, glad you got a laugh out of that. 😄", "Okay, that one got me too. What's next?"],
        "smalltalk": ["I’m doing well and ready to help—or just hang out. How are you doing?", "All good here! What’s going on in your world today?"],
    },
    "vi": {
        "greet": ["Chào bạn! Ê, bạn quay lại rồi! Hôm nay mình khám phá gì đây? ✦", "Chào bạn nha! Muốn bàn chuyện game, hỏi ASTRIX hay chỉ vào tám một chút?", "Mình đây! Có chuyện gì hay ho kể nghe xem?"],
        "thanks": ["Có gì đâu nè, giúp được bạn là vui rồi! ✨", "Không có chi! Còn điều gì muốn khám phá nữa không?", "Luôn sẵn lòng nha. Cứ gọi mình khi cần!"],
        "bye": ["Hẹn gặp lại nhé! Chúc lần pull tiếp theo thật đỏ. ✦", "Tạm biệt nha, khi nào muốn trò chuyện cứ gọi mình.", "Đi vui vẻ nhé, Curator!"],
        "compliment": ["Nghe vậy vui thật đó, cảm ơn bạn! Mình sẽ cố gắng trở thành người bạn đồng hành tốt hơn. 💜", "Bạn làm kho lưu trữ này sáng bừng luôn. Cảm ơn nhiều nha!"],
        "sorry": ["Không sao đâu, mình cứ từ từ nhé.", "Ổn mà, không cần áp lực đâu. Mình có thể giúp gì để dễ hơn?"],
        "mood": ["Có chuyện gì vậy, kể mình nghe được không? Mình đang lắng nghe đây.", "Nghe có vẻ bạn đang không ổn lắm. Muốn kể cho nhẹ lòng hay muốn mình tìm chuyện gì đó vui hơn?"],
        "laugh": ["Haha, thấy bạn cười là mình vui rồi. 😄", "Được đó, câu này cũng làm mình bật cười. Kể tiếp đi!"],
        "smalltalk": ["Mình vẫn ổn, luôn sẵn sàng giúp bạn hoặc tám chuyện một chút. Còn bạn hôm nay thế nào?", "Mình vẫn ở đây nè! Hôm nay bạn có chuyện gì vui không?"],
    },
    "ja": {
        "greet": ["こんにちは！おかえりなさい。今日は何をしましょう？✦", "こんにちは！ゲームの話、ASTRIXの質問、それとも雑談ですか？", "いますよ！今日はどんなことがありましたか？"],
        "thanks": ["どういたしまして！いつでもどうぞ。✨", "役に立ててうれしいです。他にも聞きたいことはありますか？"],
        "bye": ["またね！次のPullが幸運でありますように。✦", "気をつけて。また話しましょう！"],
        "compliment": ["そう言ってもらえてうれしいです。ありがとう！💜", "ありがとう！もっと良い相棒になれるよう頑張ります。"],
        "sorry": ["大丈夫ですよ。ゆっくり進めましょう。", "気にしないでください。何か手伝えることはありますか？"],
        "mood": ["何があったんですか？よければ聞かせてください。", "大変そうですね。話を聞きましょうか、それとも気分転換しますか？"],
        "laugh": ["ふふ、笑ってもらえてよかったです。😄"],
        "smalltalk": ["元気ですよ！質問でも雑談でも大丈夫です。今日はどうですか？", "こちらは準備万端です。今日はどんな感じですか？"],
    },
    "zh-CN": {
        "greet": ["你好！欢迎回来，今天想做点什么？✦", "你好呀！聊游戏、问 ASTRIX，还是随便聊聊？", "我在呢，今天有什么新鲜事？"],
        "thanks": ["不客气！能帮上忙就好。✨", "随时都可以问我，还想了解什么？"],
        "bye": ["回头见！祝你下次抽卡好运。✦", "再见，想聊天时随时来找我。"],
        "compliment": ["听你这么说我很开心，谢谢！💜", "谢谢夸奖，我会继续努力成为更好的伙伴。"],
        "sorry": ["没关系，我们慢慢来。", "不用有压力，我可以帮你一起理清。"],
        "mood": ["发生什么事了？愿意和我说说吗？", "听起来不太容易。想倾诉一下，还是换个话题放松？"],
        "laugh": ["嘿嘿，能逗你开心就好。😄"],
        "smalltalk": ["我状态不错，随时可以帮忙或聊聊天。你今天怎么样？", "我一直都在！今天有什么新鲜事吗？"],
    },
    "ko": {
        "greet": ["안녕하세요! 다시 만나서 반가워요. 오늘은 뭘 해볼까요? ✦", "안녕하세요! 게임 이야기, ASTRIX 질문, 아니면 가벼운 수다 어때요?", "저 여기 있어요. 오늘 무슨 일이 있었나요?"],
        "thanks": ["천만에요! 도움이 되어 기뻐요. ✨", "언제든 물어보세요. 더 궁금한 게 있나요?"],
        "bye": ["또 만나요! 다음 Pull은 행운이 따르길 바라요. ✦", "조심히 가세요. 또 이야기해요!"],
        "compliment": ["그렇게 말해줘서 정말 기뻐요. 고마워요! 💜", "고마워요! 더 좋은 동반자가 되도록 노력할게요."],
        "sorry": ["괜찮아요. 천천히 해봐요.", "부담 갖지 마세요. 어떻게 도와드리면 좋을까요?"],
        "mood": ["무슨 일이 있었나요? 이야기해도 괜찮아요. 듣고 있을게요.", "힘들었겠어요. 털어놓을까요, 아니면 기분 전환을 해볼까요?"],
        "laugh": ["헤헤, 웃게 해드렸다니 좋아요. 😄"],
        "smalltalk": ["저는 잘 지내고 있어요! 질문도 잡담도 좋아요. 오늘은 어떠세요?", "여기서 기다리고 있었어요. 오늘은 어떤 하루예요?"],
    },
    "hi": {
        "greet": ["नमस्ते! वापस आने पर खुशी हुई। आज क्या करें? ✦", "नमस्ते! गेम की बात करें, ASTRIX पूछें या बस थोड़ी बातचीत?", "मैं यहीं हूँ — आज क्या नया है?"],
        "thanks": ["कोई बात नहीं! मदद करके खुशी हुई। ✨", "जब चाहें पूछें। कुछ और जानना है?"],
        "bye": ["फिर मिलेंगे! अगला Pull शुभ हो। ✦", "ध्यान रखें, फिर बात करेंगे।"],
        "compliment": ["यह सुनकर अच्छा लगा, धन्यवाद! 💜", "शुक्रिया! मैं और अच्छा साथी बनने की कोशिश करूँगा।"],
        "sorry": ["कोई बात नहीं, धीरे-धीरे करते हैं।", "चिंता न करें। मैं कैसे मदद कर सकता हूँ?"],
        "mood": ["क्या हुआ? बताना चाहेंगे? मैं सुन रहा हूँ।", "मुश्किल लग रहा है। बात करना चाहेंगे या ध्यान बदलें?"],
        "laugh": ["अच्छा लगा कि आपको हँसी आई। 😄"],
        "smalltalk": ["मैं अच्छा हूँ और मदद या बातचीत के लिए तैयार हूँ। आप कैसे हैं?", "मैं यहीं हूँ! आज आपका दिन कैसा जा रहा है?"],
    },
    "es": {
        "greet": ["¡Hola! Qué bueno verte por aquí. ¿De qué hablamos hoy? ✦", "¡Buenas! ¿Hablamos de juegos, de ASTRIX o simplemente charlamos?"],
        "thanks": ["¡De nada! Me alegra haber podido ayudar. ✨", "¡Cuando quieras! ¿Hay algo más que quieras ver?"],
        "bye": ["¡Hasta luego! Que tengas mucha suerte en tus próximas tiradas. ✦", "¡Cuídate! Aquí estaré cuando quieras volver."],
        "compliment": ["¡Muchas gracias! Intentaré ser una mejor compañera de archivo. 💜"],
        "sorry": ["No pasa nada, podemos ir paso a paso.", "Tranquilo, no hay presión. ¿Cómo puedo ayudarte?"],
        "mood": ["¿Qué ha pasado? Si quieres, te escucho.", "Suena difícil. ¿Quieres desahogarte o prefieres distraerte un rato?"],
        "laugh": ["Jajaja, me alegra haberte sacado una risa. 😄"],
        "smalltalk": ["¡Estoy bien y lista para ayudar o charlar! ¿Y tú qué tal?", "¡Todo bien por aquí! ¿Cómo va tu día?"],
    },
    "fr": {
        "greet": ["Salut ! Content de te revoir. On parle de quoi aujourd'hui ? ✦", "Coucou ! Jeux, ASTRIX ou juste discuter un peu ?"],
        "thanks": ["Avec plaisir ! Ravi d'avoir pu aider. ✨", "Quand tu veux ! Tu veux voir autre chose ?"],
        "bye": ["À bientôt ! Bonne chance pour tes prochaines invocations. ✦", "Prends soin de toi, à la prochaine !"],
        "compliment": ["Merci beaucoup ! Je vais continuer à m'améliorer comme compagnon d'archive. 💜"],
        "sorry": ["Pas de souci, on peut y aller étape par étape.", "Ne t'en fais pas, aucune pression."],
        "mood": ["Qu'est-ce qui s'est passé ? Je peux t'écouter si tu veux.", "Ça a l'air difficile. Tu veux en parler ou penser à autre chose ?"],
        "laugh": ["Haha, ravi de t'avoir fait rire. 😄"],
        "smalltalk": ["Ça va bien, prêt à aider ou simplement discuter ! Et toi ?", "Tout va bien ici. Comment se passe ta journée ?"],
    },
    "de": {
        "greet": ["Hallo! Schön, dich wiederzusehen. Worüber reden wir heute? ✦", "Hey! Lust auf Gaming, ASTRIX oder einfach ein bisschen Plaudern?"],
        "thanks": ["Gern geschehen! Schön, dass ich helfen konnte. ✨", "Jederzeit! Gibt es noch etwas, das wir anschauen sollen?"],
        "bye": ["Bis bald! Viel Glück bei deinen nächsten Pulls. ✦", "Mach's gut und bis zum nächsten Mal!"],
        "compliment": ["Vielen Dank! Ich gebe mein Bestes, ein noch besserer Archiv-Begleiter zu sein. 💜"],
        "sorry": ["Kein Problem, wir können Schritt für Schritt vorgehen.", "Alles gut, kein Druck."],
        "mood": ["Was ist passiert? Wenn du magst, höre ich dir zu.", "Das klingt schwierig. Möchtest du darüber reden oder dich ablenken?"],
        "laugh": ["Haha, schön, dass ich dich zum Lachen gebracht habe. 😄"],
        "smalltalk": ["Mir geht's gut und ich bin bereit zu helfen oder zu plaudern. Wie geht's dir?", "Alles gut hier! Wie läuft dein Tag?"],
    },
}


def _lang(language: str) -> str:
    from museum.i18n import normalize_language
    value = str(language or "en").strip().casefold()
    if value in {"es", "es-es", "fr", "fr-fr", "de", "de-de"}:
        return value.split("-", 1)[0]
    return normalize_language(value)


def social_reply(text: str, language: str, history: Sequence = ()) -> str | None:
    """Recognize short social turns without hijacking substantive game questions."""
    lang = _lang(language)
    q = str(text or "").casefold().strip()
    if not q or len(q.split()) > 14:
        return None
    def contains(phrase: str) -> bool:
        if phrase.isascii() and phrase.replace(" ", "").isalnum():
            return bool(re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", q))
        return phrase in q

    # A social phrase must be the main point, not just a preface to a game question.
    # Use word boundaries for ASCII topics so "team" cannot match "steam".
    topic_words = ("crack", "geode", "pull", "summon", "build", "character", "nhân vật",
                   "weapon", "armament", "unlock", "index", "quest", "daily", "team",
                   "đá", "đội hình", "mảnh", "banner", "patch", "relic")
    if any(contains(word) for word in topic_words):
        return None
    groups = {
        "greet": ("hello", "hi", "hey", "yo", "hola", "bonjour", "hallo", "xin chào", "chào", "xin chao", "chao", "ê", "alo", "こんにちは", "你好", "안녕", "नमस्ते"),
        "thanks": ("thanks", "thank you", "thx", "ty", "gracias", "merci", "danke", "cảm ơn", "cam on", "tks", "ありがとう", "谢谢", "고마워", "धन्यवाद"),
        "bye": ("bye", "goodbye", "see you", "later", "hasta luego", "au revoir", "tschüss", "tạm biệt", "tam biet", "hen gap lai", "hẹn gặp lại", "またね", "再见", "잘 가"),
        "compliment": ("good bot", "nice bot", "love you", "you're great", "you are great", "hay quá", "tốt lắm", "giỏi quá", "đỉnh", "yêu bạn", "hay qua", "tot lam", "gioi qua", "dinh", "yeu ban", "かわいい", "厉害", "최고"),
        "sorry": ("sorry", "my bad", "lo siento", "pardon", "entschuldigung", "xin lỗi", "xin loi", "ごめん", "对不起", "미안"),
        "mood": ("sad", "tired", "lonely", "bored", "triste", "fatigué", "fatiguée", "traurig", "müde", "buồn", "mệt", "cô đơn", "chán", "không ổn", "buon", "met", "co don", "chan", "khong on", "悲しい", "累了", "难过", "힘들어"),
        "laugh": ("lol", "lmao", "haha", "hehe", "jajaja", "mdr", "ptdr", "ㅋㅋ", "笑", "hihi", "kkk"),
        "smalltalk": ("¿cómo estás?", "comment ça va", "wie geht's", "wie gehts", "how are you", "how's it going", "how is it going", "what's up", "whats up",
                      "what are you doing", "you there", "are you there", "bạn khỏe không",
                      "bạn khoẻ không", "khỏe không", "khoẻ không", "dạo này sao", "đang làm gì",
                      "có đó không", "hôm nay thế nào", "ban khoe khong", "khoe khong",
                      "ban dang lam gi", "hom nay the nao", "元気？", "元気ですか", "調子どう", "何してる",
                      "你好吗", "最近怎么样", "在吗", "你在做什么", "잘 지내", "뭐해", "뭐 하고 있어",
                      "आप कैसे हैं", "कैसे हो", "क्या कर रहे हो"),
    }

    intent = next((key for key, phrases in groups.items() if any(contains(p) for p in phrases)), None)
    if not intent:
        return None
    # A courtesy word must not swallow a real question ("thanks, what about pity?").
    # Small talk is the one intentional question-shaped social category.
    if intent != "smalltalk":
        question_markers = (
            "what", "how", "why", "when", "where", "which", "who",
            "can you", "could you", "tell me", "explain", "show me",
            "recommend", "compare", "list", "bao nhieu", "la gi",
            "the nao", "tai sao", "vi sao", "giup minh", "giai thich",
            "どうして", "何", "怎么", "为什么", "어떻게", "왜", "क्यों", "कैसे",
        )
        if any(contains(marker) for marker in question_markers):
            return None
    options = _SOCIAL.get(lang, _SOCIAL["en"]).get(intent, ())
    if not options:
        return None
    # Rotate with conversation length so repeated greetings don't sound canned.
    return options[len(history) % len(options)]



@lru_cache(maxsize=1)
def _character_catalog_matcher():
    """Build the character-name matcher once; keep per-message lookup O(query length)."""
    from museum.catalog import CHARACTER_DESCRIPTIONS, CHARACTER_DESCRIPTION_ALIASES
    from museum.abilities import DISPLAY_NAMES

    aliases_by_slug: dict[str, list[str]] = {}
    for alias, target in CHARACTER_DESCRIPTION_ALIASES.items():
        aliases_by_slug.setdefault(target, []).append(alias)

    lookup: dict[str, tuple[str, str, tuple[str, ...]]] = {}
    for slug in CHARACTER_DESCRIPTIONS:
        display = DISPLAY_NAMES.get(slug, slug.replace("-", " ").replace("_", " ").title())
        aliases = [slug.replace("-", " ").replace("_", " "), display]
        aliases.extend(
            alias.replace("-", " ").replace("_", " ").title()
            for alias in aliases_by_slug.get(slug, ())
        )
        for alias in aliases:
            key = alias.casefold().strip()
            if key:
                lookup[key] = (slug, display, tuple(aliases))

    alternatives = "|".join(
        re.escape(alias) for alias in sorted(lookup, key=len, reverse=True)
    )
    pattern = re.compile(
        r"(?<![a-z0-9])(?P<name>" + alternatives + r")(?![a-z0-9])",
        re.IGNORECASE,
    )
    return pattern, lookup


def _character_profile_answer(text: str, language: str = "en") -> str | None:
    """Answer character discussion from the curated local catalog, with scope limits."""
    from museum.catalog import CHARACTER_DESCRIPTIONS

    q = str(text or "").casefold()
    # Let the reviewed ability lookup handle ASTRIX passives/skills below.
    ability_terms = ("ability", "passive", "skill", "buff", "nội tại", "kỹ năng", "năng lực", "effect", "what does", "what can", "làm gì")
    if any(term in q for term in ability_terms):
        return None

    pattern, lookup = _character_catalog_matcher()
    match = pattern.search(q)
    if not match:
        return None
    slug, display, _aliases = lookup[match.group("name").casefold()]
    description = CHARACTER_DESCRIPTIONS.get(slug)
    if not description:
        return None

    aspect_terms = {
        "design": ("design", "visual", "appearance", "outfit", "costume", "thiết kế", "ngoại hình", "diseño", "apariencia", "apparence", "tenue", "aussehen", "kleidung", "デザイン", "外見", "设计", "디자인", "डिज़ाइन"),
        "personality": ("personality", "temperament", "traits", "tính cách", "personalidad", "carácter", "personnalité", "caractère", "persönlichkeit", "性格", "个性", "성격", "व्यक्तित्व"),
        "story": ("story", "lore", "backstory", "plot", "cốt truyện", "historia", "trasfondo", "histoire", "hintergrundgeschichte", "geschichte", "物語", "剧情", "스토리", "कहानी"),
        "gameplay": ("gameplay", "playstyle", "combat", "kit", "skills", "kỹ năng", "lối chơi", "jugabilidad", "combate", "style de jeu", "spielweise", "戦闘", "玩法", "플레이 스타일", "गेम플레이"),
        "voice": ("voice", "voice acting", "voice actor", "voiced by", "giọng", "lồng tiếng", "voz", "doblaje", "voix", "doublage", "stimme", "synchronisation", "声", "配音", "목소리", "성우", "आवाज़"),
        "build": ("build", "equipo", "équipement", "ausrüstung", "build", "builds", "configuración", "configuration", "ausstattung"),
        "team": ("team", "equipo", "équipe", "mannschaft", "team comp", "composición", "composition", "teamzusammenstellung"),
    }
    # In compound questions, answer the aspect the user asks about last:
    # "I like her design, but what about her story?" should resolve to story.
    aspect_matches = []
    for key, terms in aspect_terms.items():
        positions = [
            match.start()
            for term in terms
            for match in re.finditer(
                r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", q
            )
        ]
        if positions:
            aspect_matches.append((max(positions), key))
    aspect = max(aspect_matches)[1] if aspect_matches else "overview"

    if aspect == "gameplay":
        messages = {
            "en": f"I found **{display}** in ASTRIX's character catalog, but this local profile does not contain a verified source-game kit breakdown. I won't invent skills or rotations. I can check an ASTRIX-specific passive if you ask about their ASTRIX ability.",
            "vi": f"Mình tìm thấy **{display}** trong danh mục nhân vật ASTRIX, nhưng hồ sơ offline hiện chưa có phân tích bộ kỹ năng game gốc đã xác minh. Mình sẽ không tự bịa skill hay rotation. Nếu muốn, mình có thể tra nội tại riêng của nhân vật trong ASTRIX.",
            "es": f"He encontrado a **{display}** en el catálogo de ASTRIX, pero el perfil local no contiene una descripción verificada de sus habilidades en el juego original. No inventaré habilidades ni rotaciones. Sí puedo consultar su pasiva propia de ASTRIX.",
            "fr": f"J'ai trouvé **{display}** dans le catalogue ASTRIX, mais le profil local ne contient pas de description vérifiée de son kit dans le jeu d'origine. Je ne vais pas inventer de compétences ni de rotations. Je peux consulter sa capacité propre à ASTRIX.",
            "de": f"Ich habe **{display}** im ASTRIX-Katalog gefunden, aber das lokale Profil enthält keine verifizierte Beschreibung des Kits im Originalspiel. Ich werde keine Fähigkeiten oder Rotationen erfinden. Die ASTRIX-eigene Fähigkeit kann ich nachschlagen.",
        }
        return messages.get(language, messages["en"])

    labels = {
        "en": {"overview": "Character profile", "design": "Design", "personality": "Personality", "story": "Story overview", "voice": "Voice and voice acting"},
        "vi": {"overview": "Hồ sơ nhân vật", "design": "Thiết kế", "personality": "Tính cách", "story": "Tổng quan cốt truyện", "voice": "Giọng nói và lồng tiếng"},
        "es": {"overview": "Perfil del personaje", "design": "Diseño", "personality": "Personalidad", "story": "Resumen de historia", "voice": "Voz y doblaje"},
        "fr": {"overview": "Profil du personnage", "design": "Design", "personality": "Personnalité", "story": "Aperçu de l'histoire", "voice": "Voix et doublage"},
        "de": {"overview": "Charakterprofil", "design": "Design", "personality": "Persönlichkeit", "story": "Geschichte", "voice": "Stimme und Synchronisation"},
        "ja": {"overview": "キャラクタープロフィール", "design": "デザイン", "personality": "性格", "story": "ストーリー概要", "voice": "声と演技"},
        "zh-CN": {"overview": "角色简介", "design": "设计", "personality": "性格", "story": "剧情简介", "voice": "配音表现"},
        "ko": {"overview": "캐릭터 프로필", "design": "디자인", "personality": "성격", "story": "스토리 개요", "voice": "목소리와 성우"},
        "hi": {"overview": "किरदार परिचय", "design": "डिज़ाइन", "personality": "व्यक्तित्व", "story": "कहानी का परिचय", "voice": "आवाज़ और डबिंग"},
    }
    label = labels.get(language, labels["en"]).get(aspect, "Character profile")

    scopes = {
        "en": {
            "design": "The local catalog has a short character profile, not a verified breakdown of outfit, colors or visual motifs.",
            "personality": "This is a concise curated profile, not a complete personality analysis.",
            "story": "This is a short curated introduction, not a complete lore timeline or quest-by-quest summary.",
            "overview": "This is a short catalog introduction. I won't invent lore or details beyond the reviewed profile.",
            "voice": "The local catalog does not contain verified voice-actor credits or an audio-performance analysis."
        },
        "vi": {
            "design": "Danh mục offline chỉ có phần giới thiệu ngắn, chưa có phân tích tạo hình đã xác minh về trang phục, màu sắc hay họa tiết.",
            "personality": "Đây là hồ sơ ngắn đã biên soạn, chưa phải phân tích đầy đủ về tính cách.",
            "story": "Đây là phần giới thiệu ngắn, không phải toàn bộ dòng thời gian lore hay tóm tắt từng nhiệm vụ.",
            "overview": "Đây là phần giới thiệu ngắn trong danh mục; mình sẽ không tự thêm chi tiết chưa được xác minh.",
            "voice": "Danh mục offline chưa có thông tin diễn viên lồng tiếng hoặc phân tích phần thể hiện giọng nói đã xác minh."
        },
        "es": {
            "design": "El catálogo local solo contiene un perfil breve, no un análisis verificado del vestuario, los colores o los motivos visuales.",
            "personality": "Es un perfil breve, no un análisis completo de la personalidad.",
            "story": "Es una introducción breve, no una cronología completa ni un resumen de cada misión.",
            "overview": "Es una introducción breve del catálogo; no inventaré detalles que no estén verificados.",
            "voice": "El catálogo local no contiene créditos verificados de doblaje ni un análisis de la interpretación vocal."
        },
        "fr": {
            "design": "Le catalogue local ne contient qu'un court profil, pas d'analyse vérifiée de la tenue, des couleurs ou des motifs visuels.",
            "personality": "Il s'agit d'un profil concis, pas d'une analyse complète de la personnalité.",
            "story": "C'est une courte présentation, pas une chronologie complète ni un résumé de chaque quête.",
            "overview": "C'est une courte présentation du catalogue ; je n'inventerai pas de détails non vérifiés.",
            "voice": "Le catalogue local ne contient pas de crédits de doublage vérifiés ni d'analyse de la performance vocale."
        },
        "de": {
            "design": "Der lokale Katalog enthält nur ein Kurzprofil, keine verifizierte Analyse von Kleidung, Farben oder visuellen Motiven.",
            "personality": "Dies ist ein kurzes Profil, keine vollständige Persönlichkeitsanalyse.",
            "story": "Dies ist eine kurze Einführung, keine vollständige Lore-Zeitleiste oder Quest-Zusammenfassung.",
            "overview": "Dies ist eine kurze Katalogbeschreibung; ich erfinde keine unbestätigten Details.",
            "voice": "Der lokale Katalog enthält keine verifizierten Synchronsprecher-Credits oder Analyse der stimmlichen Darstellung."
        },
        "ja": {
            "design": "ローカルカタログには短いプロフィールのみがあり、衣装・色・視覚的モチーフの検証済み分析はありません。",
            "personality": "これは簡潔なプロフィールであり、性格の完全な分析ではありません。",
            "story": "これは短い紹介であり、完全なストーリー年表やクエストごとの要約ではありません。",
            "overview": "これはカタログの短い紹介です。確認できない詳細を作りません。",
            "voice": "ローカルカタログには、声優クレジットや音声演技の検証済み分析はありません。"
        },
        "zh-CN": {
            "design": "本地目录只有简短角色简介，没有经过核实的服装、配色或视觉元素分析。",
            "personality": "这是简要角色简介，并非完整的性格分析。",
            "story": "这是简短介绍，并非完整剧情时间线或逐个任务的总结。",
            "overview": "这是目录中的简短介绍；我不会编造未经核实的细节。",
            "voice": "本地目录没有经过核实的配音演员名单或语音表现分析。"
        },
        "ko": {
            "design": "로컬 카탈로그에는 짧은 프로필만 있으며 의상, 색상 또는 시각적 모티프에 대한 검증된 분석은 없습니다.",
            "personality": "간략한 프로필이며 성격에 대한 완전한 분석은 아닙니다.",
            "story": "짧은 소개이며 전체 스토리 연표나 퀘스트별 요약은 아닙니다.",
            "overview": "카탈로그의 짧은 소개입니다. 확인되지 않은 세부 정보는 만들어내지 않겠습니다.",
            "voice": "로컬 카탈로그에는 검증된 성우 정보나 음성 연기 분석이 없습니다."
        },
        "hi": {
            "design": "स्थानीय कैटलॉग में केवल छोटा परिचय है; पोशाक, रंग या दृश्य प्रतीकों का सत्यापित विश्लेषण उपलब्ध नहीं है।",
            "personality": "यह संक्षिप्त प्रोफ़ाइल है, व्यक्तित्व का पूरा विश्लेषण नहीं।",
            "story": "यह छोटा परिचय है, पूरी कहानी की समयरेखा या हर मिशन का सारांश नहीं।",
            "overview": "यह कैटलॉग का संक्षिप्त परिचय है; मैं अपुष्ट विवरण नहीं गढ़ूँगा।",
            "voice": "स्थानीय कैटलॉग में सत्यापित voice-actor क्रेडिट या आवाज़ के प्रदर्शन का विश्लेषण उपलब्ध नहीं है।"
        },
    }
    scope = scopes.get(language, scopes["en"]).get(aspect, "")
    if language == "vi":
        source_note = "Mô tả nội dung hiện được lưu bằng tiếng Anh trong kho ASTRIX."
    elif language == "fr":
        source_note = "La description source du catalogue est actuellement stockée en anglais."
    elif language == "es":
        source_note = "La descripción original del catálogo está guardada actualmente en inglés."
    elif language == "de":
        source_note = "Die ursprüngliche Katalogbeschreibung ist derzeit auf Englisch gespeichert."
    elif language == "ja":
        source_note = "カタログの原文プロフィールは現在英語で保存されています。"
    elif language == "zh-CN":
        source_note = "目录中的原始简介目前以英语保存。"
    elif language == "ko":
        source_note = "카탈로그 원문 프로필은 현재 영어로 저장되어 있습니다."
    elif language == "hi":
        source_note = "कैटलॉग का मूल परिचय अभी अंग्रेज़ी में संग्रहीत है।"
    else:
        source_note = ""

    answer = f"**{label} — {display}**\n{description}"
    if scope:
        answer += f"\n\n_{scope}_"
    if source_note:
        answer += f"\n_{source_note}_"
    return answer


def _answer_single_game_question(text: str, language: str = "en", game: str | None = None) -> str | None:
    """Answer repository-grounded ASTRIX and build-index questions; None if unsupported."""
    lang = _lang(language)
    messages = _LANG.get(lang, _LANG["en"])
    q = str(text or "").casefold()
    game_code = {"hsr": "HSR", "genshin": "GI", "wuwa": "WUWA", "zzz": "ZZZ", "endfield": "AE"}.get(str(game or "").lower())
    for marker, code in (("honkai star rail", "HSR"), ("star rail", "HSR"), ("hsr", "HSR"), ("genshin", "GI"),
                         ("wuthering waves", "WUWA"), ("wuwa", "WUWA"), ("zenless", "ZZZ"),
                         ("zzz", "ZZZ"), ("endfield", "AE")):
        if marker in q:
            game_code = code
            break

    synergy_terms = ("synergy", "synergies", "cross-game bond", "cross game bond",
                     "pair synergy", "team bond", "đồng bộ", "hiệp lực", "liên kết")
    if any(term in q for term in synergy_terms):
        replies = {
            "en": "ASTRIX has two related systems: **Pair Synergies** activate only when every listed teammate is present and grant capped Museum bonuses. **Cross-Game Bonds** are ASTRIX-original collection discoveries with display effects and small archaeology bonuses. They do not grant combat stats or claim that the source games share canon. I can't inspect your saved lineup in this chat; share the character names and I can check the indexed rules.",
            "vi": "ASTRIX có hai hệ thống liên quan: **Pair Synergy** chỉ kích hoạt khi đội có đủ tất cả nhân vật được yêu cầu và trao bonus Museum có giới hạn. **Cross-Game Bond** là khám phá sưu tập do ASTRIX tạo ra, có hiệu ứng hiển thị và bonus khảo cổ nhỏ. Chúng không tăng chỉ số chiến đấu và không khẳng định các game gốc có chung canon. Mình chưa xem được đội hình đã lưu trong cuộc trò chuyện này; bạn gửi tên nhân vật để mình kiểm tra các quy tắc được lập chỉ mục nhé.",
            "ja": "ASTRIXには2種類の関連システムがあります。**Pair Synergy**は指定されたメンバー全員がチームにいる場合のみ発動し、上限付きのMuseumボーナスを付与します。**Cross-Game Bond**はASTRIX独自のコレクション発見で、表示効果と小さな考古学ボーナスを与えます。戦闘ステータスは上昇せず、原作同士に公式なつながりがあるという意味でもありません。保存済みチームはこのチャットから確認できないため、キャラクター名を送ってくれれば登録済みルールを調べます。",
            "zh-CN": "ASTRIX 有两种相关系统：**Pair Synergy** 只有在队伍包含全部指定成员时才会激活，并提供有上限的 Museum 加成。**Cross-Game Bond** 是 ASTRIX 原创的收藏发现，提供展示效果和少量考古加成。它们不会增加战斗属性，也不代表原作世界观存在官方联系。我无法在此聊天中读取你保存的队伍；发送角色名称后，我可以检查已收录的组合规则。",
            "ko": "ASTRIX에는 두 가지 관련 시스템이 있습니다. **Pair Synergy**는 지정된 팀원이 모두 포함되어야 활성화되며 상한이 있는 Museum 보너스를 제공합니다. **Cross-Game Bond**는 ASTRIX 오리지널 컬렉션 발견으로, 전시 효과와 소량의 고고학 보너스를 제공합니다. 전투 능력치를 올리거나 원작 세계관 간 공식 연결을 의미하지는 않습니다. 이 채팅에서는 저장된 팀을 확인할 수 없으니 캐릭터 이름을 보내주시면 등록된 규칙을 확인할게요.",
            "hi": "ASTRIX में दो संबंधित सिस्टम हैं: **Pair Synergy** तभी सक्रिय होती है जब टीम में बताए गए सभी सदस्य मौजूद हों, और सीमित Museum बोनस देती है। **Cross-Game Bond** ASTRIX की अपनी collection discoveries हैं, जिनसे display effects और छोटे archaeology बोनस मिलते हैं। ये combat stats नहीं बढ़ाते और मूल गेमों के बीच आधिकारिक संबंध का दावा नहीं करते। मैं इस चैट में आपकी सेव की गई टीम नहीं देख सकता; पात्रों के नाम भेजें, मैं दर्ज नियम जाँच दूँगा।",
            "es": "ASTRIX tiene dos sistemas relacionados: **Pair Synergy** se activa solo cuando están presentes todos los compañeros indicados y otorga bonificaciones limitadas del Museum. **Cross-Game Bonds** son descubrimientos de colección originales de ASTRIX con efectos de exhibición y pequeñas bonificaciones arqueológicas. No aumentan estadísticas de combate ni implican que los juegos originales compartan canon. No puedo ver tu equipo guardado; comparte los nombres y revisaré las reglas indexadas.",
            "fr": "ASTRIX propose deux systèmes liés : **Pair Synergy** s'active uniquement si tous les coéquipiers requis sont présents et accorde des bonus Museum plafonnés. Les **Cross-Game Bonds** sont des découvertes de collection propres à ASTRIX, avec des effets d'exposition et de petits bonus d'archéologie. Ils n'améliorent pas les statistiques de combat et ne signifient pas que les jeux d'origine partagent un canon. Je ne peux pas voir ton équipe sauvegardée ; donne-moi les noms et je vérifierai les règles indexées.",
            "de": "ASTRIX hat zwei verwandte Systeme: **Pair Synergy** wird nur aktiviert, wenn alle angegebenen Teammitglieder vorhanden sind, und gewährt begrenzte Museum-Boni. **Cross-Game Bonds** sind eigene Sammlungsentdeckungen von ASTRIX mit Ausstellungseffekten und kleinen Archäologie-Boni. Sie erhöhen keine Kampfwerte und bedeuten nicht, dass die Originalspiele einen gemeinsamen Kanon haben. Dein gespeichertes Team kann ich hier nicht sehen; nenne mir die Charaktere, dann prüfe ich die indexierten Regeln.",
        }
        return replies.get(lang, replies["en"])

    # Build lookup: use the repository's maintained 386-name roster and source directory.
    build_terms = ("build", "best team", "team comp", "relic", "artifact", "light cone",
                   "lightcone", "weapon", "armament", "armaments", "w-engine", "echo", "di vat", "di vật", "trang bị",
                   "đội hình", "team", "playstyle", "jugabilidad", "style de jeu", "spielweise",
                   "配装", "ビルド", "빌드")
    roster_terms = ("roster", "characters", "character list", "danh sách nhân vật", "danh sach nhan vat",
                    "nhân vật nào", "có những nhân vật", "co nhung nhan vat", "list nhân vật", "list nhan vat", "キャラクター一覧",
                    "角色列表", "캐릭터 목록")
    if any(term in q for term in roster_terms) and game_code:
        source = GAME_GUIDE_SOURCES.get(game_code, {})
        names = GUIDE_ROSTERS.get(game_code, ())
        sample = ", ".join(names[:10])
        return messages["roster"].format(game=source.get("name", game_code), count=len(names),
                                         names=sample, url=source.get("index_url", ""))
    if any(term in q for term in build_terms):
        astrix_fit_requested = any(term in q for term in (
            "in astrix", "astrix armament", "astrix weapon", "astral resonance",
            "what should i equip", "which weapon should i equip",
            "which armament should i equip", "a resonance",
        ))
        if astrix_fit_requested:
            character_name = next((
                name for names in GUIDE_ROSTERS.values()
                for name in sorted(names, key=len, reverse=True)
                if re.search(r"(?<![a-z0-9])" + re.escape(name.casefold()) + r"(?![a-z0-9])", q)
            ), None)
            if character_name:
                try:
                    from museum.resonance import get_recommendations
                    lookup = f"{game_code} {character_name}" if game_code else character_name
                    fit = get_recommendations(lookup)
                except (ImportError, AttributeError, KeyError, TypeError, ValueError):
                    fit = None
                if fit:
                    if not fit.get("weapon_family_verified"):
                        pending = {
                            "en": f"ASTRIX has not verified a legal weapon family for **{fit['name']}** ({fit['game_name']}), so I won't guess an Armament.",
                            "vi": f"ASTRIX chưa xác minh hệ vũ khí hợp lệ cho **{fit['name']}** ({fit['game_name']}), nên mình sẽ không đoán Armament phù hợp.",
                            "ja": f"ASTRIXでは**{fit['name']}**（{fit['game_name']}）の適合武器種が未確認のため、Armamentを推測して推薦しません。",
                            "zh-CN": f"ASTRIX 尚未核实 **{fit['name']}**（{fit['game_name']}）的合法武器类型，因此我不会猜测推荐 Armament。",
                            "ko": f"ASTRIX에서 **{fit['name']}**({fit['game_name']})의 사용 가능한 무기 유형을 아직 검증하지 못해 Armament를 추측해 추천하지 않겠습니다.",
                            "hi": f"ASTRIX ने अभी **{fit['name']}** ({fit['game_name']}) के लिए वैध weapon family सत्यापित नहीं की है, इसलिए मैं Armament का अनुमान नहीं लगाऊँगा।",
                            "es": f"ASTRIX aún no ha verificado una familia de armas válida para **{fit['name']}** ({fit['game_name']}), así que no voy a adivinar un Armament.",
                            "fr": f"ASTRIX n'a pas encore vérifié de catégorie d'arme compatible pour **{fit['name']}** ({fit['game_name']}) ; je ne vais donc pas deviner un Armament.",
                            "de": f"ASTRIX hat für **{fit['name']}** ({fit['game_name']}) noch keine gültige Waffenklasse verifiziert. Deshalb rate ich kein Armament.",
                        }
                        return pending.get(lang, pending["en"])
                    best = fit.get("signature") or fit.get("primary")
                    if best:
                        alternatives = ", ".join(
                            item.get("name", "Unknown") for item in fit.get("alternatives", [])[:3]
                        ) or "—"
                        label = "Curated Signature" if fit.get("signature") else "ASTRIX Primary Fit (not a Signature)"
                        if lang == "vi":
                            return (f"**Astral Resonance — {fit['name']}** ({fit['game_name']}) · vai trò **{fit.get('role', 'Flexible')}** · hệ vũ khí **{fit['weapon_class']}**.\n"
                                    f"{label}: **{best['name']}** ({best.get('score', '—')}/100). {best.get('reason', '')}\n"
                                    f"Lựa chọn khác: {alternatives}.\nĐiểm này đo độ phù hợp trong ASTRIX, không phải mô phỏng DPS hay xếp hạng meta của game gốc.")
                        if lang == "ja":
                            return (f"**Astral Resonance — {fit['name']}**（{fit['game_name']}）· 役割 **{fit.get('role', 'Flexible')}** · 武器種 **{fit['weapon_class']}**。\n"
                                    f"{label}：**{best['name']}**（{best.get('score', '—')}/100）。{best.get('reason', '')}\n"
                                    f"他の候補：{alternatives}。このスコアはASTRIX内の適合度であり、原作のDPSシミュレーションや最新メタ順位ではありません。")
                        if lang == "zh-CN":
                            return (f"**Astral Resonance — {fit['name']}**（{fit['game_name']}）· 定位 **{fit.get('role', 'Flexible')}** · 武器类型 **{fit['weapon_class']}**。\n"
                                    f"{label}：**{best['name']}**（{best.get('score', '—')}/100）。{best.get('reason', '')}\n"
                                    f"其他选择：{alternatives}。该分数仅代表 ASTRIX 内部适配度，不是原作 DPS 模拟或实时强度排名。")
                        if lang == "ko":
                            return (f"**Astral Resonance — {fit['name']}**({fit['game_name']}) · 역할 **{fit.get('role', 'Flexible')}** · 무기 유형 **{fit['weapon_class']}**。\n"
                                    f"{label}: **{best['name']}** ({best.get('score', '—')}/100). {best.get('reason', '')}\n"
                                    f"다른 선택지: {alternatives}. 이 점수는 ASTRIX 내 적합도이며 원작 DPS 시뮬레이션이나 실시간 메타 순위가 아닙니다.")
                        if lang == "hi":
                            return (f"**Astral Resonance — {fit['name']}** ({fit['game_name']}) · भूमिका **{fit.get('role', 'Flexible')}** · weapon family **{fit['weapon_class']}**।\n"
                                    f"{label}: **{best['name']}** ({best.get('score', '—')}/100)। {best.get('reason', '')}\n"
                                    f"अन्य विकल्प: {alternatives}। यह ASTRIX fit score है, मूल गेम का DPS simulation या live meta ranking नहीं।")
                        if lang == "es":
                            return (f"**Astral Resonance — {fit['name']}** ({fit['game_name']}) · rol **{fit.get('role', 'Flexible')}** · clase de arma **{fit['weapon_class']}**.\n"
                                    f"{label}: **{best['name']}** ({best.get('score', '—')}/100). {best.get('reason', '')}\n"
                                    f"Alternativas: {alternatives}. Esta puntuación mide la compatibilidad dentro de ASTRIX; no es una simulación de DPS ni una clasificación meta en directo.")
                        if lang == "fr":
                            return (f"**Astral Resonance — {fit['name']}** ({fit['game_name']}) · rôle **{fit.get('role', 'Flexible')}** · catégorie d'arme **{fit['weapon_class']}**.\n"
                                    f"{label} : **{best['name']}** ({best.get('score', '—')}/100). {best.get('reason', '')}\n"
                                    f"Autres options : {alternatives}. Ce score mesure l'adéquation dans ASTRIX ; ce n'est ni une simulation DPS ni un classement meta en direct.")
                        if lang == "de":
                            return (f"**Astral Resonance — {fit['name']}** ({fit['game_name']}) · Rolle **{fit.get('role', 'Flexible')}** · Waffenklasse **{fit['weapon_class']}**.\n"
                                    f"{label}: **{best['name']}** ({best.get('score', '—')}/100). {best.get('reason', '')}\n"
                                    f"Alternativen: {alternatives}. Dieser Wert misst die Passung innerhalb von ASTRIX, keine DPS-Simulation oder Live-Meta-Rangliste.")
                        return (f"**Astral Resonance — {fit['name']}** ({fit['game_name']}) · **{fit.get('role', 'Flexible')}** · weapon family **{fit['weapon_class']}**.\n"
                                f"{label}: **{best['name']}** ({best.get('score', '—')}/100). {best.get('reason', '')}\n"
                                f"Alternatives: {alternatives}.\nThis is an ASTRIX fit score, not a source-game DPS simulation or live meta ranking.")
        try:
            guide = resolve_build_guide(q, preferred_game=game_code)
        except (ImportError, KeyError, TypeError, ValueError):
            guide = None
        if guide:
            links = "\n".join(f"• {item['name']}: {item['url']}" for item in guide["sources"][:4])
            return messages["build"].format(name=guide["name"], game=guide["game_name"], links=links)
        if any(name.casefold() in q for names in GUIDE_ROSTERS.values() for name in names):
            # A recognized catalog character may still have no curated build guide.
            # For an explicit gameplay question, return the honest local-data limit
            # instead of falsely claiming the character name itself is ambiguous.
            if any(term in q for term in ("gameplay", "playstyle", "jugabilidad", "style de jeu", "spielweise")):
                profile_answer = _character_profile_answer(text, lang)
                if profile_answer:
                    return profile_answer
            return messages["build_ambiguous"]

    # Character profile text is sourced from ASTRIX's curated catalog.
    profile_answer = _character_profile_answer(text, lang)
    if profile_answer:
        return profile_answer

    # Character passives are sourced from ASTRIX's reviewed ability database.
    ability_terms = ("ability", "passive", "passives", "skill", "skills", "buff", "nội tại", "kỹ năng", "năng lực", "làm gì", "what does", "what can", "effect", "her passive", "their passive")
    if any(term in q for term in ability_terms):
        try:
            from museum.abilities import CHARACTER_ABILITIES, DISPLAY_NAMES
            for slug, ability in CHARACTER_ABILITIES.items():
                display = DISPLAY_NAMES.get(slug, slug.replace("_", " ").title())
                aliases = {slug.replace("_", " "), display.casefold(), slug}
                if any(re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", q) for alias in aliases if alias):
                    desc = ability.get("desc", "No reviewed description is available.")
                    if lang == "vi":
                        return f"Trong ASTRIX, **{display}** có nội tại **{ability.get('name', 'Special Ability')}** ({ability.get('type', 'Passive')}): {desc} Đây là nội tại ASTRIX, không phải kỹ năng trong game gốc."
                    if lang == "ja":
                        return f"ASTRIXでの**{display}**の能力は**{ability.get('name', 'Special Ability')}**です：{desc} これはASTRIX独自の効果です。"
                    if lang == "zh-CN":
                        return f"在ASTRIX中，**{display}**的能力是**{ability.get('name', 'Special Ability')}**：{desc} 这是ASTRIX专属效果。"
                    if lang == "ko":
                        return f"ASTRIX에서 **{display}**의 능력은 **{ability.get('name', 'Special Ability')}**입니다: {desc} ASTRIX 전용 효과입니다."
                    if lang == "hi":
                        return f"ASTRIX में **{display}** की क्षमता **{ability.get('name', 'Special Ability')}** है: {desc} यह ASTRIX का विशेष प्रभाव है।"
                    if lang == "es":
                        return f"En ASTRIX, **{display}** tiene la habilidad **{ability.get('name', 'Special Ability')}** ({ability.get('type', 'Passive')}): {desc} Es un efecto propio de ASTRIX, no del kit del juego original."
                    if lang == "fr":
                        return f"Dans ASTRIX, **{display}** possède la capacité **{ability.get('name', 'Special Ability')}** ({ability.get('type', 'Passive')}) : {desc} C'est un effet propre à ASTRIX, pas au kit du jeu d'origine."
                    if lang == "de":
                        return f"In ASTRIX hat **{display}** die Fähigkeit **{ability.get('name', 'Special Ability')}** ({ability.get('type', 'Passive')}): {desc} Dies ist ein ASTRIX-eigener Effekt, nicht das Kit des Originalspiels."
                    return f"In ASTRIX, **{display}** has **{ability.get('name', 'Special Ability')}** ({ability.get('type', 'Passive')}): {desc} This is its ASTRIX passive, not the original game's kit."
        except (ImportError, AttributeError, KeyError, TypeError):
            pass

    # Mechanics: read the live in-repository configuration, never duplicate magic values.
    stone_aliases = {
        "rough": ("rough geode", "rough geode stone", "đá rough", "da rough"),
        "astral": (
            "astral geode", "astral geode stone", "đá astral", "da astral",
            "アストラルジオード", "星界晶石", "아스트랄 지오드",
            "एस्ट्रल जियोड", "geoda astral", "piedra geoda astral",
            "géode astrale", "astral-geode",
        ),
        "primordial": ("primordial", "primordial relic core"),
    }
    geode_terms = (
        "geode", "crack", "đập đá", "mở đá", "geode stone",
        "đá rough", "đá astral", "da rough", "da astral",
        "rough geode", "astral geode", "primordial",
        "アストラルジオード", "星界晶石", "아스트랄 지오드",
        "एस्ट्रल जियोड", "geoda astral", "piedra geoda astral",
        "géode astrale", "astral-geode",
    )
    if any(term in q for term in geode_terms):
        stone_key = next((
            key for key, aliases in stone_aliases.items()
            if key in q
            or GEODE_STONES[key]["name"].casefold() in q
            or any(alias in q for alias in aliases)
        ), None)
        if any(word in q for word in ("cost", "costs", "price", "how much", "giá", "bao nhiêu", "chi phí", "chance", "probability", "odds", "tỷ lệ", "rate", "fragment", "mảnh", "what", "do", "benefit", "worth", "explain", "tell", "about", "describe", "details", "detail", "information", "info", "what is", "what's", "nói về", "thông tin", "giới thiệu", "について", "介绍", "소개", "के बारे में", "háblame", "información", "parle-moi", "informations", "erzähl mir", "informationen", "công dụng", "dùng để")) and stone_key:
            stone = GEODE_STONES[stone_key]
            event = "Event-exclusive. " if stone.get("event_only") else ""
            if lang == "vi" and stone.get("event_only"):
                event = "Chỉ có trong event. "
            return messages["geode_one"].format(name=stone["name"], cost=stone["cost"],
                tier=stone["min_tier"], chance=int(stone["full_item_chance"] * 100),
                fragments=stone["bonus_fragments"], event=event)
        if any(word in q for word in ("types", "which", "loại", "có mấy", "so sánh", "compare", "all", "list")):
            items = "\n".join(
                f"• **{item['name']}** — {item['cost']:,} Coins · {item['min_tier']}+ · "
                f"{int(item['full_item_chance'] * 100)}% full unlock · +{item['bonus_fragments']} fragments"
                for item in GEODE_STONES.values()
            )
            return messages["geode_all"].format(items=items)
        # General crack/how-to question is already answered in the main dialogue templates.
        if any(word in q for word in ("how", "làm sao", "cách", "use", "dùng", "là gì", "what")):
            return None

    pull_terms = ("pull", "summon", "gacha", "supply crate", "quay", "pity", "soft pity", "hard pity", "tỷ lệ", "drop rate", "probability")
    if any(term in q for term in pull_terms):
        coins, shards = PULL_CONFIG["coins"], PULL_CONFIG["shards"]
        soft = shards.get("soft_pity", {})
        return messages["pull"].format(
            coins1=coins["single"], coins10=coins["ten"], coins50=coins["fifty"],
            shards1=shards["single"], shards10=shards["ten"], shards50=shards["fifty"],
            epic=coins["pity_caps"]["Epic"], legendary=coins["pity_caps"]["Legendary"],
            mythic=coins["pity_caps"]["Mythic"], soft_start=soft.get("start", "—"),
            soft_step=soft.get("step", 0),
        )

    if any(term in q for term in ("astral shard", "shards", "shard", "astral shards", "mảnh thiên", "đá thiên", "tiền tệ")):
        shards = PULL_CONFIG["shards"]
        return messages["currency"].format(one=shards["single"], ten=shards["ten"],
            fifty=shards["fifty"],)

    if any(term in q for term in ("daily", "quest", "nhiệm vụ", "điểm danh", "hằng ngày", "hàng ngày")):
        items = "\n".join(
            f"• **{item['name']}** — {item['desc']} Reward: {item.get('reward_coins', 0)} Coins + {item.get('reward_shards', 0)} Shards."
            for item in DAILY_QUESTS
        )
        return messages["daily"].format(items=items)

    # Item-level Shop lookup is grounded in the live ASTRIX configuration.
    for item_id, item in SHOP_ITEMS.items():
        aliases = (item_id.casefold(), str(item.get("name", "")).casefold())
        if any(alias and alias in q for alias in aliases):
            currency = str(item.get("currency") or "").strip().casefold()
            currency_label = {"coins": "Coins", "shards": "Astral Shards"}.get(currency, currency.title())
            price = f"{int(item.get('cost', 0)):,}" + (f" {currency_label}" if currency_label else "")
            name = item.get("name", item_id)
            description = item.get("desc", "No reviewed description is available.")
            if lang == "vi":
                return f"**{name}** ({item_id}) có giá **{price}**. {description} Dùng a shop để xem và a shop toggle {item_id} nếu đây là vật phẩm bật/tắt."
            if lang == "ja":
                return f"**{name}** ({item_id}) の価格は **{price}** です。{description} a shop で確認できます。"
            if lang == "zh-CN":
                return f"**{name}** ({item_id}) 价格为 **{price}**。{description} 使用 a shop 查看。"
            if lang == "ko":
                return f"**{name}** ({item_id}) 가격은 **{price}**입니다. {description} a shop에서 확인하세요."
            if lang == "hi":
                return f"**{name}** ({item_id}) की कीमत **{price}** है। {description} a shop से देखें।"
            if lang == "es":
                return f"**{name}** ({item_id}) cuesta **{price}**. {description} Usa `a shop` para consultarlo."
            if lang == "fr":
                return f"**{name}** ({item_id}) coûte **{price}**. {description} Utilise `a shop` pour le consulter."
            if lang == "de":
                return f"**{name}** ({item_id}) kostet **{price}**. {description} Mit `a shop` kannst du es ansehen."
            return f"**{name}** ({item_id}) costs **{price}**. {description} Use a shop to browse."


    if any(term in q for term in ("expedition", "dig", "đào", "thám hiểm", "hồi phục", "cooldown")):
        return messages["dig"].format(hours=DIG_REST_HOURS)

    if any(term in q for term in ("shop", "pass", "buff", "cửa hàng", "mua gì")):
        if any(term in q for term in ("all", "list", "items", "what can i buy", "có gì", "các món", "danh sách")):
            rows = "\n".join(
                f"• **{item.get('name', key)}** ({key}) — {int(item.get('cost', 0)):,} {str(item.get('currency') or '').title()}".rstrip()
                for key, item in SHOP_ITEMS.items()
            )
            if lang == "vi":
                return "Các vật phẩm đang được cấu hình trong Shop ASTRIX:\n" + rows
            return "Configured ASTRIX Shop items:\n" + rows
        return messages["shop"]

    if any(term in q for term in ("current banner", "banner hiện tại", "tier list", "meta hiện tại",
                                  "latest patch", "patch mới nhất", "event schedule", "lịch event")):
        return messages["not_live"]
    return None


@dataclass(frozen=True)
class KnowledgeAnswer:
    """A grounded answer plus an explicit retrieval state for downstream composition."""

    text: str | None
    status: str
    source: str | None
    verified: bool


def retrieve_game_knowledge(
    text: str, language: str = "en", game: str | None = None
) -> KnowledgeAnswer:
    """Retrieve an answer and expose whether it is verified, unavailable, or unknown."""
    query = str(text or "").casefold()
    live_terms = (
        "current banner", "banner hiện tại", "banner đang chạy", "banner nào đang chạy",
        "what banner is running", "banner now", "tier list", "meta hiện tại",
        "current meta", "latest patch", "current patch", "latest update",
        "latest version", "event schedule", "lịch event", "lịch sự kiện",
    )
    live_request = any(term in query for term in live_terms)
    answer = answer_game_question(text, language, game)
    if answer is None and live_request:
        # Reuse the existing localized live-data disclaimer rather than returning
        # an unsupported-topic fallback for a recognizable current-data question.
        answer = answer_game_question("What is the current banner?", language, game)
    if answer is None:
        return KnowledgeAnswer(None, "unsupported", None, False)

    if live_request:
        return KnowledgeAnswer(answer, "live_unavailable", None, False)

    return KnowledgeAnswer(
        answer,
        "verified",
        "ASTRIX repository-managed configuration, reviewed indexes, and rules",
        True,
    )


def answer_game_question(text: str, language: str = "en", game: str | None = None) -> str | None:
    """Answer one or more grounded questions, without inventing unsupported facts.

    Compound turns are split only when each clause independently maps to a
    verified answer. Otherwise the regular single-question path is preserved.
    """
    raw = str(text or "").strip()
    if not raw:
        return None
    q = raw.casefold()
    geode_compare_terms = (
        "compare", "comparison", "which is better", "which geode", "worth more",
        "more worth", "so sánh", "so sanh", "đáng crack", "dang crack",
        "đá nào", "da nao", "tốt hơn", "tot hon",
    )
    if any(term in q for term in ("geode", "rough", "astral", "primordial", "đá", "da")) and any(
        term in q for term in geode_compare_terms
    ):
        from museum.community_reasoning import compare_geodes
        return compare_geodes(language)
    from museum.community_reasoning import split_compound_question
    parts = split_compound_question(raw)
    if 1 < len(parts) <= 3:
        answers = []
        for part in parts:
            answer = _answer_single_game_question(part, language, game)
            if not answer:
                answers = []
                break
            if answer not in answers:
                answers.append(answer)
        if len(answers) >= 2:
            return "\n\n".join(answers)[:1850]
    return _answer_single_game_question(raw, language, game)
