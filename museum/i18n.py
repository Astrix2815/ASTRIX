"""Per-player localization for ASTRIX embeds and Discord components.

Unknown/canonical game data is deliberately left untouched; only known UI
phrases are translated, with English as the safe fallback.
"""
import re
import copy
import hashlib
import json
import threading
from pathlib import Path
from collections import OrderedDict

LANGUAGES = {
    "en": {"name": "English", "native": "English", "emoji": "🇬🇧"},
    "vi": {"name": "Vietnamese", "native": "Tiếng Việt", "emoji": "🇻🇳"},
    "ja": {"name": "Japanese", "native": "日本語", "emoji": "🇯🇵"},
    "zh-CN": {"name": "Simplified Chinese", "native": "简体中文", "emoji": "🇨🇳"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "emoji": "🇮🇳"},
}

TEXT = {
    "en": {
        "title": "ASTRIX Language Settings",
        "description": "Choose the language used by ASTRIX for your account. Your choice is saved and only affects you.",
        "current": "Current language", "prompt": "Select a language from the menu below.",
        "saved": "Language preference saved: **{language}**.", "button": "Language",
        "not_owner": "Only the person who opened this menu can change its language.",
    },
    "vi": {
        "title": "Cài đặt ngôn ngữ ASTRIX",
        "description": "Chọn ngôn ngữ ASTRIX hiển thị cho tài khoản của bạn. Lựa chọn được lưu riêng và không ảnh hưởng người khác.",
        "current": "Ngôn ngữ hiện tại", "prompt": "Chọn ngôn ngữ trong menu bên dưới.",
        "saved": "Đã lưu ngôn ngữ: **{language}**.", "button": "Ngôn ngữ",
        "not_owner": "Chỉ người mở menu này mới có thể thay đổi ngôn ngữ.",
    },
    "ja": {
        "title": "ASTRIX 言語設定",
        "description": "ASTRIXで使用する言語を選択してください。この設定は保存され、あなたのアカウントにのみ適用されます。",
        "current": "現在の言語", "prompt": "下のメニューから言語を選択してください。",
        "saved": "言語設定を保存しました：**{language}**。", "button": "言語",
        "not_owner": "このメニューを開いたユーザーのみ言語を変更できます。",
    },
    "zh-CN": {
        "title": "ASTRIX 语言设置",
        "description": "选择 ASTRIX 在你的账户中使用的语言。设置会自动保存，且仅影响你本人。",
        "current": "当前语言", "prompt": "请从下方菜单选择语言。",
        "saved": "语言偏好已保存：**{language}**。", "button": "语言",
        "not_owner": "只有打开此菜单的用户才能更改语言。",
    },
    "hi": {
        "title": "ASTRIX भाषा सेटिंग",
        "description": "ASTRIX के लिए अपनी पसंदीदा भाषा चुनें। आपकी पसंद सेव होगी और केवल आपके खाते पर लागू होगी।",
        "current": "वर्तमान भाषा", "prompt": "नीचे दिए गए मेनू से भाषा चुनें।",
        "saved": "भाषा सेटिंग सेव हो गई: **{language}**।", "button": "भाषा",
        "not_owner": "केवल इस मेनू को खोलने वाला व्यक्ति भाषा बदल सकता है।",
    },
}

# UI labels and common screen copy used throughout Museum, Index, Collection,
# Profile, Team, Shop, Summon and Achievements. Canonical character/item names
# and user-generated content are not translated.
PHRASES = {
"vi": {
"Curator Profile":"Hồ sơ Giám tuyển","Multiverse Index":"Danh mục Đa vũ trụ","My Collection":"Bộ sưu tập của tôi",
"Summon":"Triệu hồi","Museum":"Bảo tàng","Astral Shop":"Cửa hàng Tinh tú","Team Builder":"Đội hình",
"Achievements":"Thành tựu","Your collection, stats and showcase":"Bộ sưu tập, thống kê và trưng bày của bạn",
"Browse characters, armaments and relics":"Khám phá nhân vật, vũ khí và di vật","Owned entries and missing discoveries":"Vật phẩm đã sở hữu và mục còn thiếu",
"View rates, pity and summon options":"Xem tỷ lệ, bảo hiểm và tùy chọn triệu hồi","Manage your exhibition and upgrades":"Quản lý khu trưng bày và nâng cấp",
"Browse and manage shop items":"Xem và quản lý vật phẩm cửa hàng","Arrange your active lineup and equipment":"Sắp xếp đội hình và trang bị đang dùng",
"Milestones and curator titles":"Cột mốc và danh hiệu giám tuyển","Choose an ASTRIX destination...":"Chọn mục trong ASTRIX...",
"✦ ASTRIX • MULTIVERSE CONTROL CENTER":"✦ ASTRIX • TRUNG TÂM ĐA VŨ TRỤ",
"ASTRIX • One menu for your entire Multiverse journey":"ASTRIX • Một menu cho toàn bộ hành trình Đa vũ trụ",
"Your Resources":"Tài nguyên của bạn","Collection Progress":"Tiến độ bộ sưu tập","Progression":"Phát triển",
"Coins":"Xu","Astral Shards":"Mảnh Tinh tú","restored":"đã khôi phục","Achievements":"Thành tựu",
"Could not open that ASTRIX screen. Run a menu again and choose another section.":"Không thể mở giao diện ASTRIX này. Hãy mở lại menu và chọn mục khác.",
"Only the curator who opened this menu can use its navigation.":"Chỉ người giám tuyển đã mở menu mới có thể sử dụng điều hướng.",
"Only the curator who opened this menu can change their language.":"Chỉ người giám tuyển đã mở menu mới có thể đổi ngôn ngữ.",
"Choose a destination from the menu below to open its interactive panel.":"Chọn một mục bên dưới để mở giao diện tương tác.",
"Welcome back,":"Chào mừng trở lại,","Unassigned":"Chưa được gán","Unknown":"Không rõ","Common":"Phổ thông",
"Characters":"Nhân vật","Armaments":"Vũ khí","Relics":"Di vật","Character":"Nhân vật","Weapon":"Vũ khí",
"Search":"Tìm kiếm","Filter":"Lọc","Sort":"Sắp xếp","All":"Tất cả","Back":"Quay lại","Next":"Tiếp","Previous":"Trước",
"Close":"Đóng","Reset":"Đặt lại","Details":"Chi tiết","View Details":"Xem chi tiết","Page":"Trang",
"Unlocked":"Đã mở khóa","Locked":"Chưa mở khóa","Missing":"Còn thiếu","Owned":"Đã sở hữu",
"Level":"Cấp","Rarity":"Độ hiếm","Game":"Trò chơi","Collection":"Bộ sưu tập","Progress":"Tiến độ",
"Overview":"Tổng quan","Equipment":"Trang bị","Team":"Đội","Stats":"Thống kê","Profile":"Hồ sơ",
"Inventory":"Kho đồ","Shop":"Cửa hàng","Buy":"Mua","Claim":"Nhận","Cancel":"Hủy","Confirm":"Xác nhận",
"Loading...":"Đang tải...","No entries found.":"Không tìm thấy mục nào.","No results found.":"Không tìm thấy kết quả.",
"Your identity, active team and multiverse progress.":"Danh tính, đội hình hiện tại và tiến độ đa vũ trụ của bạn.",
},
"ja": {
"Curator Profile":"キュレータープロフィール","Multiverse Index":"マルチバース図鑑","My Collection":"マイコレクション",
"Summon":"召喚","Museum":"ミュージアム","Astral Shop":"星界ショップ","Team Builder":"チーム編成",
"Achievements":"実績","Your collection, stats and showcase":"コレクション、ステータス、展示","Browse characters, armaments and relics":"キャラクター・装備・遺物を閲覧",
"Owned entries and missing discoveries":"所持済みと未発見の項目","View rates, pity and summon options":"確率・天井・召喚オプションを確認",
"Manage your exhibition and upgrades":"展示とアップグレードを管理","Browse and manage shop items":"ショップアイテムを閲覧・管理",
"Arrange your active lineup and equipment":"編成と装備を設定","Milestones and curator titles":"実績とキュレーター称号",
"Choose an ASTRIX destination...":"ASTRIXのメニューを選択...","✦ ASTRIX • MULTIVERSE CONTROL CENTER":"✦ ASTRIX • マルチバースコントロールセンター",
"Your Resources":"所持リソース","Collection Progress":"コレクション進捗","Progression":"進行状況","Coins":"コイン",
"Astral Shards":"星界の欠片","Characters":"キャラクター","Armaments":"装備","Relics":"遺物","Search":"検索",
"Filter":"絞り込み","Sort":"並べ替え","All":"すべて","Back":"戻る","Next":"次へ","Previous":"前へ","Close":"閉じる",
"Reset":"リセット","Details":"詳細","Unlocked":"解放済み","Locked":"未解放","Missing":"未所持","Owned":"所持済み",
"Level":"レベル","Rarity":"レアリティ","Game":"ゲーム","Collection":"コレクション","Progress":"進捗","Overview":"概要",
"Equipment":"装備","Team":"チーム","Stats":"ステータス","Profile":"プロフィール","Inventory":"インベントリ","Shop":"ショップ",
"Buy":"購入","Claim":"受け取る","Cancel":"キャンセル","Confirm":"確認","Loading...":"読み込み中...",
"No entries found.":"項目が見つかりません。","No results found.":"結果が見つかりません。",
"Browse characters, armaments and relics":"キャラクター・武装・遺物を閲覧",
"View rates, pity and summon options":"排出率・天井・召喚オプションを確認",
"Browse and manage shop items":"ショップアイテムを閲覧・管理",
"Milestones and curator titles":"マイルストーンとキュレーター称号",
"ASTRIX • One menu for your entire Multiverse journey":"ASTRIX • マルチバースの旅をひとつのメニューで",
"Could not open that ASTRIX screen. Run a menu again and choose another section.":"ASTRIXの画面を開けませんでした。メニューを再度開き、別の項目を選択してください。",
"Only the curator who opened this menu can use its navigation.":"このメニューを開いたキュレーターのみ操作できます。",
"Only the curator who opened this menu can change their language.":"このメニューを開いたキュレーターのみ言語を変更できます。",
"Choose a destination from the menu below to open its interactive panel.":"下のメニューから項目を選択して、各種操作パネルを開いてください。",
"Welcome back,":"お帰りなさい、",
"Close":"閉じる",
"Unlocked":"解放済み",
"Overview":"概要",
"Inventory":"所持品",
"Loading...":"読み込み中...",
"Your identity, active team and multiverse progress.":"プロフィール、現在のチーム、マルチバースの進行状況。"
},
"zh-CN": {
"Curator Profile":"馆长档案","Multiverse Index":"多元宇宙图鉴","My Collection":"我的收藏","Summon":"召唤",
"Museum":"博物馆","Astral Shop":"星界商店","Team Builder":"队伍编成","Achievements":"成就",
"Your collection, stats and showcase":"你的收藏、数据与展示","Browse characters, armaments and relics":"浏览角色、武装与遗物",
"Owned entries and missing discoveries":"已拥有与待发现条目","View rates, pity and summon options":"查看概率、保底与召唤选项",
"Manage your exhibition and upgrades":"管理展馆与升级","Browse and manage shop items":"浏览并管理商店物品",
"Arrange your active lineup and equipment":"安排当前队伍与装备","Milestones and curator titles":"里程碑与馆长称号",
"Choose an ASTRIX destination...":"选择 ASTRIX 功能...","✦ ASTRIX • MULTIVERSE CONTROL CENTER":"✦ ASTRIX • 多元宇宙控制中心",
"Your Resources":"你的资源","Collection Progress":"收藏进度","Progression":"成长进度","Coins":"金币","Astral Shards":"星界碎片",
"Characters":"角色","Armaments":"武装","Relics":"遗物","Search":"搜索","Filter":"筛选","Sort":"排序","All":"全部",
"Back":"返回","Next":"下一页","Previous":"上一页","Close":"关闭","Reset":"重置","Details":"详情","Unlocked":"已解锁",
"Locked":"未解锁","Missing":"缺失","Owned":"已拥有","Level":"等级","Rarity":"稀有度","Game":"游戏","Collection":"收藏",
"Progress":"进度","Overview":"总览","Equipment":"装备","Team":"队伍","Stats":"数据","Profile":"档案","Inventory":"背包",
"Shop":"商店","Buy":"购买","Claim":"领取","Cancel":"取消","Confirm":"确认","Loading...":"加载中...",
"No entries found.":"没有找到条目。","No results found.":"没有找到结果。",
},
"hi": {
"Curator Profile":"क्यूरेटर प्रोफ़ाइल","Multiverse Index":"मल्टीवर्स सूची","My Collection":"मेरा संग्रह","Summon":"समन",
"Museum":"संग्रहालय","Astral Shop":"एस्ट्रल दुकान","Team Builder":"टीम बनाएँ","Achievements":"उपलब्धियाँ",
"Your collection, stats and showcase":"आपका संग्रह, आँकड़े और प्रदर्शन","Browse characters, armaments and relics":"पात्र, हथियार और अवशेष देखें",
"Owned entries and missing discoveries":"प्राप्त और बाकी प्रविष्टियाँ","View rates, pity and summon options":"दर, पिटी और समन विकल्प देखें",
"Manage your exhibition and upgrades":"प्रदर्शनी और अपग्रेड प्रबंधित करें","Browse and manage shop items":"दुकान की वस्तुएँ देखें और प्रबंधित करें",
"Arrange your active lineup and equipment":"अपनी सक्रिय टीम और उपकरण व्यवस्थित करें","Milestones and curator titles":"उपलब्धियाँ और क्यूरेटर उपाधियाँ",
"Choose an ASTRIX destination...":"ASTRIX का विकल्प चुनें...","✦ ASTRIX • MULTIVERSE CONTROL CENTER":"✦ ASTRIX • मल्टीवर्स नियंत्रण केंद्र",
"Your Resources":"आपके संसाधन","Collection Progress":"संग्रह प्रगति","Progression":"प्रगति","Coins":"सिक्के","Astral Shards":"एस्ट्रल शार्ड",
"Characters":"पात्र","Armaments":"हथियार","Relics":"अवशेष","Search":"खोजें","Filter":"फ़िल्टर","Sort":"क्रमबद्ध करें","All":"सभी",
"Back":"वापस","Next":"अगला","Previous":"पिछला","Close":"बंद करें","Reset":"रीसेट","Details":"विवरण","Unlocked":"अनलॉक",
"Locked":"लॉक","Missing":"बाकी","Owned":"प्राप्त","Level":"स्तर","Rarity":"दुर्लभता","Game":"गेम","Collection":"संग्रह",
"Progress":"प्रगति","Overview":"अवलोकन","Equipment":"उपकरण","Team":"टीम","Stats":"आँकड़े","Profile":"प्रोफ़ाइल",
"Inventory":"इन्वेंटरी","Shop":"दुकान","Buy":"खरीदें","Claim":"प्राप्त करें","Cancel":"रद्द करें","Confirm":"पुष्टि करें",
"Loading...":"लोड हो रहा है...","No entries found.":"कोई प्रविष्टि नहीं मिली।","No results found.":"कोई परिणाम नहीं मिला।",
},
}


# Extended offline UI catalog. These entries intentionally cover interface copy,
# navigation, common command feedback and accessibility labels. Any phrase not
# listed here safely remains in its source language; no external translation
# provider is contacted.
PHRASES["vi"].update({
    "Language Settings":"Cài đặt ngôn ngữ","Current language":"Ngôn ngữ hiện tại",
    "Select a language from the menu below.":"Chọn ngôn ngữ trong menu bên dưới.",
    "Choose the language used by ASTRIX for your account. Your choice is saved and only affects you.":"Chọn ngôn ngữ ASTRIX sử dụng cho tài khoản của bạn. Lựa chọn được lưu và chỉ ảnh hưởng đến bạn.",
    "Only the person who opened this menu can change its language.":"Chỉ người mở menu này mới có thể thay đổi ngôn ngữ.",
    "Your Museum is already active!":"Bảo tàng của bạn đã hoạt động!",
    "No active expedition!":"Không có chuyến thám hiểm nào đang hoạt động!",
    "Your expedition team is already digging!":"Đội thám hiểm của bạn đang khai quật!",
    "You need to own this pass before toggling it.":"Bạn cần sở hữu thẻ này trước khi bật hoặc tắt.",
    "You don't own this item yet.":"Bạn chưa sở hữu vật phẩm này.",
    "No entries found.":"Không tìm thấy mục nào.",
    "No results found.":"Không tìm thấy kết quả.",
    "Run a menu again and choose another section.":"Hãy mở lại menu và chọn mục khác.",
    "Only the curator who opened this menu can use its navigation.":"Chỉ người giám tuyển mở menu này mới có thể sử dụng điều hướng.",
    "Choose a destination from the menu below to open its interactive panel.":"Chọn một mục bên dưới để mở giao diện tương tác.",
    "Current Team":"Đội hình hiện tại","Team Slots":"Vị trí đội hình",
    "Select a character":"Chọn nhân vật","Select an armament":"Chọn vũ khí",
    "No character selected":"Chưa chọn nhân vật","No armament equipped":"Chưa trang bị vũ khí",
    "Daily Reward":"Quà hằng ngày","Vote Reward":"Quà bình chọn",
    "Expedition Dispatched!":"Đã cử đội thám hiểm!","Claim Rewards":"Nhận phần thưởng",
    "Not enough Coins.":"Không đủ Xu.","Purchase successful!":"Mua thành công!",
    "Settings":"Cài đặt","Enabled":"Đã bật","Disabled":"Đã tắt",
    "On":"Bật","Off":"Tắt","Yes":"Có","No":"Không",
})
PHRASES["ja"].update({
    "Language Settings":"言語設定","Current language":"現在の言語",
    "Select a language from the menu below.":"下のメニューから言語を選択してください。",
    "Choose the language used by ASTRIX for your account. Your choice is saved and only affects you.":"ASTRIXで使用する言語を選択してください。設定は保存され、あなたにのみ適用されます。",
    "Only the person who opened this menu can change its language.":"このメニューを開いたユーザーのみ言語を変更できます。",
    "Your Museum is already active!":"ミュージアムはすでに有効です！",
    "No active expedition!":"進行中の遠征はありません！",
    "Your expedition team is already digging!":"遠征チームはすでに発掘中です！",
    "You need to own this pass before toggling it.":"切り替えるにはこのパスを所持している必要があります。",
    "You don't own this item yet.":"このアイテムはまだ所持していません。",
    "No entries found.":"項目が見つかりません。","No results found.":"結果が見つかりません。",
    "Current Team":"現在のチーム","Team Slots":"チーム枠","Select a character":"キャラクターを選択",
    "Select an armament":"装備を選択","Daily Reward":"デイリー報酬","Vote Reward":"投票報酬",
    "Expedition Dispatched!":"遠征に出発しました！","Claim Rewards":"報酬を受け取る",
    "Not enough Coins.":"コインが不足しています。","Purchase successful!":"購入しました！",
    "Settings":"設定","Enabled":"有効","Disabled":"無効","On":"オン","Off":"オフ","Yes":"はい","No":"いいえ",
})

# Expanded Japanese interface coverage: catalog, collection, builds, equipment,
# progression, rewards, settings, and interaction feedback.
PHRASES["ja"].update({
    "Language": "言語", "Language Settings": "言語設定",
    "Current language": "現在の言語", "Select a language from the menu below.": "下のメニューから言語を選択してください。",
    "Characters": "キャラクター", "Character": "キャラクター",
    "Armaments": "武装", "Armament": "武装", "Weapon": "武器", "Weapons": "武器",
    "Relics": "遺物", "Relic": "遺物", "Curios": "奇物",
    "Search": "検索", "Filter": "絞り込み", "Sort": "並べ替え",
    "All Games": "すべてのゲーム", "All Rarities": "すべてのレアリティ",
    "Only Missing": "未所持のみ", "Only Unlocked": "解放済みのみ",
    "Not Owned": "未所持", "Owned": "所持済み",
    "Unlocked": "解放済み", "Locked": "未解放", "Missing": "未所持",
    "Collection": "コレクション", "My Collection": "マイコレクション",
    "Collection Progress": "コレクション進捗", "Progress": "進捗",
    "Overview": "概要", "Details": "詳細", "View Details": "詳細を見る",
    "Back": "戻る", "Next": "次へ", "Previous": "前へ", "Close": "閉じる",
    "Reset": "リセット", "Page": "ページ", "Game": "ゲーム",
    "Rarity": "レアリティ", "Level": "レベル", "Rank": "ランク",
    "Description": "説明", "Abilities": "能力", "Effects": "効果",
    "Stats": "ステータス", "Base Stats": "基礎ステータス",
    "Equipment": "装備", "Equipped": "装備中", "Unequipped": "未装備",
    "Equip": "装備する", "Unequip": "装備を外す", "Enhance": "強化",
    "Upgrade": "アップグレード", "Ascend": "昇格", "Refine": "精錬", "Awaken": "覚醒",
    "Profile": "プロフィール", "Curator Profile": "キュレータープロフィール",
    "Team": "チーム", "Team Builder": "チーム編成",
    "Current Team": "現在のチーム", "Team Slots": "チーム枠", "Active Team": "編成中のチーム",
    "Select a character": "キャラクターを選択", "Select an armament": "武装を選択",
    "No character selected": "キャラクターが選択されていません",
    "No armament equipped": "武装が装備されていません",
    "Museum": "ミュージアム", "Multiverse Index": "マルチバース図鑑",
    "Astral Shop": "星界ショップ", "Summon": "召喚", "Achievements": "実績",
    "Inventory": "所持品", "Shop": "ショップ", "Buy": "購入", "Claim": "受け取る",
    "Claim Rewards": "報酬を受け取る", "Daily Reward": "デイリー報酬",
    "Vote Reward": "投票報酬", "Coins": "コイン", "Astral Shards": "星界の欠片",
    "Geodes": "ジオード", "Loading...": "読み込み中...", "Please wait...": "お待ちください…",
    "No entries found.": "項目が見つかりません。", "No results found.": "結果が見つかりません。",
    "Nothing to display.": "表示する内容がありません。", "No data available.": "データがありません。",
    "Unknown": "不明", "Unassigned": "未割り当て",
    "Common": "コモン", "Rare": "レア", "Epic": "エピック",
    "Legendary": "レジェンダリー", "Mythic": "ミシック",
    "Confirm": "確認", "Cancel": "キャンセル", "Settings": "設定",
    "Enabled": "有効", "Disabled": "無効", "On": "オン", "Off": "オフ",
    "Yes": "はい", "No": "いいえ", "Success": "成功", "Failed": "失敗",
    "Something went wrong.": "エラーが発生しました。", "An error occurred. Please try again.": "エラーが発生しました。もう一度お試しください。",
    "You don't own this item yet.": "このアイテムはまだ所持していません。",
    "Not enough Coins.": "コインが不足しています。", "Not enough Astral Shards.": "星界の欠片が不足しています。",
    "Purchase successful!": "購入しました！", "Expedition Dispatched!": "遠征隊を派遣しました！",
    "No active expedition!": "進行中の遠征はありません！",
    "Your Museum is already active!": "ミュージアムはすでに有効です！",
    "Your expedition team is already digging!": "遠征チームはすでに発掘中です！",
    "Build Guide": "ビルドガイド", "Build Overview": "ビルド概要",
    "Recommended Build": "おすすめビルド", "Best Compatible Weapon": "最適な武器",
    "Alternative Weapons": "代替武器", "Weapon Ranking": "武器ランキング",
    "Weapon Archive": "武器アーカイブ", "Weapon Details": "武器詳細",
    "Character Details": "キャラクター詳細", "Character Profile": "キャラクタープロフィール",
    "Gameplay Focus": "立ち回りの要点", "Stat Priority": "優先ステータス",
    "Team Synergy": "チームシナジー", "Recommended Team": "おすすめチーム",
    "Current Loadout": "現在の装備構成", "Owned Characters": "所持キャラクター",
    "Owned Armaments": "所持武装", "Missing Characters": "未所持キャラクター",
    "Missing Armaments": "未所持武装", "Collection Completion": "コレクション完成度",
    "Restoration": "修復", "Fragments": "欠片",
    "Achievement Unlocked!": "実績を解除しました！",
    "Expedition": "遠征", "Summon Banner": "召喚イベント", "Summon History": "召喚履歴",
    "Drop Rates": "排出率", "Pity": "天井カウンター", "Guaranteed": "確定",
    "Pull": "召喚", "Single Pull": "1回召喚", "Ten Pulls": "10回召喚",
    "An error occurred. Please try again.": "エラーが発生しました。もう一度お試しください。",
    "This action is not available right now.": "この操作は現在利用できません。",
    "You do not have permission to do that.": "この操作を行う権限がありません。",
    "You cannot use someone else's menu.": "他のユーザーのメニューは使用できません。",
    "This interaction has expired. Please run the command again.": "操作の有効期限が切れました。コマンドをもう一度実行してください。",
    "Please wait before trying again.": "再試行する前にしばらくお待ちください。",
    "Action cancelled.": "操作をキャンセルしました。", "Are you sure?": "よろしいですか？",
    "Changes saved.": "変更を保存しました。", "Settings saved.": "設定を保存しました。",
    "Page {page} of {total}": "{total}ページ中{page}ページ",
    "Showing {count} results": "{count}件を表示中", "Search by name...": "名前で検索…",
    "Filter by game": "ゲームで絞り込む", "Filter by rarity": "レアリティで絞り込む",
    "Filter by ownership": "所持状況で絞り込む", "Sort by name": "名前順",
    "Sort by rarity": "レアリティ順", "Sort by newest": "新着順",
    "No artwork available": "画像がありません", "Artwork unavailable": "画像を利用できません",
    "Select a game": "ゲームを選択", "Select a rarity": "レアリティを選択",
    "Only the person who opened this menu can change its language.": "このメニューを開いたユーザーのみ言語を変更できます。",
    "Only the curator who opened this menu can use its navigation.": "このメニューを開いたキュレーターのみ操作できます。",
    "Only the curator who opened this menu can change their language.": "このメニューを開いたキュレーターのみ言語を変更できます。",
    "Could not open that ASTRIX screen. Run a menu again and choose another section.": "ASTRIXの画面を開けませんでした。メニューを再度開き、別の項目を選択してください。",
    "Your identity, active team and multiverse progress.": "プロフィール、現在のチーム、マルチバースの進行状況。",
    "Welcome back,": "お帰りなさい、"
})

PHRASES["zh-CN"].update({
    "Language Settings":"语言设置","Current language":"当前语言",
    "Select a language from the menu below.":"请从下方菜单选择语言。",
    "Choose the language used by ASTRIX for your account. Your choice is saved and only affects you.":"选择 ASTRIX 在你的账户中使用的语言。设置将自动保存，且仅影响你本人。",
    "Only the person who opened this menu can change its language.":"只有打开此菜单的用户才能更改语言。",
    "Your Museum is already active!":"你的博物馆已经启用！","No active expedition!":"当前没有进行中的远征！",
    "Your expedition team is already digging!":"你的远征队伍已经开始挖掘！",
    "You need to own this pass before toggling it.":"拥有此通行证后才能切换状态。",
    "You don't own this item yet.":"你尚未拥有此物品。","No entries found.":"没有找到条目。",
    "No results found.":"没有找到结果。","Current Team":"当前队伍","Team Slots":"队伍位置",
    "Select a character":"选择角色","Select an armament":"选择武装","Daily Reward":"每日奖励",
    "Vote Reward":"投票奖励","Expedition Dispatched!":"远征队伍已出发！","Claim Rewards":"领取奖励",
    "Not enough Coins.":"金币不足。","Purchase successful!":"购买成功！",
    "Settings":"设置","Enabled":"已启用","Disabled":"已停用","On":"开启","Off":"关闭","Yes":"是","No":"否",
})
PHRASES["hi"].update({
    "Language Settings":"भाषा सेटिंग","Current language":"वर्तमान भाषा",
    "Select a language from the menu below.":"नीचे दिए गए मेनू से भाषा चुनें।",
    "Choose the language used by ASTRIX for your account. Your choice is saved and only affects you.":"अपने खाते के लिए ASTRIX की भाषा चुनें। आपकी पसंद सेव होगी और केवल आप पर लागू होगी।",
    "Only the person who opened this menu can change its language.":"केवल इस मेनू को खोलने वाला व्यक्ति भाषा बदल सकता है।",
    "Your Museum is already active!":"आपका संग्रहालय पहले से सक्रिय है!","No active expedition!":"कोई सक्रिय अभियान नहीं है!",
    "Your expedition team is already digging!":"आपकी अभियान टीम पहले से खुदाई कर रही है!",
    "You need to own this pass before toggling it.":"इसे चालू या बंद करने से पहले यह पास आपके पास होना चाहिए।",
    "You don't own this item yet.":"यह वस्तु अभी आपके पास नहीं है।","No entries found.":"कोई प्रविष्टि नहीं मिली।",
    "No results found.":"कोई परिणाम नहीं मिला।","Current Team":"वर्तमान टीम","Team Slots":"टीम स्लॉट",
    "Select a character":"पात्र चुनें","Select an armament":"हथियार चुनें","Daily Reward":"दैनिक इनाम",
    "Vote Reward":"वोट इनाम","Expedition Dispatched!":"अभियान रवाना हो गया!","Claim Rewards":"इनाम प्राप्त करें",
    "Not enough Coins.":"पर्याप्त सिक्के नहीं हैं।","Purchase successful!":"खरीद सफल रही!",
    "Settings":"सेटिंग","Enabled":"चालू","Disabled":"बंद","On":"चालू","Off":"बंद","Yes":"हाँ","No":"नहीं",
})



_BANNER_COPY = {
"vi":{"ARCHIVE INDEX":"DANH MỤC LƯU TRỮ","MULTIVERSE CATALOG":"BÁCH KHOA ĐA VŨ TRỤ","Filter the archive • Choose an entry with the Discord controls below":"Lọc kho lưu trữ • Chọn mục bằng các nút Discord bên dưới","DISCOVERED":"ĐÃ KHÁM PHÁ","CHARACTER DETAIL":"CHI TIẾT NHÂN VẬT","ACTIVE TEAM":"ĐỘI HÌNH HIỆN TẠI","YOUR ACTIVE TEAM":"ĐỘI HÌNH CỦA BẠN","Interactive slot, character & armament loadout preview":"Xem trước vị trí, nhân vật và vũ khí đang trang bị","UNLOCKED ROSTER":"BỘ SƯU TẬP ĐÃ MỞ KHÓA","Unlocked characters, armaments & shard restoration progress":"Nhân vật, vũ khí đã mở khóa và tiến độ khôi phục mảnh ghép","ON DISPLAY":"ĐANG TRƯNG BÀY","TOTAL SYNERGY":"TỔNG CỘNG HƯỞNG","ACTIVE GAMES":"TRÒ CHƠI ĐANG HOẠT ĐỘNG","CURATOR PROFILE":"HỒ SƠ GIÁM TUYỂN","OVERVIEW":"TỔNG QUAN","TEAM":"ĐỘI HÌNH","RESOURCES":"TÀI NGUYÊN","PROGRESSION":"PHÁT TRIỂN","YOUR RESOURCES":"TÀI NGUYÊN CỦA BẠN","COLLECTION PROGRESS":"TIẾN ĐỘ BỘ SƯU TẬP","CHARACTERS":"NHÂN VẬT","ARMAMENTS":"VŨ KHÍ","RELICS":"DI VẬT","PAGE":"TRANG","RARITY":"ĐỘ HIẾM","GAME":"TRÒ CHƠI","LEVEL":"CẤP","EQUIPMENT":"TRANG BỊ","RESTORATION":"KHÔI PHỤC","OWNED":"ĐÃ SỞ HỮU","MISSING":"CÒN THIẾU","EMPTY":"TRỐNG","SELECTED":"ĐANG CHỌN","NO ARTWORK":"KHÔNG CÓ HÌNH MINH HỌA","FRAGMENTS":"MẢNH GHÉP","ARCHIVE":"LƯU TRỮ","DETAILS":"CHI TIẾT","FILTER":"LỌC","RESULTS":"KẾT QUẢ","CATALOG":"DANH MỤC","COMPLETION":"HOÀN THÀNH","EDIT WITH DISCORD CONTROLS":"CHỈNH SỬA BẰNG NÚT DISCORD"},
"ja":{"ARCHIVE INDEX":"アーカイブ索引","MULTIVERSE CATALOG":"マルチバース図鑑","Filter the archive • Choose an entry with the Discord controls below":"アーカイブを絞り込み • 下のDiscord操作から項目を選択","DISCOVERED":"発見済み","CHARACTER DETAIL":"キャラクター詳細","ACTIVE TEAM":"現在のチーム","YOUR ACTIVE TEAM":"あなたのチーム","Interactive slot, character & armament loadout preview":"スロット・キャラクター・装備のプレビュー","UNLOCKED ROSTER":"解放済みコレクション","Unlocked characters, armaments & shard restoration progress":"解放済みキャラクター・装備と欠片の復元状況","ON DISPLAY":"展示中","TOTAL SYNERGY":"総シナジー","ACTIVE GAMES":"プレイ中のゲーム","CURATOR PROFILE":"キュレータープロフィール","OVERVIEW":"概要","TEAM":"チーム","RESOURCES":"リソース","PROGRESSION":"進行状況","YOUR RESOURCES":"所持リソース","COLLECTION PROGRESS":"コレクション進捗","CHARACTERS":"キャラクター","ARMAMENTS":"装備","RELICS":"遺物","PAGE":"ページ","RARITY":"レアリティ","GAME":"ゲーム","LEVEL":"レベル","EQUIPMENT":"装備","RESTORATION":"復元","OWNED":"所持済み","MISSING":"未所持","EMPTY":"空き","SELECTED":"選択中","NO ARTWORK":"画像なし","FRAGMENTS":"欠片","ARCHIVE":"アーカイブ","DETAILS":"詳細","FILTER":"絞り込み","RESULTS":"結果","CATALOG":"図鑑","COMPLETION":"達成率","EDIT WITH DISCORD CONTROLS":"Discord操作で編集"},
"zh-CN":{"ARCHIVE INDEX":"档案索引","MULTIVERSE CATALOG":"多元宇宙图鉴","Filter the archive • Choose an entry with the Discord controls below":"筛选档案 • 使用下方 Discord 控件选择条目","DISCOVERED":"已发现","CHARACTER DETAIL":"角色详情","ACTIVE TEAM":"当前队伍","YOUR ACTIVE TEAM":"你的队伍","Interactive slot, character & armament loadout preview":"队伍槽位、角色与武装预览","UNLOCKED ROSTER":"已解锁收藏","Unlocked characters, armaments & shard restoration progress":"已解锁角色、武装与碎片修复进度","ON DISPLAY":"正在展出","TOTAL SYNERGY":"总协同效果","ACTIVE GAMES":"当前游戏","CURATOR PROFILE":"馆长档案","OVERVIEW":"总览","TEAM":"队伍","RESOURCES":"资源","PROGRESSION":"成长进度","YOUR RESOURCES":"你的资源","COLLECTION PROGRESS":"收藏进度","CHARACTERS":"角色","ARMAMENTS":"武装","RELICS":"遗物","PAGE":"页码","RARITY":"稀有度","GAME":"游戏","LEVEL":"等级","EQUIPMENT":"装备","RESTORATION":"修复","OWNED":"已拥有","MISSING":"缺失","EMPTY":"空位","SELECTED":"已选择","NO ARTWORK":"暂无图片","FRAGMENTS":"碎片","ARCHIVE":"档案","DETAILS":"详情","FILTER":"筛选","RESULTS":"结果","CATALOG":"图鉴","COMPLETION":"完成度","EDIT WITH DISCORD CONTROLS":"使用 Discord 控件编辑"},
"hi":{"ARCHIVE INDEX":"अभिलेख सूची","MULTIVERSE CATALOG":"मल्टीवर्स संग्रह","Filter the archive • Choose an entry with the Discord controls below":"अभिलेख फ़िल्टर करें • नीचे दिए Discord नियंत्रणों से प्रविष्टि चुनें","DISCOVERED":"खोजे गए","CHARACTER DETAIL":"पात्र विवरण","ACTIVE TEAM":"सक्रिय टीम","YOUR ACTIVE TEAM":"आपकी सक्रिय टीम","Interactive slot, character & armament loadout preview":"स्लॉट, पात्र और हथियार का पूर्वावलोकन","UNLOCKED ROSTER":"अनलॉक संग्रह","Unlocked characters, armaments & shard restoration progress":"अनलॉक पात्र, हथियार और शार्ड पुनर्स्थापन प्रगति","ON DISPLAY":"प्रदर्शित","TOTAL SYNERGY":"कुल तालमेल","ACTIVE GAMES":"सक्रिय गेम","CURATOR PROFILE":"क्यूरेटर प्रोफ़ाइल","OVERVIEW":"अवलोकन","TEAM":"टीम","RESOURCES":"संसाधन","PROGRESSION":"प्रगति","YOUR RESOURCES":"आपके संसाधन","COLLECTION PROGRESS":"संग्रह प्रगति","CHARACTERS":"पात्र","ARMAMENTS":"हथियार","RELICS":"अवशेष","PAGE":"पृष्ठ","RARITY":"दुर्लभता","GAME":"गेम","LEVEL":"स्तर","EQUIPMENT":"उपकरण","RESTORATION":"पुनर्स्थापन","OWNED":"प्राप्त","MISSING":"बाकी","EMPTY":"खाली","SELECTED":"चयनित","NO ARTWORK":"चित्र उपलब्ध नहीं","FRAGMENTS":"टुकड़े","ARCHIVE":"अभिलेख","DETAILS":"विवरण","FILTER":"फ़िल्टर","RESULTS":"परिणाम","CATALOG":"संग्रह","COMPLETION":"पूर्णता","EDIT WITH DISCORD CONTROLS":"Discord नियंत्रणों से संपादित करें"} }
for _locale, _entries in _BANNER_COPY.items():
    PHRASES.setdefault(_locale, {}).update(_entries)


_BANNER_EXTRA = {
"vi":{"YOUR MULTIVERSE JOURNEY":"HÀNH TRÌNH ĐA VŨ TRỤ CỦA BẠN","EVERY DISCOVERY HAS A PLACE":"MỌI KHÁM PHÁ ĐỀU CÓ VỊ TRÍ RIÊNG","CURATE  /  DISPLAY  /  ASCEND":"SƯU TẦM  /  TRƯNG BÀY  /  THĂNG TIẾN","BUILD YOUR MULTIVERSE LINEUP":"XÂY DỰNG ĐỘI HÌNH ĐA VŨ TRỤ","ASTRAL EXCHANGE":"SÀN GIAO DỊCH TINH TÚ","UPGRADE YOUR COLLECTION":"NÂNG CẤP BỘ SƯU TẬP","CALL FORTH YOUR NEXT DISCOVERY":"TRIỆU HỒI KHÁM PHÁ TIẾP THEO","ASTRAL SUMMON":"TRIỆU HỒI TINH TÚ","SUMMON":"TRIỆU HỒI","DISCOVER":"KHÁM PHÁ","COMPLETE YOUR COLLECTION":"HOÀN THIỆN BỘ SƯU TẬP","POOL":"BỂ TRIỆU HỒI","CURRENCY":"TIỀN TỆ","MYTHIC":"THẦN THOẠI","LEGEND":"HUYỀN THOẠI","LEGENDARY":"HUYỀN THOẠI","EPIC":"SỬ THI","RARE":"HIẾM","COMMON":"PHỔ THÔNG"},
"ja":{"YOUR MULTIVERSE JOURNEY":"あなたのマルチバースの旅","EVERY DISCOVERY HAS A PLACE":"すべての発見に居場所がある","CURATE  /  DISPLAY  /  ASCEND":"収集  /  展示  /  上昇","BUILD YOUR MULTIVERSE LINEUP":"マルチバースの編成を構築","ASTRAL EXCHANGE":"星界取引所","UPGRADE YOUR COLLECTION":"コレクションを強化","CALL FORTH YOUR NEXT DISCOVERY":"次の発見を呼び起こそう","ASTRAL SUMMON":"星界召喚","SUMMON":"召喚","DISCOVER":"発見","COMPLETE YOUR COLLECTION":"コレクションを完成","POOL":"召喚プール","CURRENCY":"通貨","MYTHIC":"神話","LEGEND":"伝説","LEGENDARY":"伝説","EPIC":"エピック","RARE":"レア","COMMON":"コモン"},
"zh-CN":{"YOUR MULTIVERSE JOURNEY":"你的多元宇宙旅程","EVERY DISCOVERY HAS A PLACE":"每一次发现都有归属","CURATE  /  DISPLAY  /  ASCEND":"收藏  /  展示  /  进阶","BUILD YOUR MULTIVERSE LINEUP":"组建你的多元宇宙队伍","ASTRAL EXCHANGE":"星界交易所","UPGRADE YOUR COLLECTION":"升级你的收藏","CALL FORTH YOUR NEXT DISCOVERY":"召唤下一次发现","ASTRAL SUMMON":"星界召唤","SUMMON":"召唤","DISCOVER":"发现","COMPLETE YOUR COLLECTION":"完成你的收藏","POOL":"召唤池","CURRENCY":"货币","MYTHIC":"神话","LEGEND":"传说","LEGENDARY":"传说","EPIC":"史诗","RARE":"稀有","COMMON":"普通"},
"hi":{"YOUR MULTIVERSE JOURNEY":"आपकी मल्टीवर्स यात्रा","EVERY DISCOVERY HAS A PLACE":"हर खोज का अपना स्थान है","CURATE  /  DISPLAY  /  ASCEND":"संग्रह  /  प्रदर्शन  /  उन्नति","BUILD YOUR MULTIVERSE LINEUP":"अपनी मल्टीवर्स टीम बनाएँ","ASTRAL EXCHANGE":"एस्ट्रल एक्सचेंज","UPGRADE YOUR COLLECTION":"अपना संग्रह अपग्रेड करें","CALL FORTH YOUR NEXT DISCOVERY":"अगली खोज को बुलाएँ","ASTRAL SUMMON":"एस्ट्रल समन","SUMMON":"समन","DISCOVER":"खोजें","COMPLETE YOUR COLLECTION":"अपना संग्रह पूरा करें","POOL":"पूल","CURRENCY":"मुद्रा","MYTHIC":"पौराणिक","LEGEND":"किंवदंती","LEGENDARY":"किंवदंती","EPIC":"महाकाव्य","RARE":"दुर्लभ","COMMON":"सामान्य"} }
for _locale, _entries in _BANNER_EXTRA.items():
    PHRASES.setdefault(_locale, {}).update(_entries)


_BANNER_DEEP = {
"vi":{
"ARCHIVE ENTRY":"MỤC LƯU TRỮ","NO ENTRIES MATCH THESE FILTERS":"KHÔNG CÓ MỤC NÀO PHÙ HỢP BỘ LỌC","ARTWORK UNAVAILABLE":"KHÔNG CÓ HÌNH MINH HỌA","NOTHING UNLOCKED ON THIS PAGE YET":"CHƯA CÓ VẬT PHẨM NÀO ĐƯỢC MỞ KHÓA Ở TRANG NÀY","NO ART":"KHÔNG CÓ ẢNH","UNIT ART":"ẢNH NHÂN VẬT","RELIC ART":"ẢNH DI VẬT","NONE YET":"CHƯA CÓ","ACTIVE":"ĐANG HOẠT ĐỘNG","PASSIVE  /  ARMAMENT":"NỘI TẠI  /  VŨ KHÍ","CHARACTER + ARMAMENT":"NHÂN VẬT + VŨ KHÍ","COIN BUFF":"TĂNG XU","DROP LUCK":"MAY MẮN RƠI ĐỒ","TEAM SYNERGY":"CỘNG HƯỞNG ĐỘI HÌNH","EXTRA DROP":"RƠI THÊM","TEAM BUFFS":"HIỆU ỨNG ĐỘI HÌNH","PROFILE  ·  TEAM":"HỒ SƠ  ·  ĐỘI HÌNH","PROFILE  ·  RESOURCES":"HỒ SƠ  ·  TÀI NGUYÊN","PROFILE  ·  PROGRESSION":"HỒ SƠ  ·  PHÁT TRIỂN","RESOURCES  /  VAULT":"TÀI NGUYÊN  /  KHO LƯU TRỮ","PROGRESSION  /  ARCHIVE":"PHÁT TRIỂN  /  LƯU TRỮ","ACTIVE TEAM LINEUP":"ĐỘI HÌNH ĐANG DÙNG","NOT SCORED":"CHƯA CHẤM ĐIỂM","WEAPON ARCHIVE":"KHO VŨ KHÍ","ARMAMENT RESONANCE":"CỘNG HƯỞNG VŨ KHÍ","BUILD OVERVIEW":"TỔNG QUAN BUILD","BUILD EQUIPMENT":"TRANG BỊ BUILD","BUILD SYNERGY":"CỘNG HƯỞNG BUILD","BUILD ADVANCED":"BUILD NÂNG CAO","BEST COMPATIBLE WEAPON":"VŨ KHÍ TƯƠNG THÍCH NHẤT","CHARACTER ART":"ẢNH NHÂN VẬT","ASTRIX FIT":"ĐỘ PHÙ HỢP ASTRIX","UNRANKED":"CHƯA XẾP HẠNG","WEAPON FAMILY":"DÒNG VŨ KHÍ","RANKED ALTERNATIVES":"LỰA CHỌN THAY THẾ ĐÃ XẾP HẠNG","FIT SCORE BREAKDOWN":"PHÂN TÍCH ĐIỂM PHÙ HỢP","EFFECT":"HIỆU ỨNG","UPTIME":"THỜI GIAN DUY TRÌ","ROLE":"VAI TRÒ","FLEX":"LINH HOẠT","CHARACTER PROFILE":"HỒ SƠ NHÂN VẬT","CHARACTER ARTWORK":"HÌNH MINH HỌA NHÂN VẬT","RECOMMENDED BUILD":"BUILD ĐỀ XUẤT","WEAPON FIT":"ĐỘ PHÙ HỢP VŨ KHÍ","BUILD SNAPSHOT":"TỔNG QUAN BUILD","GAMEPLAY FOCUS":"TRỌNG TÂM LỐI CHƠI","WEAPON RANKING":"XẾP HẠNG VŨ KHÍ","ALTERNATIVE WEAPONS":"VŨ KHÍ THAY THẾ","EQUIPMENT AFFINITY & STAT PRIORITY":"ĐỘ TƯƠNG THÍCH TRANG BỊ & ƯU TIÊN CHỈ SỐ","ASTRIX STAT PRIORITY":"ƯU TIÊN CHỈ SỐ ASTRIX","FOCUS TAGS":"NHÃN TRỌNG TÂM","TEAM SYNERGY BLUEPRINT":"SƠ ĐỒ CỘNG HƯỞNG ĐỘI HÌNH","ASTRIX SYNERGY LOGIC":"LOGIC CỘNG HƯỞNG ASTRIX","CROSS-GAME BONDS":"LIÊN KẾT XUYÊN GAME","ASTRIX BOND":"LIÊN KẾT ASTRIX","COMBAT LOOP & SKILL PRIORITY":"VÒNG LẶP CHIẾN ĐẤU & ƯU TIÊN KỸ NĂNG","ROTATION / COMBAT LOOP":"VÒNG XOAY / CHU TRÌNH CHIẾN ĐẤU","SKILL PRIORITY":"ƯU TIÊN KỸ NĂNG","EQUIPMENT AFFINITY":"ĐỘ TƯƠNG THÍCH TRANG BỊ","WEAPON FIT METHODOLOGY":"PHƯƠNG PHÁP ĐÁNH GIÁ ĐỘ PHÙ HỢP VŨ KHÍ","SECTION":"MỤC","LORE":"CỐT TRUYỆN","FAMILY UNVERIFIED":"CHƯA XÁC MINH NHÓM"},
"ja":{
"ARCHIVE ENTRY":"アーカイブ項目","NO ENTRIES MATCH THESE FILTERS":"条件に一致する項目はありません","ARTWORK UNAVAILABLE":"画像を利用できません","NOTHING UNLOCKED ON THIS PAGE YET":"このページには未解放の項目があります","NO ART":"画像なし","UNIT ART":"キャラクター画像","RELIC ART":"遺物画像","NONE YET":"まだありません","ACTIVE":"有効","PASSIVE  /  ARMAMENT":"パッシブ  /  装備","CHARACTER + ARMAMENT":"キャラクター + 装備","COIN BUFF":"コインボーナス","DROP LUCK":"ドロップ運","TEAM SYNERGY":"チームシナジー","EXTRA DROP":"追加ドロップ","TEAM BUFFS":"チームバフ","PROFILE  ·  TEAM":"プロフィール  ·  チーム","PROFILE  ·  RESOURCES":"プロフィール  ·  リソース","PROFILE  ·  PROGRESSION":"プロフィール  ·  進行","RESOURCES  /  VAULT":"リソース  /  保管庫","PROGRESSION  /  ARCHIVE":"進行  /  アーカイブ","ACTIVE TEAM LINEUP":"現在のチーム編成","NOT SCORED":"未評価","WEAPON ARCHIVE":"武器アーカイブ","ARMAMENT RESONANCE":"装備共鳴","BUILD OVERVIEW":"ビルド概要","BUILD EQUIPMENT":"ビルド装備","BUILD SYNERGY":"ビルドシナジー","BUILD ADVANCED":"ビルド詳細","BEST COMPATIBLE WEAPON":"最適な武器","CHARACTER ART":"キャラクター画像","ASTRIX FIT":"ASTRIX適合度","UNRANKED":"ランキング外","WEAPON FAMILY":"武器種","RANKED ALTERNATIVES":"ランク付き代替候補","FIT SCORE BREAKDOWN":"適合スコア内訳","EFFECT":"効果","UPTIME":"稼働率","ROLE":"役割","FLEX":"自由枠","CHARACTER PROFILE":"キャラクタープロフィール","CHARACTER ARTWORK":"キャラクターアート","RECOMMENDED BUILD":"おすすめビルド","WEAPON FIT":"武器適合度","BUILD SNAPSHOT":"ビルド概要","GAMEPLAY FOCUS":"プレイ方針","WEAPON RANKING":"武器ランキング","ALTERNATIVE WEAPONS":"代替武器","EQUIPMENT AFFINITY & STAT PRIORITY":"装備適性とステータス優先度","ASTRIX STAT PRIORITY":"ASTRIXステータス優先度","FOCUS TAGS":"注目タグ","TEAM SYNERGY BLUEPRINT":"チームシナジー設計","ASTRIX SYNERGY LOGIC":"ASTRIXシナジー仕様","CROSS-GAME BONDS":"ゲーム横断ボンド","ASTRIX BOND":"ASTRIXボンド","COMBAT LOOP & SKILL PRIORITY":"戦闘ループとスキル優先度","ROTATION / COMBAT LOOP":"ローテーション / 戦闘ループ","SKILL PRIORITY":"スキル優先度","EQUIPMENT AFFINITY":"装備適性","WEAPON FIT METHODOLOGY":"武器適合度の評価方法","SECTION":"セクション","LORE":"ストーリー","FAMILY UNVERIFIED":"系統未確認"},
"zh-CN":{
"ARCHIVE ENTRY":"档案条目","NO ENTRIES MATCH THESE FILTERS":"没有符合筛选条件的条目","ARTWORK UNAVAILABLE":"图片暂不可用","NOTHING UNLOCKED ON THIS PAGE YET":"本页尚无已解锁内容","NO ART":"暂无图片","UNIT ART":"角色图片","RELIC ART":"遗物图片","NONE YET":"暂无","ACTIVE":"生效中","PASSIVE  /  ARMAMENT":"被动  /  武装","CHARACTER + ARMAMENT":"角色 + 武装","COIN BUFF":"金币加成","DROP LUCK":"掉落运气","TEAM SYNERGY":"队伍协同","EXTRA DROP":"额外掉落","TEAM BUFFS":"队伍增益","PROFILE  ·  TEAM":"档案  ·  队伍","PROFILE  ·  RESOURCES":"档案  ·  资源","PROFILE  ·  PROGRESSION":"档案  ·  成长","RESOURCES  /  VAULT":"资源  /  仓库","PROGRESSION  /  ARCHIVE":"成长  /  档案","ACTIVE TEAM LINEUP":"当前队伍阵容","NOT SCORED":"尚未评分","WEAPON ARCHIVE":"武器档案","ARMAMENT RESONANCE":"武装共鸣","BUILD OVERVIEW":"配装总览","BUILD EQUIPMENT":"配装装备","BUILD SYNERGY":"配装协同","BUILD ADVANCED":"高级配装","BEST COMPATIBLE WEAPON":"最佳适配武器","CHARACTER ART":"角色图片","ASTRIX FIT":"ASTRIX适配度","UNRANKED":"未排名","WEAPON FAMILY":"武器类型","RANKED ALTERNATIVES":"已排名替代选项","FIT SCORE BREAKDOWN":"适配评分明细","EFFECT":"效果","UPTIME":"覆盖时间","ROLE":"定位","FLEX":"灵活位","CHARACTER PROFILE":"角色档案","CHARACTER ARTWORK":"角色立绘","RECOMMENDED BUILD":"推荐配装","WEAPON FIT":"武器适配度","BUILD SNAPSHOT":"配装摘要","GAMEPLAY FOCUS":"玩法重点","WEAPON RANKING":"武器排名","ALTERNATIVE WEAPONS":"替代武器","EQUIPMENT AFFINITY & STAT PRIORITY":"装备适配与属性优先级","ASTRIX STAT PRIORITY":"ASTRIX属性优先级","FOCUS TAGS":"重点标签","TEAM SYNERGY BLUEPRINT":"队伍协同方案","ASTRIX SYNERGY LOGIC":"ASTRIX协同逻辑","CROSS-GAME BONDS":"跨游戏羁绊","ASTRIX BOND":"ASTRIX羁绊","COMBAT LOOP & SKILL PRIORITY":"战斗循环与技能优先级","ROTATION / COMBAT LOOP":"循环 / 战斗流程","SKILL PRIORITY":"技能优先级","EQUIPMENT AFFINITY":"装备适配","WEAPON FIT METHODOLOGY":"武器适配评估方法","SECTION":"章节","LORE":"背景故事","FAMILY UNVERIFIED":"系列未验证"},
"hi":{
"ARCHIVE ENTRY":"अभिलेख प्रविष्टि","NO ENTRIES MATCH THESE FILTERS":"इन फ़िल्टर से कोई प्रविष्टि मेल नहीं खाती","ARTWORK UNAVAILABLE":"चित्र उपलब्ध नहीं","NOTHING UNLOCKED ON THIS PAGE YET":"इस पृष्ठ पर अभी कुछ अनलॉक नहीं हुआ","NO ART":"चित्र नहीं","UNIT ART":"पात्र चित्र","RELIC ART":"अवशेष चित्र","NONE YET":"अभी कुछ नहीं","ACTIVE":"सक्रिय","PASSIVE  /  ARMAMENT":"निष्क्रिय  /  हथियार","CHARACTER + ARMAMENT":"पात्र + हथियार","COIN BUFF":"सिक्का बोनस","DROP LUCK":"ड्रॉप भाग्य","TEAM SYNERGY":"टीम तालमेल","EXTRA DROP":"अतिरिक्त ड्रॉप","TEAM BUFFS":"टीम बफ़","PROFILE  ·  TEAM":"प्रोफ़ाइल  ·  टीम","PROFILE  ·  RESOURCES":"प्रोफ़ाइल  ·  संसाधन","PROFILE  ·  PROGRESSION":"प्रोफ़ाइल  ·  प्रगति","RESOURCES  /  VAULT":"संसाधन  /  भंडार","PROGRESSION  /  ARCHIVE":"प्रगति  /  अभिलेख","ACTIVE TEAM LINEUP":"सक्रिय टीम लाइनअप","NOT SCORED":"स्कोर नहीं किया गया","WEAPON ARCHIVE":"हथियार अभिलेख","ARMAMENT RESONANCE":"हथियार अनुनाद","BUILD OVERVIEW":"बिल्ड अवलोकन","BUILD EQUIPMENT":"बिल्ड उपकरण","BUILD SYNERGY":"बिल्ड तालमेल","BUILD ADVANCED":"उन्नत बिल्ड","BEST COMPATIBLE WEAPON":"सबसे उपयुक्त हथियार","CHARACTER ART":"पात्र चित्र","ASTRIX FIT":"ASTRIX अनुकूलता","UNRANKED":"बिना रैंक","WEAPON FAMILY":"हथियार प्रकार","RANKED ALTERNATIVES":"रैंक वाले विकल्प","FIT SCORE BREAKDOWN":"अनुकूलता स्कोर विवरण","EFFECT":"प्रभाव","UPTIME":"सक्रिय अवधि","ROLE":"भूमिका","FLEX":"लचीला","CHARACTER PROFILE":"पात्र प्रोफ़ाइल","CHARACTER ARTWORK":"पात्र चित्रकला","RECOMMENDED BUILD":"अनुशंसित बिल्ड","WEAPON FIT":"हथियार अनुकूलता","BUILD SNAPSHOT":"बिल्ड सारांश","GAMEPLAY FOCUS":"गेमप्ले फोकस","WEAPON RANKING":"हथियार रैंकिंग","ALTERNATIVE WEAPONS":"वैकल्पिक हथियार","EQUIPMENT AFFINITY & STAT PRIORITY":"उपकरण अनुकूलता और स्टैट प्राथमिकता","ASTRIX STAT PRIORITY":"ASTRIX स्टैट प्राथमिकता","FOCUS TAGS":"फोकस टैग","TEAM SYNERGY BLUEPRINT":"टीम तालमेल योजना","ASTRIX SYNERGY LOGIC":"ASTRIX तालमेल तर्क","CROSS-GAME BONDS":"क्रॉस-गेम बॉन्ड","ASTRIX BOND":"ASTRIX बॉन्ड","COMBAT LOOP & SKILL PRIORITY":"कॉम्बैट लूप और स्किल प्राथमिकता","ROTATION / COMBAT LOOP":"रोटेशन / कॉम्बैट लूप","SKILL PRIORITY":"स्किल प्राथमिकता","EQUIPMENT AFFINITY":"उपकरण अनुकूलता","WEAPON FIT METHODOLOGY":"हथियार अनुकूलता पद्धति","SECTION":"अनुभाग","LORE":"कथा","FAMILY UNVERIFIED":"परिवार सत्यापित नहीं"} }
for _locale, _entries in _BANNER_DEEP.items():
    PHRASES.setdefault(_locale, {}).update(_entries)

# Complete sentence-level translations for command help and interactive guidance.
# Exact sentences are matched before shorter labels to prevent mixed-language copy.
_HELP_COPY = {
"vi": {
"⌕ Browse & search":"⌕ Duyệt và tìm kiếm",
"Run a game command without a name to browse its local image roster. Press Search to filter by a full or partial name; spelling suggestions are shown for close matches. Add a character name to open its saved build image.":"Dùng lệnh game mà không nhập tên nhân vật để xem danh sách ảnh có sẵn. Nhấn Tìm kiếm để lọc theo tên đầy đủ hoặc một phần tên. Nếu tên nhập gần đúng, ASTRIX sẽ gợi ý những kết quả phù hợp. Nhập tên nhân vật để mở ảnh hướng dẫn build đã lưu.",
"Explore ASTRIX character build dossiers and compatible Armament recommendations. These research guides are separate from your owned Museum collection and do not change your saved loadout.":"Khám phá hồ sơ build nhân vật và các lựa chọn vũ khí tương thích do ASTRIX tổng hợp. Đây là tài liệu tham khảo riêng, không thuộc bộ sưu tập Bảo tàng và không làm thay đổi trang bị bạn đã lưu.",
"Character build image commands":"Lệnh xem ảnh build nhân vật",
"Run a help command to open your own Help Center.":"Hãy dùng lệnh help để mở Trung tâm trợ giúp của riêng bạn.",
"Choose a section below. The Museum Guide is split into short, clickable command categories.":"Chọn một mục bên dưới. Hướng dẫn Bảo tàng được chia thành các nhóm lệnh ngắn, có thể mở bằng nút tương tác.",
"Use Open Interactive Hub for the live game panels.":"Dùng Mở trung tâm tương tác để truy cập các giao diện trò chơi.",
"Core commands only. Select another category to switch pages.":"Chỉ hiển thị các lệnh chính. Chọn nhóm khác để chuyển trang.",
"Choose a category below to view its commands. Each page keeps the command list short and easy to scan.":"Chọn một nhóm bên dưới để xem các lệnh liên quan. Mỗi trang được trình bày ngắn gọn, dễ theo dõi.",
"Help shape the next version of ASTRIX. Send a clear idea, report a bug or suggest an improvement. Your submission is private and reviewed by the owner.":"Góp phần hoàn thiện phiên bản ASTRIX tiếp theo bằng cách gửi ý tưởng, báo lỗi hoặc đề xuất cải tiến. Nội dung bạn gửi chỉ chủ bot xem xét.",
"Press Send Suggestion and include a short title plus enough detail to reproduce or understand the idea. Similar submissions are grouped for review.":"Nhấn Gửi đề xuất, đặt tiêu đề ngắn và mô tả đủ chi tiết để người phát triển hiểu hoặc tái hiện vấn đề. Những đề xuất tương tự sẽ được nhóm lại để xem xét.",
"Character dossiers, weapon comparisons and five game image archives.":"Hồ sơ nhân vật, so sánh vũ khí và kho ảnh của năm trò chơi.",
"Seven short command categories. Open it, then choose a button.":"Bảy nhóm lệnh ngắn gọn. Mở hướng dẫn rồi chọn nhóm bằng nút bên dưới.",
"Feature ideas, balance feedback and bug reports.":"Ý tưởng tính năng, góp ý cân bằng và báo lỗi.",
"Press Send Suggestion":"Nhấn Gửi đề xuất",
},
"ja": {
"⌕ Browse & search":"⌕ 閲覧・検索",
"Run a game command without a name to browse its local image roster. Press Search to filter by a full or partial name; spelling suggestions are shown for close matches. Add a character name to open its saved build image.":"キャラクター名を指定せずにゲームコマンドを実行すると、保存済み画像一覧を閲覧できます。「検索」を押すと、名前の全部または一部で絞り込めます。入力名が近い場合は候補が表示されます。キャラクター名を指定すると、保存済みのビルド画像が開きます。",
"Explore ASTRIX character build dossiers and compatible Armament recommendations. These research guides are separate from your owned Museum collection and do not change your saved loadout.":"ASTRIXのキャラクタービルド資料と相性の良い装備候補を確認できます。これらのガイドはミュージアムの所持コレクションとは別の参考資料で、保存済みの装備編成には影響しません。",
"Character build image commands":"キャラクタービルド画像コマンド",
"Run a help command to open your own Help Center.":"ヘルプコマンドを実行して、自分専用のヘルプセンターを開いてください。",
"Choose a section below. The Museum Guide is split into short, clickable command categories.":"下から項目を選択してください。ミュージアムガイドは、ボタンで開ける短いコマンドカテゴリに分かれています。",
"Use Open Interactive Hub for the live game panels.":"「インタラクティブハブを開く」からゲーム画面にアクセスできます。",
"Core commands only. Select another category to switch pages.":"主要コマンドのみを表示しています。別のカテゴリを選ぶとページが切り替わります。",
"Choose a category below to view its commands. Each page keeps the command list short and easy to scan.":"下からカテゴリを選ぶと関連コマンドを確認できます。各ページは見やすいよう簡潔にまとめています。",
"Help shape the next version of ASTRIX. Send a clear idea, report a bug or suggest an improvement. Your submission is private and reviewed by the owner.":"ASTRIXの次のバージョンづくりにご協力ください。アイデア、バグ報告、改善案を送信できます。送信内容は非公開で、オーナーが確認します。",
"Press Send Suggestion and include a short title plus enough detail to reproduce or understand the idea. Similar submissions are grouped for review.":"「提案を送信」を押し、短いタイトルと内容を理解・再現できるだけの詳細を入力してください。類似する提案はまとめて確認します。",
"Character dossiers, weapon comparisons and five game image archives.":"キャラクター資料、武器比較、5つのゲームの画像アーカイブ。",
"Seven short command categories. Open it, then choose a button.":"7つの簡潔なコマンドカテゴリ。開いてボタンを選択してください。",
"Feature ideas, balance feedback and bug reports.":"機能のアイデア、バランス調整の意見、バグ報告。",
"Press Send Suggestion":"「提案を送信」を押してください",
},
"zh-CN": {
"⌕ Browse & search":"⌕ 浏览与搜索",
"Run a game command without a name to browse its local image roster. Press Search to filter by a full or partial name; spelling suggestions are shown for close matches. Add a character name to open its saved build image.":"运行游戏指令时不填写角色名称，即可浏览本地图片列表。点击“搜索”可按完整名称或部分名称筛选；输入名称接近时，系统会提供匹配建议。输入角色名称即可打开已保存的配装图片。",
"Explore ASTRIX character build dossiers and compatible Armament recommendations. These research guides are separate from your owned Museum collection and do not change your saved loadout.":"浏览 ASTRIX 角色配装档案及适配武装推荐。这些攻略资料独立于博物馆收藏，不会更改你已保存的装备配置。",
"Character build image commands":"角色配装图片指令",
"Run a help command to open your own Help Center.":"运行帮助指令以打开个人帮助中心。",
"Choose a section below. The Museum Guide is split into short, clickable command categories.":"请从下方选择一个栏目。博物馆指南分为多个简短的指令分类，可点击按钮查看。",
"Use Open Interactive Hub for the live game panels.":"点击“打开互动中心”进入游戏互动界面。",
"Core commands only. Select another category to switch pages.":"这里只列出核心指令。选择其他分类即可切换页面。",
"Choose a category below to view its commands. Each page keeps the command list short and easy to scan.":"选择下方分类以查看相关指令。每页内容简洁，方便快速浏览。",
"Help shape the next version of ASTRIX. Send a clear idea, report a bug or suggest an improvement. Your submission is private and reviewed by the owner.":"帮助我们完善下一版 ASTRIX。你可以提交想法、报告问题或提出改进建议。提交内容仅供机器人所有者查看。",
"Press Send Suggestion and include a short title plus enough detail to reproduce or understand the idea. Similar submissions are grouped for review.":"点击“发送建议”，填写简短标题，并提供足够的信息以便理解或复现问题。相似建议会归类后统一审核。",
"Character dossiers, weapon comparisons and five game image archives.":"角色档案、武装对比以及五款游戏的图片库。",
"Seven short command categories. Open it, then choose a button.":"七个简明指令分类。打开后点击对应按钮即可。",
"Feature ideas, balance feedback and bug reports.":"功能建议、平衡性反馈与问题报告。",
"Press Send Suggestion":"点击“发送建议”",
},
"hi": {
"⌕ Browse & search":"⌕ ब्राउज़ और खोजें",
"Run a game command without a name to browse its local image roster. Press Search to filter by a full or partial name; spelling suggestions are shown for close matches. Add a character name to open its saved build image.":"स्थानीय चित्र सूची देखने के लिए गेम कमांड बिना पात्र का नाम दिए चलाएँ। पूरे या आंशिक नाम से फ़िल्टर करने के लिए Search दबाएँ। मिलते-जुलते नामों के सुझाव भी दिखाए जाएँगे। पात्र का नाम देने पर उसका सहेजा गया बिल्ड चित्र खुलेगा।",
"Explore ASTRIX character build dossiers and compatible Armament recommendations. These research guides are separate from your owned Museum collection and do not change your saved loadout.":"ASTRIX के पात्र बिल्ड विवरण और उपयुक्त हथियार सुझाव देखें। ये मार्गदर्शिकाएँ आपके Museum संग्रह से अलग हैं और आपके सहेजे गए उपकरणों को नहीं बदलतीं।",
"Character build image commands":"पात्र बिल्ड चित्र कमांड",
"Run a help command to open your own Help Center.":"अपना Help Center खोलने के लिए help कमांड चलाएँ।",
"Choose a section below. The Museum Guide is split into short, clickable command categories.":"नीचे एक अनुभाग चुनें। Museum Guide छोटे कमांड समूहों में बाँटा गया है, जिन्हें बटन से खोला जा सकता है।",
"Use Open Interactive Hub for the live game panels.":"गेम के इंटरैक्टिव पैनल खोलने के लिए Open Interactive Hub चुनें।",
"Core commands only. Select another category to switch pages.":"यहाँ केवल मुख्य कमांड हैं। दूसरा समूह चुनकर पेज बदलें।",
"Choose a category below to view its commands. Each page keeps the command list short and easy to scan.":"कमांड देखने के लिए नीचे एक समूह चुनें। हर पेज को संक्षिप्त और आसानी से पढ़ने योग्य रखा गया है।",
"Help shape the next version of ASTRIX. Send a clear idea, report a bug or suggest an improvement. Your submission is private and reviewed by the owner.":"ASTRIX के अगले संस्करण को बेहतर बनाने में मदद करें। अपना विचार, बग रिपोर्ट या सुधार सुझाव भेजें। आपका संदेश निजी रहेगा और केवल मालिक इसकी समीक्षा करेगा।",
"Press Send Suggestion and include a short title plus enough detail to reproduce or understand the idea. Similar submissions are grouped for review.":"Send Suggestion दबाएँ और छोटा शीर्षक तथा समस्या समझने या दोहराने के लिए पर्याप्त विवरण दें। मिलते-जुलते सुझावों की एक साथ समीक्षा की जाएगी।",
"Character dossiers, weapon comparisons and five game image archives.":"पात्र विवरण, हथियार तुलना और पाँच गेम की चित्र सूची।",
"Seven short command categories. Open it, then choose a button.":"सात संक्षिप्त कमांड समूह। खोलें और बटन चुनें।",
"Feature ideas, balance feedback and bug reports.":"नई सुविधाओं के विचार, संतुलन सुझाव और बग रिपोर्ट।",
"Press Send Suggestion":"Send Suggestion दबाएँ",
},
}
for _locale, _entries in _HELP_COPY.items():
    PHRASES.setdefault(_locale, {}).update(_entries)

# Help navigation and page labels are translated as complete UI labels.
_HELP_LABELS = {
"vi": {"Build & Weapon":"Build và Vũ khí","Museum Guide":"Hướng dẫn Bảo tàng","Suggestions":"Góp ý","Language":"Ngôn ngữ","Open Interactive Hub":"Mở Trung tâm tương tác","Send Suggestion":"Gửi đề xuất","Character Build Guide":"Hướng dẫn Build nhân vật","Weapon / Armament Guide":"Hướng dẫn Vũ khí","Quick Start":"Bắt đầu nhanh","Commands":"Lệnh","What can you send?":"Bạn có thể gửi nội dung gì?","How it works":"Cách hoạt động","Start":"Bắt đầu","Expeditions":"Thám hiểm","Economy":"Kinh tế","Events":"Sự kiện","Controls":"Điều khiển","01 / Start & Daily":"01 / Khởi đầu và hằng ngày","02 / Collection":"02 / Bộ sưu tập","03 / Expeditions":"03 / Thám hiểm","04 / Museum & Economy":"04 / Bảo tàng và kinh tế","05 / Team & Armaments":"05 / Đội hình và vũ khí","06 / Events & Community":"06 / Sự kiện và cộng đồng","07 / Interactive & Accessibility":"07 / Tương tác và trợ năng"},
"ja": {"Build & Weapon":"ビルド・武器","Museum Guide":"ミュージアムガイド","Suggestions":"ご意見・提案","Language":"言語","Open Interactive Hub":"インタラクティブハブを開く","Send Suggestion":"提案を送信","Character Build Guide":"キャラクタービルドガイド","Weapon / Armament Guide":"武器ガイド","Quick Start":"クイックスタート","Commands":"コマンド","What can you send?":"送信できる内容","How it works":"利用方法","Start":"開始","Expeditions":"遠征","Economy":"経済","Events":"イベント","Controls":"操作","01 / Start & Daily":"01 / 開始・デイリー","02 / Collection":"02 / コレクション","03 / Expeditions":"03 / 遠征","04 / Museum & Economy":"04 / ミュージアム・経済","05 / Team & Armaments":"05 / チーム・装備","06 / Events & Community":"06 / イベント・コミュニティ","07 / Interactive & Accessibility":"07 / 操作・アクセシビリティ"},
"zh-CN": {"Build & Weapon":"配装与武装","Museum Guide":"博物馆指南","Suggestions":"意见与建议","Language":"语言","Open Interactive Hub":"打开互动中心","Send Suggestion":"发送建议","Character Build Guide":"角色配装指南","Weapon / Armament Guide":"武装指南","Quick Start":"快速开始","Commands":"指令","What can you send?":"可以提交什么？","How it works":"使用方式","Start":"开始","Expeditions":"远征","Economy":"经济","Events":"活动","Controls":"操作","01 / Start & Daily":"01 / 开始与每日","02 / Collection":"02 / 收藏","03 / Expeditions":"03 / 远征","04 / Museum & Economy":"04 / 博物馆与经济","05 / Team & Armaments":"05 / 队伍与武装","06 / Events & Community":"06 / 活动与社区","07 / Interactive & Accessibility":"07 / 互动与无障碍"},
"hi": {"Build & Weapon":"बिल्ड और हथियार","Museum Guide":"Museum मार्गदर्शिका","Suggestions":"सुझाव","Language":"भाषा","Open Interactive Hub":"इंटरैक्टिव हब खोलें","Send Suggestion":"सुझाव भेजें","Character Build Guide":"पात्र बिल्ड मार्गदर्शिका","Weapon / Armament Guide":"हथियार मार्गदर्शिका","Quick Start":"त्वरित शुरुआत","Commands":"कमांड","What can you send?":"आप क्या भेज सकते हैं?","How it works":"यह कैसे काम करता है","Start":"शुरू करें","Expeditions":"अभियान","Economy":"अर्थव्यवस्था","Events":"इवेंट","Controls":"नियंत्रण","01 / Start & Daily":"01 / शुरुआत और दैनिक","02 / Collection":"02 / संग्रह","03 / Expeditions":"03 / अभियान","04 / Museum & Economy":"04 / Museum और अर्थव्यवस्था","05 / Team & Armaments":"05 / टीम और हथियार","06 / Events & Community":"06 / इवेंट और समुदाय","07 / Interactive & Accessibility":"07 / इंटरैक्शन और सुगमता"},
}
for _locale, _entries in _HELP_LABELS.items():
    PHRASES.setdefault(_locale, {}).update(_entries)

# Shared status, settings and Help Center feedback copy.
# Remaining search and selection prompts shared by the Build and Bond archives.
PHRASES["vi"].update({
    "Select a character to open its Build Guide...":"Chọn nhân vật để mở hướng dẫn Build...",
    "Enter a character name, e.g. Kafka or Jean":"Nhập tên nhân vật, ví dụ Kafka hoặc Jean",
})
PHRASES["ja"].update({
    "Select a character to open its Build Guide...":"キャラクターを選択してビルドガイドを開く...",
    "Enter a character name, e.g. Kafka or Jean":"キャラクター名を入力（例：Kafka、Jean）",
})
PHRASES["zh-CN"].update({
    "Select a character to open its Build Guide...":"选择角色以打开配装指南...",
    "Enter a character name, e.g. Kafka or Jean":"输入角色名称，例如 Kafka 或 Jean",
})
PHRASES["hi"].update({
    "Select a character to open its Build Guide...":"Build गाइड खोलने के लिए पात्र चुनें...",
    "Enter a character name, e.g. Kafka or Jean":"पात्र का नाम दर्ज करें, जैसे Kafka या Jean",
})
# Small structural labels that appear inside dynamic Build archive summaries.
PHRASES["vi"].update({"BUILD ARCHIVE":"KHO BUILD","CHARACTERS FOUND":"NHÂN VẬT ĐƯỢC TÌM THẤY","PAGE":"TRANG"})
PHRASES["ja"].update({"BUILD ARCHIVE":"ビルドアーカイブ","CHARACTERS FOUND":"キャラクターが見つかりました","PAGE":"ページ"})
PHRASES["zh-CN"].update({"BUILD ARCHIVE":"配装图鉴","CHARACTERS FOUND":"找到的角色","PAGE":"页"})
PHRASES["hi"].update({"BUILD ARCHIVE":"बिल्ड आर्काइव","CHARACTERS FOUND":"पात्र मिले","PAGE":"पृष्ठ"})
# Exact embed titles and build-command help copy used by public commands.
PHRASES["vi"].update({
    "✦ ASTRIX  /  ASTRAL EXCHANGE":"✦ ASTRIX  /  SÀN GIAO DỊCH TINH TÚ",
    "✦ ASTRIX  /  ACHIEVEMENT ARCHIVE":"✦ ASTRIX  /  KHO THÀNH TỰU",
    "✦ ASTRIX  /  BOND ARCHIVE":"✦ ASTRIX  /  KHO LIÊN KẾT",
    "⌨️ Server Custom Command Shortcuts":"⌨️ Phím tắt lệnh tùy chỉnh của máy chủ",
    "⛏️ Expedition Rewards Claimed":"⛏️ Đã nhận thưởng thám hiểm",
    "📊 Multiverse Restoration Progress":"📊 Tiến độ khôi phục Đa vũ trụ",
    "💎 Archaeological Geode Gacha & Inventory":"💎 Gacha Geode khảo cổ và kho đồ",
    "🏆 Multiverse Museum Leaderboard":"🏆 Bảng xếp hạng Bảo tàng Đa vũ trụ",
    "⚔️ Your Armament Loadout":"⚔️ Bộ vũ khí của bạn",
    "✧ Your Armament Resonance":"✧ Cộng hưởng vũ khí của bạn",
    "Open the searchable Build archive with `a build` or a character guide with `a build <character>`":"Mở kho Build có thể tìm kiếm bằng `a build` hoặc xem hướng dẫn bằng `a build <character>`",
})
PHRASES["ja"].update({
    "✦ ASTRIX  /  ASTRAL EXCHANGE":"✦ ASTRIX  /  星界取引所",
    "✦ ASTRIX  /  ACHIEVEMENT ARCHIVE":"✦ ASTRIX  /  実績アーカイブ",
    "✦ ASTRIX  /  BOND ARCHIVE":"✦ ASTRIX  /  ボンドアーカイブ",
    "⌨️ Server Custom Command Shortcuts":"⌨️ サーバー用カスタムコマンドショートカット",
    "⛏️ Expedition Rewards Claimed":"⛏️ 遠征報酬を受け取りました",
    "📊 Multiverse Restoration Progress":"📊 マルチバース修復の進捗",
    "💎 Archaeological Geode Gacha & Inventory":"💎 考古ジオードガチャとインベントリ",
    "🏆 Multiverse Museum Leaderboard":"🏆 マルチバースミュージアムランキング",
    "⚔️ Your Armament Loadout":"⚔️ 装備編成",
    "✧ Your Armament Resonance":"✧ 装備共鳴",
    "Open the searchable Build archive with `a build` or a character guide with `a build <character>`":"`a build` で検索可能なビルドアーカイブを開くか、`a build <character>` でキャラクターガイドを表示",
})
PHRASES["zh-CN"].update({
    "✦ ASTRIX  /  ASTRAL EXCHANGE":"✦ ASTRIX  /  星界交易所",
    "✦ ASTRIX  /  ACHIEVEMENT ARCHIVE":"✦ ASTRIX  /  成就图鉴",
    "✦ ASTRIX  /  BOND ARCHIVE":"✦ ASTRIX  /  羁绊图鉴",
    "⌨️ Server Custom Command Shortcuts":"⌨️ 服务器自定义指令快捷方式",
    "⛏️ Expedition Rewards Claimed":"⛏️ 已领取远征奖励",
    "📊 Multiverse Restoration Progress":"📊 多元宇宙修复进度",
    "💎 Archaeological Geode Gacha & Inventory":"💎 考古晶石抽取与背包",
    "🏆 Multiverse Museum Leaderboard":"🏆 多元宇宙博物馆排行榜",
    "⚔️ Your Armament Loadout":"⚔️ 你的武装配置",
    "✧ Your Armament Resonance":"✧ 你的武装共鸣",
    "Open the searchable Build archive with `a build` or a character guide with `a build <character>`":"使用 `a build` 打开可搜索的配装图鉴，或使用 `a build <character>` 查看角色攻略",
})
PHRASES["hi"].update({
    "✦ ASTRIX  /  ASTRAL EXCHANGE":"✦ ASTRIX  /  एस्ट्रल एक्सचेंज",
    "✦ ASTRIX  /  ACHIEVEMENT ARCHIVE":"✦ ASTRIX  /  उपलब्धि आर्काइव",
    "✦ ASTRIX  /  BOND ARCHIVE":"✦ ASTRIX  /  बंधन आर्काइव",
    "⌨️ Server Custom Command Shortcuts":"⌨️ सर्वर कस्टम कमांड शॉर्टकट",
    "⛏️ Expedition Rewards Claimed":"⛏️ अभियान पुरस्कार प्राप्त हुए",
    "📊 Multiverse Restoration Progress":"📊 मल्टीवर्स पुनर्स्थापन प्रगति",
    "💎 Archaeological Geode Gacha & Inventory":"💎 पुरातात्विक जियोड गाचा और इन्वेंटरी",
    "🏆 Multiverse Museum Leaderboard":"🏆 मल्टीवर्स म्यूज़ियम लीडरबोर्ड",
    "⚔️ Your Armament Loadout":"⚔️ आपका हथियार सेटअप",
    "✧ Your Armament Resonance":"✧ आपका हथियार अनुनाद",
    "Open the searchable Build archive with `a build` or a character guide with `a build <character>`":"खोजने योग्य Build आर्काइव के लिए `a build` चलाएँ या पात्र गाइड के लिए `a build <character>` चलाएँ",
})

# Help-center descriptions for every public Museum command.
PHRASES["vi"].update({
    "Create or manage custom command shortcuts for this server":"Tạo hoặc quản lý phím tắt lệnh riêng cho máy chủ này",
    "View your full Multiverse Museum Curator Profile":"Xem hồ sơ Giám tuyển Bảo tàng Đa vũ trụ của bạn",
    "View & claim quick Daily Quests":"Xem và nhận nhiệm vụ hằng ngày",
    "Browse Passes, Buffs & Items or buy/toggle/use them":"Xem, mua, bật/tắt hoặc sử dụng thẻ, hiệu ứng và vật phẩm",
    "Enable or disable text-first accessible screens":"Bật hoặc tắt giao diện ưu tiên văn bản để dễ truy cập",
    "Open the unified ASTRIX navigation hub":"Mở trung tâm điều hướng ASTRIX",
    "Create your Museum profile & claim Starter Gift":"Tạo hồ sơ Bảo tàng và nhận quà khởi đầu",
    "Start an AFK excavation expedition":"Bắt đầu chuyến thám hiểm khai quật AFK",
    "Collect Coins, fragments & Geode stones from your expedition":"Thu thập Xu, mảnh vỡ và đá Geode từ chuyến thám hiểm",
    "Choose your preferred ASTRIX language":"Chọn ngôn ngữ ASTRIX bạn muốn sử dụng",
    "View your Museum displays, level & passive income":"Xem khu trưng bày, cấp độ và thu nhập thụ động của Bảo tàng",
    "ASTRIX — Multiverse Index (Text View)":"ASTRIX — Danh mục Đa vũ trụ (Dạng văn bản)",
    "Track your artifact restoration progress":"Theo dõi tiến độ khôi phục cổ vật",
    "Browse your owned Armaments, Curios, Geodes, fragments & items":"Xem vũ khí, cổ vật, Geode, mảnh vỡ và vật phẩm bạn sở hữu",
    "ASTRIX — Supply Crate Results (Text View)":"ASTRIX — Kết quả Hòm tiếp tế (Dạng văn bản)",
    "View & buy Geode Stones for gacha pulls":"Xem và mua đá Geode để quay gacha",
    "Crack open Ancient Geode Stones for Rare+ relics":"Mở đá Geode cổ để nhận di vật từ bậc Hiếm trở lên",
    "Check active Server Geode Event & rates":"Xem sự kiện Geode của máy chủ và tỷ lệ hiện tại",
    "View Achievements & equip Titles":"Xem thành tựu và trang bị danh hiệu",
    "Equip an unlocked Achievement Title for stat buffs":"Trang bị danh hiệu thành tựu đã mở khóa để nhận tăng chỉ số",
    "View server Museum rankings":"Xem bảng xếp hạng Bảo tàng của máy chủ",
    "Check Coins, active Title, Geodes & cooldowns":"Kiểm tra Xu, danh hiệu đang dùng, Geode và thời gian hồi",
    "Claim daily Coins & streak bonus":"Nhận Xu hằng ngày và thưởng chuỗi đăng nhập",
    "Vote for ASTRIX and open the voting page":"Bình chọn cho ASTRIX và mở trang bình chọn",
    "Equip an owned armament to one of your characters":"Trang bị vũ khí bạn sở hữu cho một nhân vật",
    "Unequip the armament from one of your characters":"Tháo vũ khí khỏi nhân vật",
    "Open your team and equip its highest-scoring owned Armaments":"Mở đội hình và tự trang bị vũ khí sở hữu có điểm cao nhất",
    "View your equipped character armaments and signature bonds":"Xem vũ khí đang trang bị và liên kết đặc trưng của nhân vật",
    "Open the ASTRIX Weapon Archive for Signature and compatible alternatives":"Mở Kho Vũ khí ASTRIX để xem vũ khí đặc trưng và lựa chọn tương thích",
    "Open the searchable Build archive with a build command or a character guide with a character name":"Mở kho Build có thể tìm kiếm bằng lệnh build hoặc xem hướng dẫn bằng tên nhân vật",
    "Match your owned armaments to curated character recommendations":"Đối chiếu vũ khí bạn sở hữu với đề xuất dành cho từng nhân vật",
    "Browse and search the ASTRIX Bond Archive":"Khám phá và tìm kiếm Kho Liên kết ASTRIX",
    "Search Bond Archive":"Tìm trong Kho Liên kết",
    "View active global events, cooldowns & consumables":"Xem sự kiện toàn cầu, thời gian hồi và vật phẩm tiêu hao đang hoạt động",
    "View quick summary of your Museum, geodes & shop buffs":"Xem nhanh Bảo tàng, Geode và hiệu ứng cửa hàng",
    "Assign a character to a team slot (1-4)":"Gán nhân vật vào vị trí đội hình (1-4)",
    "Equip an unlocked Armament onto a character":"Trang bị vũ khí đã mở khóa cho nhân vật",
    "Unequip an Armament from a character":"Tháo vũ khí khỏi nhân vật",
    "Clear all characters from your team":"Xóa toàn bộ nhân vật khỏi đội hình",
})
PHRASES["ja"].update({
    "Create or manage custom command shortcuts for this server":"このサーバー用のカスタムコマンドショートカットを作成・管理",
    "View your full Multiverse Museum Curator Profile":"マルチバースミュージアムのキュレータープロフィールを表示",
    "View & claim quick Daily Quests":"デイリークエストを確認して受け取る",
    "Browse Passes, Buffs & Items or buy/toggle/use them":"パス、バフ、アイテムを確認・購入・切り替え・使用",
    "Enable or disable text-first accessible screens":"テキスト優先のアクセシブル画面を有効・無効にする",
    "Open the unified ASTRIX navigation hub":"ASTRIX統合ナビゲーションハブを開く",
    "Create your Museum profile & claim Starter Gift":"ミュージアムプロフィールを作成して初回ギフトを受け取る",
    "Start an AFK excavation expedition":"AFK発掘遠征を開始",
    "Collect Coins, fragments & Geode stones from your expedition":"遠征でコイン、欠片、ジオードストーンを収集",
    "Choose your preferred ASTRIX language":"ASTRIXの表示言語を選択",
    "View your Museum displays, level & passive income":"ミュージアムの展示、レベル、放置収入を確認",
    "ASTRIX — Multiverse Index (Text View)":"ASTRIX — マルチバース図鑑（テキスト表示）",
    "Track your artifact restoration progress":"遺物の修復進捗を確認",
    "Browse your owned Armaments, Curios, Geodes, fragments & items":"所持している装備、骨董品、ジオード、欠片、アイテムを閲覧",
    "ASTRIX — Supply Crate Results (Text View)":"ASTRIX — 補給箱の結果（テキスト表示）",
    "View & buy Geode Stones for gacha pulls":"ガチャ用ジオードストーンを確認・購入",
    "Crack open Ancient Geode Stones for Rare+ relics":"古代ジオードストーンを開封してレア以上の遺物を獲得",
    "Check active Server Geode Event & rates":"サーバーのジオードイベントと確率を確認",
    "View Achievements & equip Titles":"実績を確認して称号を装備",
    "Equip an unlocked Achievement Title for stat buffs":"解放済み実績称号を装備してステータス強化を獲得",
    "View server Museum rankings":"サーバーのミュージアムランキングを確認",
    "Check Coins, active Title, Geodes & cooldowns":"コイン、使用中の称号、ジオード、クールダウンを確認",
    "Claim daily Coins & streak bonus":"デイリーコインと連続ログインボーナスを受け取る",
    "Vote for ASTRIX and open the voting page":"ASTRIXに投票して投票ページを開く",
    "Equip an owned armament to one of your characters":"所持している装備をキャラクターに装着",
    "Unequip the armament from one of your characters":"キャラクターの装備を外す",
    "Open your team and equip its highest-scoring owned Armaments":"チームを開き、所持装備の中からスコアが最も高いものを自動装着",
    "View your equipped character armaments and signature bonds":"キャラクターの装備と専用ボンドを確認",
    "Open the ASTRIX Weapon Archive for Signature and compatible alternatives":"ASTRIX武器アーカイブでモチーフ武器と適合する代替武器を確認",
    "Open the searchable Build archive with a build command or a character guide with a character name":"build コマンドで検索可能なビルドアーカイブを開くか、キャラクター名でガイドを表示",
    "Match your owned armaments to curated character recommendations":"所持装備をキャラクター別のおすすめと照合",
    "Browse and search the ASTRIX Bond Archive":"ASTRIXボンドアーカイブを閲覧・検索",
    "Search Bond Archive":"ボンドアーカイブを検索",
    "View active global events, cooldowns & consumables":"開催中のグローバルイベント、クールダウン、消耗品を確認",
    "View quick summary of your Museum, geodes & shop buffs":"ミュージアム、ジオード、ショップバフの概要を確認",
    "Assign a character to a team slot (1-4)":"チームスロット（1～4）にキャラクターを割り当て",
    "Equip an unlocked Armament onto a character":"解放済み装備をキャラクターに装着",
    "Unequip an Armament from a character":"キャラクターの装備を外す",
    "Clear all characters from your team":"チームからすべてのキャラクターを外す",
})
PHRASES["zh-CN"].update({
    "Create or manage custom command shortcuts for this server":"创建或管理此服务器的自定义指令快捷方式",
    "View your full Multiverse Museum Curator Profile":"查看你的多元宇宙博物馆馆长档案",
    "View & claim quick Daily Quests":"查看并领取每日任务",
    "Browse Passes, Buffs & Items or buy/toggle/use them":"浏览、购买、切换或使用通行证、增益和物品",
    "Enable or disable text-first accessible screens":"启用或停用文本优先的无障碍界面",
    "Open the unified ASTRIX navigation hub":"打开 ASTRIX 统一导航中心",
    "Create your Museum profile & claim Starter Gift":"创建博物馆档案并领取新手礼包",
    "Start an AFK excavation expedition":"开始 AFK 挖掘远征",
    "Collect Coins, fragments & Geode stones from your expedition":"从远征中收集金币、碎片和晶石",
    "Choose your preferred ASTRIX language":"选择 ASTRIX 的显示语言",
    "View your Museum displays, level & passive income":"查看博物馆展品、等级和被动收入",
    "ASTRIX — Multiverse Index (Text View)":"ASTRIX — 多元宇宙图鉴（文本版）",
    "Track your artifact restoration progress":"追踪遗物修复进度",
    "Browse your owned Armaments, Curios, Geodes, fragments & items":"浏览你拥有的武装、古玩、晶石、碎片和物品",
    "ASTRIX — Supply Crate Results (Text View)":"ASTRIX — 补给箱结果（文本版）",
    "View & buy Geode Stones for gacha pulls":"查看并购买用于抽取的晶石",
    "Crack open Ancient Geode Stones for Rare+ relics":"开启远古晶石以获得稀有及以上品质的遗物",
    "Check active Server Geode Event & rates":"查看服务器晶石活动和当前概率",
    "View Achievements & equip Titles":"查看成就并装备称号",
    "Equip an unlocked Achievement Title for stat buffs":"装备已解锁的成就称号以获得属性加成",
    "View server Museum rankings":"查看服务器博物馆排行榜",
    "Check Coins, active Title, Geodes & cooldowns":"查看金币、当前称号、晶石和冷却时间",
    "Claim daily Coins & streak bonus":"领取每日金币和连续签到奖励",
    "Vote for ASTRIX and open the voting page":"为 ASTRIX 投票并打开投票页面",
    "Equip an owned armament to one of your characters":"为角色装备你拥有的武装",
    "Unequip the armament from one of your characters":"卸下角色身上的武装",
    "Open your team and equip its highest-scoring owned Armaments":"打开队伍并自动装备评分最高的已拥有武装",
    "View your equipped character armaments and signature bonds":"查看角色当前装备和专属羁绊",
    "Open the ASTRIX Weapon Archive for Signature and compatible alternatives":"打开 ASTRIX 武器图鉴，查看专属武器和适配替代品",
    "Open the searchable Build archive with a build command or a character guide with a character name":"使用 build 指令打开可搜索的配装图鉴，或输入角色名称查看攻略",
    "Match your owned armaments to curated character recommendations":"将你拥有的武装与角色推荐进行匹配",
    "Browse and search the ASTRIX Bond Archive":"浏览并搜索 ASTRIX 羁绊图鉴",
    "Search Bond Archive":"搜索羁绊图鉴",
    "View active global events, cooldowns & consumables":"查看正在进行的全球活动、冷却时间和消耗品",
    "View quick summary of your Museum, geodes & shop buffs":"快速查看博物馆、晶石和商店增益概况",
    "Assign a character to a team slot (1-4)":"将角色分配到队伍位置（1-4）",
    "Equip an unlocked Armament onto a character":"为角色装备已解锁的武装",
    "Unequip an Armament from a character":"卸下角色的武装",
    "Clear all characters from your team":"清空队伍中的所有角色",
})
PHRASES["hi"].update({
    "Create or manage custom command shortcuts for this server":"इस सर्वर के लिए कस्टम कमांड शॉर्टकट बनाएँ या प्रबंधित करें",
    "View your full Multiverse Museum Curator Profile":"अपनी मल्टीवर्स म्यूज़ियम क्यूरेटर प्रोफ़ाइल देखें",
    "View & claim quick Daily Quests":"दैनिक क्वेस्ट देखें और प्राप्त करें",
    "Browse Passes, Buffs & Items or buy/toggle/use them":"पास, बफ़ और आइटम देखें, खरीदें, चालू/बंद करें या उपयोग करें",
    "Enable or disable text-first accessible screens":"टेक्स्ट-आधारित सुलभ स्क्रीन चालू या बंद करें",
    "Open the unified ASTRIX navigation hub":"एकीकृत ASTRIX नेविगेशन हब खोलें",
    "Create your Museum profile & claim Starter Gift":"अपनी म्यूज़ियम प्रोफ़ाइल बनाएँ और शुरुआती उपहार लें",
    "Start an AFK excavation expedition":"AFK खुदाई अभियान शुरू करें",
    "Collect Coins, fragments & Geode stones from your expedition":"अभियान से कॉइन, टुकड़े और जियोड स्टोन इकट्ठा करें",
    "Choose your preferred ASTRIX language":"अपनी पसंदीदा ASTRIX भाषा चुनें",
    "View your Museum displays, level & passive income":"अपने म्यूज़ियम प्रदर्शन, स्तर और निष्क्रिय आय देखें",
    "ASTRIX — Multiverse Index (Text View)":"ASTRIX — मल्टीवर्स सूची (टेक्स्ट दृश्य)",
    "Track your artifact restoration progress":"कलाकृति पुनर्स्थापन प्रगति देखें",
    "Browse your owned Armaments, Curios, Geodes, fragments & items":"अपने हथियार, क्यूरियो, जियोड, टुकड़े और आइटम देखें",
    "ASTRIX — Supply Crate Results (Text View)":"ASTRIX — सप्लाई क्रेट परिणाम (टेक्स्ट दृश्य)",
    "View & buy Geode Stones for gacha pulls":"गाचा पुल के लिए जियोड स्टोन देखें और खरीदें",
    "Crack open Ancient Geode Stones for Rare+ relics":"रेयर या उससे बेहतर अवशेष पाने के लिए प्राचीन जियोड स्टोन खोलें",
    "Check active Server Geode Event & rates":"सर्वर जियोड इवेंट और दरें देखें",
    "View Achievements & equip Titles":"उपलब्धियाँ देखें और शीर्षक लगाएँ",
    "Equip an unlocked Achievement Title for stat buffs":"आँकड़ों के बोनस के लिए अनलॉक उपलब्धि शीर्षक लगाएँ",
    "View server Museum rankings":"सर्वर म्यूज़ियम रैंकिंग देखें",
    "Check Coins, active Title, Geodes & cooldowns":"कॉइन, सक्रिय शीर्षक, जियोड और कूलडाउन देखें",
    "Claim daily Coins & streak bonus":"दैनिक कॉइन और लगातार लॉगिन बोनस लें",
    "Vote for ASTRIX and open the voting page":"ASTRIX के लिए वोट करें और वोटिंग पेज खोलें",
    "Equip an owned armament to one of your characters":"अपने पात्रों में से किसी एक को अपना हथियार दें",
    "Unequip the armament from one of your characters":"अपने पात्र से हथियार हटाएँ",
    "Open your team and equip its highest-scoring owned Armaments":"अपनी टीम खोलें और सबसे अधिक स्कोर वाले स्वामित्व वाले हथियार लगाएँ",
    "View your equipped character armaments and signature bonds":"अपने पात्रों के सुसज्जित हथियार और विशेष बंधन देखें",
    "Open the ASTRIX Weapon Archive for Signature and compatible alternatives":"विशेष और अनुकूल विकल्प देखने के लिए ASTRIX हथियार आर्काइव खोलें",
    "Open the searchable Build archive with a build command or a character guide with a character name":"build कमांड से खोजने योग्य Build आर्काइव खोलें या पात्र के नाम से गाइड देखें",
    "Match your owned armaments to curated character recommendations":"अपने हथियारों का पात्र अनुशंसाओं से मिलान करें",
    "Browse and search the ASTRIX Bond Archive":"ASTRIX बंधन आर्काइव देखें और खोजें",
    "Search Bond Archive":"बंधन आर्काइव खोजें",
    "View active global events, cooldowns & consumables":"सक्रिय वैश्विक इवेंट, कूलडाउन और उपभोग्य वस्तुएँ देखें",
    "View quick summary of your Museum, geodes & shop buffs":"अपने म्यूज़ियम, जियोड और दुकान बफ़ का त्वरित सारांश देखें",
    "Assign a character to a team slot (1-4)":"टीम स्लॉट (1-4) में पात्र नियुक्त करें",
    "Equip an unlocked Armament onto a character":"पात्र को अनलॉक हथियार दें",
    "Unequip an Armament from a character":"पात्र से हथियार हटाएँ",
    "Clear all characters from your team":"अपनी टीम से सभी पात्र हटाएँ",
})

# Shared banner and detail labels used by the image-first Museum panels.
PHRASES["vi"].update({
    "ARCHIVE INDEX":"DANH MỤC LƯU TRỮ","MULTIVERSE CATALOG":"BỘ SƯU TẬP ĐA VŨ TRỤ",
    "NO ART":"CHƯA CÓ HÌNH","ARCHIVE ENTRY":"MỤC LƯU TRỮ","NO ENTRIES MATCH THESE FILTERS":"KHÔNG CÓ MỤC PHÙ HỢP VỚI BỘ LỌC",
    "MYTHIC":"THẦN THOẠI","LEGENDARY":"HUYỀN THOẠI","EPIC":"SỬ THI","RARE":"HIẾM",
    "CHARACTER DETAIL":"CHI TIẾT NHÂN VẬT","SECTION":"MỤC","FRAGMENTS":"MẢNH VỠ","LORE":"TRUYỀN THUYẾT",
    "No additional description available.":"Chưa có mô tả bổ sung.",
    "UNLOCKED COLLECTION":"BỘ SƯU TẬP ĐÃ MỞ KHÓA","Unlocked characters, armaments & shard restoration progress":"Nhân vật, vũ khí đã mở khóa và tiến độ khôi phục mảnh vỡ",
    "UNIT ART":"ẢNH NHÂN VẬT","NOTHING UNLOCKED ON THIS PAGE YET":"CHƯA CÓ MỤC NÀO ĐƯỢC MỞ KHÓA TRÊN TRANG NÀY",
    "MULTIVERSE MUSEUM":"BẢO TÀNG ĐA VŨ TRỤ","RELIC ART":"ẢNH DI VẬT","ACTIVE GAMES":"TRÒ CHƠI ĐANG HOẠT ĐỘNG",
    "NONE YET":"CHƯA CÓ","SELECTED":"ĐÃ CHỌN","EMPTY":"TRỐNG","ACTIVE":"ĐANG HOẠT ĐỘNG",
    "No character assigned to this slot":"Chưa có nhân vật trong vị trí này","No Armament":"Chưa có vũ khí",
    "PASSIVE  /  ARMAMENT":"NỘI TẠI  /  VŨ KHÍ","YOUR ACTIVE TEAM":"ĐỘI HÌNH HIỆN TẠI",
    "Interactive slot, character & armament loadout preview":"Bản xem trước vị trí, nhân vật và vũ khí trong đội hình",
    "EDIT WITH DISCORD CONTROLS":"CHỈNH SỬA BẰNG ĐIỀU KHIỂN DISCORD",
    "CHARACTER + ARMAMENT":"NHÂN VẬT + VŨ KHÍ","COIN BUFF":"TĂNG XU","DROP LUCK":"MAY MẮN RƠI ĐỒ",
    "TEAM SYNERGY":"HIỆU ỨNG ĐỘI","EXTRA DROP":"VẬT PHẨM BỔ SUNG","TEAM BUFFS":"HIỆU ỨNG ĐỘI",
    "RESOURCES  /  VAULT":"TÀI NGUYÊN  /  KHO","PROGRESSION  /  ARCHIVE":"PHÁT TRIỂN  /  LƯU TRỮ",
    "ACTIVE TEAM LINEUP":"ĐỘI HÌNH ĐANG DÙNG","UNKNOWN":"KHÔNG RÕ","No verified weapon fit":"Chưa xác minh được độ tương thích vũ khí",
    "NOT SCORED":"CHƯA CHẤM ĐIỂM","WEAPON ARCHIVE":"KHO VŨ KHÍ","ARMAMENT RESONANCE":"CỘNG HƯỞNG VŨ KHÍ",
    "FAMILY UNVERIFIED":"CHƯA XÁC MINH NHÓM","BUILD OVERVIEW":"TỔNG QUAN BUILD","BUILD EQUIPMENT":"TRANG BỊ BUILD",
    "BUILD SYNERGY":"HIỆU ỨNG BUILD","BUILD ADVANCED":"BUILD NÂNG CAO","BEST COMPATIBLE WEAPON":"VŨ KHÍ TƯƠNG THÍCH NHẤT",
    "CHARACTER ART":"ẢNH NHÂN VẬT","No compatible candidate is indexed.":"Chưa có lựa chọn tương thích trong dữ liệu.",
    "WEAPON FAMILY":"NHÓM VŨ KHÍ","RANKED ALTERNATIVES":"CÁC LỰA CHỌN THAY THẾ THEO XẾP HẠNG",
    "No verified compatible weapon candidates are available.":"Chưa có vũ khí tương thích nào được xác minh.",
    "FIT SCORE BREAKDOWN":"CHI TIẾT ĐIỂM TƯƠNG THÍCH","STATS":"CHỈ SỐ","EFFECT":"HIỆU ỨNG",
    "UPTIME":"THỜI GIAN DUY TRÌ","ROLE":"VAI TRÒ","FLEX":"LINH HOẠT","CHARACTER PROFILE":"HỒ SƠ NHÂN VẬT",
    "CHARACTER ARTWORK":"HÌNH MINH HỌA NHÂN VẬT","RECOMMENDED BUILD":"BUILD ĐỀ XUẤT",
    "WEAPON FIT":"ĐỘ TƯƠNG THÍCH VŨ KHÍ","BUILD SNAPSHOT":"TÓM TẮT BUILD","GAMEPLAY FOCUS":"TRỌNG TÂM LỐI CHƠI",
    "WEAPON RANKING":"XẾP HẠNG VŨ KHÍ","No verified weapon-fit rationale.":"Chưa có giải thích tương thích vũ khí được xác minh.",
    "ALTERNATIVE WEAPONS":"VŨ KHÍ THAY THẾ","EQUIPMENT AFFINITY & STAT PRIORITY":"ĐỘ PHÙ HỢP TRANG BỊ & ƯU TIÊN CHỈ SỐ",
    "No equipment affinity has been curated yet.":"Chưa có dữ liệu về độ phù hợp trang bị.",
    "ASTRIX STAT PRIORITY":"ƯU TIÊN CHỈ SỐ ASTRIX","FOCUS TAGS":"NHÃN TRỌNG TÂM",
    "TEAM SYNERGY BLUEPRINT":"SƠ ĐỒ HIỆU ỨNG ĐỘI","ASTRIX SYNERGY LOGIC":"CƠ CHẾ HIỆU ỨNG ASTRIX",
    "CROSS-GAME BONDS":"LIÊN KẾT XUYÊN GAME","No Cross-Game Bond is recorded for this character.":"Nhân vật này chưa có liên kết xuyên game.",
    "ASTRIX BOND":"LIÊN KẾT ASTRIX","COMBAT LOOP & SKILL PRIORITY":"VÒNG LẶP CHIẾN ĐẤU & ƯU TIÊN KỸ NĂNG",
    "ROTATION / COMBAT LOOP":"VÒNG XOAY / NHỊP CHIẾN ĐẤU","SKILL PRIORITY":"ƯU TIÊN KỸ NĂNG",
    "EQUIPMENT AFFINITY":"ĐỘ PHÙ HỢP TRANG BỊ","WEAPON FIT METHODOLOGY":"PHƯƠNG PHÁP ĐÁNH GIÁ VŨ KHÍ",
})
PHRASES["ja"].update({
    "ARCHIVE INDEX":"アーカイブ索引","MULTIVERSE CATALOG":"マルチバースカタログ","NO ART":"画像なし",
    "ARCHIVE ENTRY":"アーカイブ項目","NO ENTRIES MATCH THESE FILTERS":"条件に一致する項目はありません",
    "MYTHIC":"神話","LEGENDARY":"伝説","EPIC":"エピック","RARE":"レア","CHARACTER DETAIL":"キャラクター詳細",
    "SECTION":"セクション","FRAGMENTS":"欠片","LORE":"設定","No additional description available.":"追加説明はありません。",
    "UNLOCKED COLLECTION":"解放済みコレクション","Unlocked characters, armaments & shard restoration progress":"解放済みキャラクター、装備、欠片の復元状況",
    "UNIT ART":"キャラクター画像","NOTHING UNLOCKED ON THIS PAGE YET":"このページには解放済み項目がありません",
    "MULTIVERSE MUSEUM":"マルチバースミュージアム","RELIC ART":"遺物画像","ACTIVE GAMES":"プレイ中のゲーム",
    "NONE YET":"まだありません","SELECTED":"選択中","EMPTY":"空","ACTIVE":"有効",
    "No character assigned to this slot":"このスロットにキャラクターは設定されていません","No Armament":"装備なし",
    "PASSIVE  /  ARMAMENT":"パッシブ  /  装備","YOUR ACTIVE TEAM":"現在のチーム",
    "Interactive slot, character & armament loadout preview":"スロット、キャラクター、装備編成のプレビュー",
    "EDIT WITH DISCORD CONTROLS":"Discordの操作で編集","CHARACTER + ARMAMENT":"キャラクター + 装備",
    "COIN BUFF":"コイン強化","DROP LUCK":"ドロップ運","TEAM SYNERGY":"チームシナジー",
    "EXTRA DROP":"追加ドロップ","TEAM BUFFS":"チームバフ","RESOURCES  /  VAULT":"リソース  /  保管庫",
    "PROGRESSION  /  ARCHIVE":"進行状況  /  アーカイブ","ACTIVE TEAM LINEUP":"現在のチーム編成",
    "UNKNOWN":"不明","No verified weapon fit":"適合する武器は未確認です","NOT SCORED":"未評価",
    "WEAPON ARCHIVE":"武器アーカイブ","ARMAMENT RESONANCE":"装備共鳴","FAMILY UNVERIFIED":"系統未確認",
    "BUILD OVERVIEW":"ビルド概要","BUILD EQUIPMENT":"ビルド装備","BUILD SYNERGY":"ビルドシナジー",
    "BUILD ADVANCED":"ビルド詳細","BEST COMPATIBLE WEAPON":"最適な適合武器","CHARACTER ART":"キャラクター画像",
    "No compatible candidate is indexed.":"適合候補は登録されていません。","WEAPON FAMILY":"武器系統",
    "RANKED ALTERNATIVES":"代替武器ランキング","No verified compatible weapon candidates are available.":"確認済みの適合武器候補はありません。",
    "FIT SCORE BREAKDOWN":"適合スコアの内訳","STATS":"ステータス","EFFECT":"効果","UPTIME":"効果時間",
    "ROLE":"役割","FLEX":"柔軟性","CHARACTER PROFILE":"キャラクタープロフィール","CHARACTER ARTWORK":"キャラクターアート",
    "RECOMMENDED BUILD":"おすすめビルド","WEAPON FIT":"武器適合度","BUILD SNAPSHOT":"ビルド概要",
    "GAMEPLAY FOCUS":"プレイ方針","WEAPON RANKING":"武器ランキング","No verified weapon-fit rationale.":"武器適合の根拠は未確認です。",
    "ALTERNATIVE WEAPONS":"代替武器","EQUIPMENT AFFINITY & STAT PRIORITY":"装備適性とステータス優先度",
    "No equipment affinity has been curated yet.":"装備適性の情報はまだありません。","ASTRIX STAT PRIORITY":"ASTRIXステータス優先度",
    "FOCUS TAGS":"重点タグ","TEAM SYNERGY BLUEPRINT":"チームシナジー構成","ASTRIX SYNERGY LOGIC":"ASTRIXシナジー判定",
    "CROSS-GAME BONDS":"クロスゲームボンド","No Cross-Game Bond is recorded for this character.":"このキャラクターのクロスゲームボンドは記録されていません。",
    "ASTRIX BOND":"ASTRIXボンド","COMBAT LOOP & SKILL PRIORITY":"戦闘ループとスキル優先度",
    "ROTATION / COMBAT LOOP":"ローテーション / 戦闘ループ","SKILL PRIORITY":"スキル優先度",
    "EQUIPMENT AFFINITY":"装備適性","WEAPON FIT METHODOLOGY":"武器適合の評価方法",
})
PHRASES["zh-CN"].update({
    "ARCHIVE INDEX":"档案索引","MULTIVERSE CATALOG":"多元宇宙目录","NO ART":"暂无图片","ARCHIVE ENTRY":"档案条目",
    "NO ENTRIES MATCH THESE FILTERS":"没有符合筛选条件的条目","MYTHIC":"神话","LEGENDARY":"传说","EPIC":"史诗","RARE":"稀有",
    "CHARACTER DETAIL":"角色详情","SECTION":"栏目","FRAGMENTS":"碎片","LORE":"背景故事","No additional description available.":"暂无补充说明。",
    "UNLOCKED COLLECTION":"已解锁收藏","Unlocked characters, armaments & shard restoration progress":"已解锁角色、武装与碎片修复进度",
    "UNIT ART":"角色图片","NOTHING UNLOCKED ON THIS PAGE YET":"本页暂无已解锁条目","MULTIVERSE MUSEUM":"多元宇宙博物馆",
    "RELIC ART":"遗物图片","ACTIVE GAMES":"正在游玩的游戏","NONE YET":"暂无","SELECTED":"已选择","EMPTY":"空","ACTIVE":"启用",
    "No character assigned to this slot":"此位置尚未分配角色","No Armament":"未装备武装","PASSIVE  /  ARMAMENT":"被动效果  /  武装",
    "YOUR ACTIVE TEAM":"当前队伍","Interactive slot, character & armament loadout preview":"队伍位置、角色与武装配置预览",
    "EDIT WITH DISCORD CONTROLS":"使用 Discord 控件编辑","CHARACTER + ARMAMENT":"角色 + 武装","COIN BUFF":"金币增益",
    "DROP LUCK":"掉落加成","TEAM SYNERGY":"队伍协同","EXTRA DROP":"额外掉落","TEAM BUFFS":"队伍增益",
    "RESOURCES  /  VAULT":"资源  /  仓库","PROGRESSION  /  ARCHIVE":"成长  /  图鉴","ACTIVE TEAM LINEUP":"当前队伍阵容",
    "UNKNOWN":"未知","No verified weapon fit":"尚无已验证的武器适配","NOT SCORED":"未评分","WEAPON ARCHIVE":"武器图鉴",
    "ARMAMENT RESONANCE":"武装共鸣","FAMILY UNVERIFIED":"武器类型未验证","BUILD OVERVIEW":"配装总览",
    "BUILD EQUIPMENT":"配装装备","BUILD SYNERGY":"配装协同","BUILD ADVANCED":"配装进阶",
    "BEST COMPATIBLE WEAPON":"最佳适配武器","CHARACTER ART":"角色图片","No compatible candidate is indexed.":"尚无已收录的适配候选。",
    "WEAPON FAMILY":"武器类型","RANKED ALTERNATIVES":"替代武器排行","No verified compatible weapon candidates are available.":"暂无已验证的适配武器候选。",
    "FIT SCORE BREAKDOWN":"适配评分明细","STATS":"属性","EFFECT":"效果","UPTIME":"持续时间","ROLE":"定位","FLEX":"灵活性",
    "CHARACTER PROFILE":"角色档案","CHARACTER ARTWORK":"角色插画","RECOMMENDED BUILD":"推荐配装","WEAPON FIT":"武器适配",
    "BUILD SNAPSHOT":"配装摘要","GAMEPLAY FOCUS":"玩法重点","WEAPON RANKING":"武器排行","No verified weapon-fit rationale.":"暂无已验证的武器适配依据。",
    "ALTERNATIVE WEAPONS":"替代武器","EQUIPMENT AFFINITY & STAT PRIORITY":"装备适配与属性优先级",
    "No equipment affinity has been curated yet.":"尚未整理装备适配信息。","ASTRIX STAT PRIORITY":"ASTRIX 属性优先级",
    "FOCUS TAGS":"重点标签","TEAM SYNERGY BLUEPRINT":"队伍协同方案","ASTRIX SYNERGY LOGIC":"ASTRIX 协同逻辑",
    "CROSS-GAME BONDS":"跨游戏羁绊","No Cross-Game Bond is recorded for this character.":"该角色尚无跨游戏羁绊记录。",
    "ASTRIX BOND":"ASTRIX 羁绊","COMBAT LOOP & SKILL PRIORITY":"战斗循环与技能优先级",
    "ROTATION / COMBAT LOOP":"循环 / 战斗流程","SKILL PRIORITY":"技能优先级","EQUIPMENT AFFINITY":"装备适配",
    "WEAPON FIT METHODOLOGY":"武器适配评估方法",
})
PHRASES["hi"].update({
    "ARCHIVE INDEX":"अभिलेख सूची","MULTIVERSE CATALOG":"मल्टीवर्स कैटलॉग","NO ART":"चित्र उपलब्ध नहीं","ARCHIVE ENTRY":"आर्काइव प्रविष्टि",
    "NO ENTRIES MATCH THESE FILTERS":"इन फ़िल्टर से कोई प्रविष्टि नहीं मिली","MYTHIC":"मिथिक","LEGENDARY":"लेजेंडरी","EPIC":"एपिक","RARE":"रेयर",
    "CHARACTER DETAIL":"पात्र विवरण","SECTION":"अनुभाग","FRAGMENTS":"टुकड़े","LORE":"कथा","No additional description available.":"अतिरिक्त विवरण उपलब्ध नहीं है।",
    "UNLOCKED COLLECTION":"अनलॉक संग्रह","Unlocked characters, armaments & shard restoration progress":"अनलॉक पात्र, हथियार और शार्ड पुनर्स्थापन प्रगति",
    "UNIT ART":"पात्र चित्र","NOTHING UNLOCKED ON THIS PAGE YET":"इस पेज पर अभी कुछ अनलॉक नहीं है","MULTIVERSE MUSEUM":"मल्टीवर्स संग्रहालय",
    "RELIC ART":"अवशेष चित्र","ACTIVE GAMES":"सक्रिय गेम","NONE YET":"अभी कुछ नहीं","SELECTED":"चुना गया","EMPTY":"खाली","ACTIVE":"सक्रिय",
    "No character assigned to this slot":"इस स्लॉट में कोई पात्र नहीं है","No Armament":"कोई हथियार नहीं","PASSIVE  /  ARMAMENT":"पैसिव  /  हथियार",
    "YOUR ACTIVE TEAM":"आपकी सक्रिय टीम","Interactive slot, character & armament loadout preview":"स्लॉट, पात्र और हथियार सेटअप का इंटरैक्टिव पूर्वावलोकन",
    "EDIT WITH DISCORD CONTROLS":"Discord कंट्रोल से संपादित करें","CHARACTER + ARMAMENT":"पात्र + हथियार",
    "COIN BUFF":"कॉइन बफ़","DROP LUCK":"ड्रॉप भाग्य","TEAM SYNERGY":"टीम तालमेल","EXTRA DROP":"अतिरिक्त ड्रॉप","TEAM BUFFS":"टीम बफ़",
    "RESOURCES  /  VAULT":"संसाधन  /  भंडार","PROGRESSION  /  ARCHIVE":"प्रगति  /  आर्काइव","ACTIVE TEAM LINEUP":"सक्रिय टीम संयोजन",
    "UNKNOWN":"अज्ञात","No verified weapon fit":"हथियार अनुकूलता सत्यापित नहीं","NOT SCORED":"स्कोर नहीं किया गया","WEAPON ARCHIVE":"हथियार आर्काइव",
    "ARMAMENT RESONANCE":"हथियार अनुनाद","FAMILY UNVERIFIED":"श्रेणी सत्यापित नहीं","BUILD OVERVIEW":"Build अवलोकन",
    "BUILD EQUIPMENT":"Build उपकरण","BUILD SYNERGY":"Build तालमेल","BUILD ADVANCED":"उन्नत Build",
    "BEST COMPATIBLE WEAPON":"सबसे उपयुक्त हथियार","CHARACTER ART":"पात्र चित्र","No compatible candidate is indexed.":"कोई उपयुक्त विकल्प सूचीबद्ध नहीं है।",
    "WEAPON FAMILY":"हथियार श्रेणी","RANKED ALTERNATIVES":"क्रमबद्ध वैकल्पिक हथियार","No verified compatible weapon candidates are available.":"कोई सत्यापित उपयुक्त हथियार उपलब्ध नहीं है।",
    "FIT SCORE BREAKDOWN":"अनुकूलता स्कोर विवरण","STATS":"आँकड़े","EFFECT":"प्रभाव","UPTIME":"प्रभाव अवधि","ROLE":"भूमिका","FLEX":"लचीलापन",
    "CHARACTER PROFILE":"पात्र प्रोफ़ाइल","CHARACTER ARTWORK":"पात्र चित्र","RECOMMENDED BUILD":"अनुशंसित Build",
    "WEAPON FIT":"हथियार अनुकूलता","BUILD SNAPSHOT":"Build सारांश","GAMEPLAY FOCUS":"गेमप्ले का केंद्र",
    "WEAPON RANKING":"हथियार रैंकिंग","No verified weapon-fit rationale.":"हथियार अनुकूलता का सत्यापित कारण उपलब्ध नहीं है।",
    "ALTERNATIVE WEAPONS":"वैकल्पिक हथियार","EQUIPMENT AFFINITY & STAT PRIORITY":"उपकरण अनुकूलता और आँकड़ा प्राथमिकता",
    "No equipment affinity has been curated yet.":"उपकरण अनुकूलता की जानकारी अभी तैयार नहीं है।",
    "ASTRIX STAT PRIORITY":"ASTRIX आँकड़ा प्राथमिकता","FOCUS TAGS":"मुख्य टैग",
    "TEAM SYNERGY BLUEPRINT":"टीम तालमेल योजना","ASTRIX SYNERGY LOGIC":"ASTRIX तालमेल प्रणाली",
    "CROSS-GAME BONDS":"क्रॉस-गेम बंधन","No Cross-Game Bond is recorded for this character.":"इस पात्र के लिए कोई क्रॉस-गेम बंधन दर्ज नहीं है।",
    "ASTRIX BOND":"ASTRIX बंधन","COMBAT LOOP & SKILL PRIORITY":"युद्ध चक्र और कौशल प्राथमिकता",
    "ROTATION / COMBAT LOOP":"रोटेशन / युद्ध चक्र","SKILL PRIORITY":"कौशल प्राथमिकता",
    "EQUIPMENT AFFINITY":"उपकरण अनुकूलता","WEAPON FIT METHODOLOGY":"हथियार अनुकूलता मूल्यांकन विधि",
})

# Shared control labels used by Index, Unlock, Museum, Shop, Team and Profile.
PHRASES["vi"].update({
    "Choose Roll Currency...":"Chọn loại tiền để quay...",
    "Game: All":"Trò chơi: Tất cả","Filter by Game...":"Lọc theo trò chơi...","Filter by Tier...":"Lọc theo bậc...",
    "Select an item to view detail...":"Chọn vật phẩm để xem chi tiết...","Prev":"Trước",
    "ARTWORK UNAVAILABLE":"KHÔNG CÓ HÌNH MINH HỌA","ASTRIX  /  ASTRAL SUMMON":"ASTRIX  /  TRIỆU HỒI TINH TÚ",
    "Search your exhibition":"Tìm trong khu trưng bày","Entry name":"Tên mục",
    "Search characters, weapons or relics...":"Tìm nhân vật, vũ khí hoặc di vật...",
    "Sort: A–Z":"Sắp xếp: A–Z","Sort: Z–A":"Sắp xếp: Z–A",
    "Exhibit Type / Alphabetical Sort...":"Loại trưng bày / Sắp xếp theo chữ cái...",
    "Show all supported games":"Hiển thị tất cả trò chơi được hỗ trợ","Filter by Rarity...":"Lọc theo độ hiếm...",
    "Clear Search":"Xóa tìm kiếm","Clear Filters":"Xóa bộ lọc","Curate Now":"Bắt đầu trưng bày",
    "Upgrade Museum":"Nâng cấp Bảo tàng","Refresh":"Làm mới","Search Inventory":"Tìm trong kho đồ",
    "Item name / keyword":"Tên vật phẩm / từ khóa","Search Armaments, Curios, Geodes or items...":"Tìm vũ khí, cổ vật, Geode hoặc vật phẩm...",
    "Choose inventory category...":"Chọn danh mục kho đồ...","Sort inventory alphabetically...":"Sắp xếp kho đồ theo bảng chữ cái...",
    "Choose a Pass, Buff, or Item...":"Chọn thẻ, hiệu ứng hoặc vật phẩm...",
    "Search Museum Index by Name":"Tìm trong danh mục Bảo tàng theo tên","Name / Keyword":"Tên / Từ khóa",
    "e.g. Black Swan, Excalibur, Geode...":"Ví dụ: Black Swan, Excalibur, Geode...",
    "Show all games":"Hiển thị tất cả trò chơi","Select an entry on this page to inspect...":"Chọn một mục trên trang để xem...",
    "Name":"Tên","Hide Detail":"Ẩn chi tiết","ASTRIX  /  ACHIEVEMENT ARCHIVE":"ASTRIX  /  DANH MỤC THÀNH TỰU",
    "Search Armaments":"Tìm vũ khí","Armament name":"Tên vũ khí",
    "Enter the weapon / Light Cone / W-Engine name...":"Nhập tên vũ khí / Nón Ánh Sáng / W-Engine...",
    "Enter a character name...":"Nhập tên nhân vật...","Select slot to edit character & armament":"Chọn vị trí để sửa nhân vật và vũ khí",
    "1) Choose Team Slot (1-4)...":"1) Chọn vị trí đội hình (1-4)...","[Empty Slot]":"[Vị trí trống]",
    "Clear this team slot":"Xóa vị trí đội hình này","Equip character to selected slot":"Trang bị nhân vật vào vị trí đã chọn",
    "[Unequip Armament]":"[Tháo vũ khí]","Remove armament from slot character":"Tháo vũ khí khỏi nhân vật trong vị trí",
    "Equip armament to slot character":"Trang bị vũ khí cho nhân vật trong vị trí","[No matching Armaments]":"[Không có vũ khí phù hợp]",
    "Use Search Armament to change the search":"Dùng Tìm vũ khí để đổi nội dung tìm kiếm","Guide":"Hướng dẫn",
    "Clear Team":"Xóa đội hình","Search Armament":"Tìm vũ khí","Search Character":"Tìm nhân vật",
    "Search Collection":"Tìm bộ sưu tập","Search characters or armaments...":"Tìm nhân vật hoặc vũ khí...",
    "All Entries":"Tất cả mục","Collection status...":"Trạng thái bộ sưu tập...",
    "Filter unlocked by Game...":"Lọc mục đã mở khóa theo trò chơi...","Select unlocked item to view image & detail...":"Chọn mục đã mở khóa để xem ảnh và chi tiết...",
    "Choose a profile section...":"Chọn mục hồ sơ...","Enable detail pages (multi-select)...":"Bật trang chi tiết (có thể chọn nhiều)...",
})
PHRASES["ja"].update({
    "Choose Roll Currency...":"召喚通貨を選択...","Game: All":"ゲーム：すべて","Filter by Game...":"ゲームで絞り込む...","Filter by Tier...":"ランクで絞り込む...",
    "Select an item to view detail...":"項目を選択して詳細を表示...","Prev":"前へ",
    "ARTWORK UNAVAILABLE":"画像を利用できません","ASTRIX  /  ASTRAL SUMMON":"ASTRIX  /  星界召喚",
    "Search your exhibition":"展示を検索","Entry name":"項目名","Search characters, weapons or relics...":"キャラクター、武器、遺物を検索...",
    "Sort: A–Z":"並べ替え：A–Z","Sort: Z–A":"並べ替え：Z–A","Exhibit Type / Alphabetical Sort...":"展示タイプ / アルファベット順...",
    "Show all supported games":"対応するすべてのゲームを表示","Filter by Rarity...":"レアリティで絞り込む...",
    "Clear Search":"検索をクリア","Clear Filters":"フィルターをクリア","Curate Now":"展示を開始",
    "Upgrade Museum":"ミュージアムをアップグレード","Refresh":"更新","Search Inventory":"インベントリを検索",
    "Item name / keyword":"アイテム名 / キーワード","Search Armaments, Curios, Geodes or items...":"装備、骨董品、ジオード、アイテムを検索...",
    "Choose inventory category...":"インベントリカテゴリを選択...","Sort inventory alphabetically...":"インベントリをアルファベット順に並べ替え...",
    "Choose a Pass, Buff, or Item...":"パス、バフ、アイテムを選択...","Search Museum Index by Name":"ミュージアム図鑑を名前で検索",
    "Name / Keyword":"名前 / キーワード","e.g. Black Swan, Excalibur, Geode...":"例：Black Swan、Excalibur、Geode...",
    "Show all games":"すべてのゲームを表示","Select an entry on this page to inspect...":"このページの項目を選択して詳細を確認...",
    "Name":"名前","Hide Detail":"詳細を隠す","ASTRIX  /  ACHIEVEMENT ARCHIVE":"ASTRIX  /  実績アーカイブ",
    "Search Armaments":"装備を検索","Armament name":"装備名","Enter the weapon / Light Cone / W-Engine name...":"武器 / 光円錐 / Wエンジンの名前を入力...",
    "Enter a character name...":"キャラクター名を入力...","Select slot to edit character & armament":"スロットを選択してキャラクターと装備を編集",
    "1) Choose Team Slot (1-4)...":"1) チームスロットを選択 (1-4)...","[Empty Slot]":"[空きスロット]",
    "Clear this team slot":"このチームスロットを空にする","Equip character to selected slot":"選択したスロットにキャラクターを配置",
    "[Unequip Armament]":"[装備を外す]","Remove armament from slot character":"スロットのキャラクターから装備を外す",
    "Equip armament to slot character":"スロットのキャラクターに装備する","[No matching Armaments]":"[一致する装備がありません]",
    "Use Search Armament to change the search":"「装備を検索」から検索内容を変更","Guide":"ガイド","Clear Team":"チームをクリア",
    "Search Armament":"装備を検索","Search Character":"キャラクターを検索","Search Collection":"コレクションを検索",
    "Search characters or armaments...":"キャラクターまたは装備を検索...","All Entries":"すべての項目",
    "Collection status...":"コレクションの状態...","Filter unlocked by Game...":"ゲーム別に解放済み項目を絞り込む...",
    "Select unlocked item to view image & detail...":"解放済み項目を選択して画像と詳細を表示...",
    "Choose a profile section...":"プロフィール項目を選択...","Enable detail pages (multi-select)...":"詳細ページを有効化（複数選択）...",
})
PHRASES["zh-CN"].update({
    "Choose Roll Currency...":"选择抽取货币...","Game: All":"游戏：全部","Filter by Game...":"按游戏筛选...","Filter by Tier...":"按阶级筛选...",
    "Select an item to view detail...":"选择条目以查看详情...","Prev":"上一页",
    "ARTWORK UNAVAILABLE":"暂无可用图片","ASTRIX  /  ASTRAL SUMMON":"ASTRIX  /  星界召唤",
    "Search your exhibition":"搜索你的展览","Entry name":"条目名称","Search characters, weapons or relics...":"搜索角色、武器或遗物...",
    "Sort: A–Z":"排序：A–Z","Sort: Z–A":"排序：Z–A","Exhibit Type / Alphabetical Sort...":"展品类型 / 按字母排序...",
    "Show all supported games":"显示所有支持的游戏","Filter by Rarity...":"按稀有度筛选...",
    "Clear Search":"清除搜索","Clear Filters":"清除筛选","Curate Now":"开始布展",
    "Upgrade Museum":"升级博物馆","Refresh":"刷新","Search Inventory":"搜索背包",
    "Item name / keyword":"物品名称 / 关键词","Search Armaments, Curios, Geodes or items...":"搜索武装、古玩、晶石或物品...",
    "Choose inventory category...":"选择背包分类...","Sort inventory alphabetically...":"按字母顺序排列背包...",
    "Choose a Pass, Buff, or Item...":"选择通行证、增益或物品...","Search Museum Index by Name":"按名称搜索博物馆图鉴",
    "Name / Keyword":"名称 / 关键词","e.g. Black Swan, Excalibur, Geode...":"例如：Black Swan、Excalibur、Geode...",
    "Show all games":"显示所有游戏","Select an entry on this page to inspect...":"选择本页条目以查看详情...",
    "Name":"名称","Hide Detail":"隐藏详情","ASTRIX  /  ACHIEVEMENT ARCHIVE":"ASTRIX  /  成就图鉴",
    "Search Armaments":"搜索武装","Armament name":"武装名称","Enter the weapon / Light Cone / W-Engine name...":"输入武器 / 光锥 / W 引擎名称...",
    "Enter a character name...":"输入角色名称...","Select slot to edit character & armament":"选择位置以编辑角色和武装",
    "1) Choose Team Slot (1-4)...":"1) 选择队伍位置 (1-4)...","[Empty Slot]":"[空位置]",
    "Clear this team slot":"清空此队伍位置","Equip character to selected slot":"将角色装备到所选位置",
    "[Unequip Armament]":"[卸下武装]","Remove armament from slot character":"卸下该位置角色的武装",
    "Equip armament to slot character":"为该位置角色装备武装","[No matching Armaments]":"[没有匹配的武装]",
    "Use Search Armament to change the search":"使用“搜索武装”修改搜索内容","Guide":"指南","Clear Team":"清空队伍",
    "Search Armament":"搜索武装","Search Character":"搜索角色","Search Collection":"搜索收藏",
    "Search characters or armaments...":"搜索角色或武装...","All Entries":"所有条目",
    "Collection status...":"收藏状态...","Filter unlocked by Game...":"按游戏筛选已解锁条目...",
    "Select unlocked item to view image & detail...":"选择已解锁条目以查看图片和详情...",
    "Choose a profile section...":"选择档案栏目...","Enable detail pages (multi-select)...":"启用详情页面（可多选）...",
})
PHRASES["hi"].update({
    "Choose Roll Currency...":"समन मुद्रा चुनें...","Game: All":"गेम: सभी","Filter by Game...":"गेम के अनुसार फ़िल्टर करें...","Filter by Tier...":"स्तर के अनुसार फ़िल्टर करें...",
    "Select an item to view detail...":"विवरण देखने के लिए आइटम चुनें...","Prev":"पिछला",
    "ARTWORK UNAVAILABLE":"चित्र उपलब्ध नहीं","ASTRIX  /  ASTRAL SUMMON":"ASTRIX  /  एस्ट्रल समन",
    "Search your exhibition":"अपनी प्रदर्शनी खोजें","Entry name":"प्रविष्टि का नाम","Search characters, weapons or relics...":"पात्र, हथियार या अवशेष खोजें...",
    "Sort: A–Z":"क्रम: A–Z","Sort: Z–A":"क्रम: Z–A","Exhibit Type / Alphabetical Sort...":"प्रदर्शनी प्रकार / वर्णक्रम...",
    "Show all supported games":"सभी समर्थित गेम दिखाएँ","Filter by Rarity...":"दुर्लभता के अनुसार फ़िल्टर करें...",
    "Clear Search":"खोज मिटाएँ","Clear Filters":"फ़िल्टर हटाएँ","Curate Now":"प्रदर्शनी शुरू करें",
    "Upgrade Museum":"संग्रहालय अपग्रेड करें","Refresh":"रीफ़्रेश करें","Search Inventory":"इन्वेंटरी खोजें",
    "Item name / keyword":"आइटम का नाम / कीवर्ड","Search Armaments, Curios, Geodes or items...":"हथियार, क्यूरियो, जियोड या आइटम खोजें...",
    "Choose inventory category...":"इन्वेंटरी श्रेणी चुनें...","Sort inventory alphabetically...":"इन्वेंटरी को वर्णक्रम में क्रमबद्ध करें...",
    "Choose a Pass, Buff, or Item...":"पास, बफ़ या आइटम चुनें...","Search Museum Index by Name":"संग्रहालय सूची में नाम से खोजें",
    "Name / Keyword":"नाम / कीवर्ड","e.g. Black Swan, Excalibur, Geode...":"उदाहरण: Black Swan, Excalibur, Geode...",
    "Show all games":"सभी गेम दिखाएँ","Select an entry on this page to inspect...":"विवरण देखने के लिए इस पेज से प्रविष्टि चुनें...",
    "Name":"नाम","Hide Detail":"विवरण छिपाएँ","ASTRIX  /  ACHIEVEMENT ARCHIVE":"ASTRIX  /  उपलब्धि आर्काइव",
    "Search Armaments":"हथियार खोजें","Armament name":"हथियार का नाम","Enter the weapon / Light Cone / W-Engine name...":"हथियार / लाइट कोन / W-Engine का नाम दर्ज करें...",
    "Enter a character name...":"पात्र का नाम दर्ज करें...","Select slot to edit character & armament":"पात्र और हथियार बदलने के लिए स्लॉट चुनें",
    "1) Choose Team Slot (1-4)...":"1) टीम स्लॉट चुनें (1-4)...","[Empty Slot]":"[खाली स्लॉट]",
    "Clear this team slot":"यह टीम स्लॉट खाली करें","Equip character to selected slot":"चुने गए स्लॉट में पात्र रखें",
    "[Unequip Armament]":"[हथियार हटाएँ]","Remove armament from slot character":"स्लॉट के पात्र से हथियार हटाएँ",
    "Equip armament to slot character":"स्लॉट के पात्र को हथियार दें","[No matching Armaments]":"[कोई मेल खाता हथियार नहीं]",
    "Use Search Armament to change the search":"खोज बदलने के लिए हथियार खोजें का उपयोग करें","Guide":"गाइड","Clear Team":"टीम साफ़ करें",
    "Search Armament":"हथियार खोजें","Search Character":"पात्र खोजें","Search Collection":"संग्रह खोजें",
    "Search characters or armaments...":"पात्र या हथियार खोजें...","All Entries":"सभी प्रविष्टियाँ",
    "Collection status...":"संग्रह की स्थिति...","Filter unlocked by Game...":"गेम के अनुसार अनलॉक किए गए फ़िल्टर करें...",
    "Select unlocked item to view image & detail...":"चित्र और विवरण देखने के लिए अनलॉक आइटम चुनें...",
    "Choose a profile section...":"प्रोफ़ाइल अनुभाग चुनें...","Enable detail pages (multi-select)...":"विवरण पेज सक्षम करें (कई चुन सकते हैं)...",
})

# Exact screen copy for the newer Components V2 Build archive.
PHRASES["vi"].update({
    "Character Selection":"Chọn nhân vật","Weapon Ranking":"Xếp hạng vũ khí","Search Characters":"Tìm nhân vật",
    "Character name":"Tên nhân vật","Search by character name, alias, or game...":"Tìm theo tên nhân vật, biệt danh hoặc trò chơi...",
    "Filter characters by game...":"Lọc nhân vật theo trò chơi...","All Games":"Tất cả trò chơi",
    "Curated":"Đã biên soạn","Weapon verified":"Vũ khí đã xác minh","Research pending":"Đang chờ nghiên cứu",
    "ARCHIVE CONTROLS":"ĐIỀU KHIỂN DANH MỤC",
    "Filter by game, search by character name, then select an entry. Your filters stay active while paging.":"Lọc theo trò chơi, tìm tên nhân vật rồi chọn mục cần xem. Bộ lọc sẽ được giữ nguyên khi chuyển trang.",
    "Select a character below to open its four-part Build dossier.":"Chọn nhân vật bên dưới để mở hồ sơ Build gồm bốn phần.",
    "No records match this search. Change the game filter or clear the query.":"Không có nhân vật phù hợp. Hãy đổi bộ lọc trò chơi hoặc xóa nội dung tìm kiếm.",
    "more entries are available in the character selector.":"mục khác có trong danh sách chọn nhân vật.",
    "This character picker belongs to another curator. Run a build command to open your own.":"Danh sách nhân vật này thuộc về người giám tuyển khác. Hãy dùng lệnh build để mở danh sách của bạn.",
    "This archive belongs to another curator. Open your own with a build command.":"Danh mục này thuộc về người giám tuyển khác. Hãy dùng lệnh build để mở danh mục của bạn.",
    "That character entry is no longer available. Refresh a build and try again.":"Nhân vật này hiện không còn trong danh mục. Hãy làm mới bằng lệnh a build rồi thử lại.",
})
PHRASES["ja"].update({
    "Character Selection":"キャラクター選択","Weapon Ranking":"武器ランキング","Search Characters":"キャラクターを検索",
    "Character name":"キャラクター名","Search by character name, alias, or game...":"キャラクター名、別名、ゲーム名で検索...",
    "Filter characters by game...":"ゲームでキャラクターを絞り込む...","All Games":"すべてのゲーム",
    "Curated":"編集済み","Weapon verified":"武器確認済み","Research pending":"調査中","ARCHIVE CONTROLS":"アーカイブ操作",
    "Filter by game, search by character name, then select an entry. Your filters stay active while paging.":"ゲームで絞り込み、キャラクター名で検索して項目を選択してください。ページを移動してもフィルターは維持されます。",
    "Select a character below to open its four-part Build dossier.":"下からキャラクターを選択すると、4部構成のビルド資料が開きます。",
    "No records match this search. Change the game filter or clear the query.":"一致するキャラクターがありません。ゲームの絞り込みを変更するか、検索語を消してください。",
    "more entries are available in the character selector.":"件の項目をキャラクター選択画面で確認できます。",
    "This character picker belongs to another curator. Run a build command to open your own.":"このキャラクター一覧は別のキュレーター用です。build コマンドで自分の一覧を開いてください。",
    "This archive belongs to another curator. Open your own with a build command.":"このアーカイブは別のキュレーター用です。build コマンドで自分のアーカイブを開いてください。",
    "That character entry is no longer available. Refresh a build and try again.":"このキャラクターは現在利用できません。a build を再実行してから、もう一度お試しください。",
})
PHRASES["zh-CN"].update({
    "Character Selection":"角色选择","Weapon Ranking":"武器排行","Search Characters":"搜索角色","Character name":"角色名称",
    "Search by character name, alias, or game...":"按角色名称、别名或游戏搜索...","Filter characters by game...":"按游戏筛选角色...",
    "All Games":"所有游戏","Curated":"已整理","Weapon verified":"武器已验证","Research pending":"等待研究","ARCHIVE CONTROLS":"图鉴控制",
    "Filter by game, search by character name, then select an entry. Your filters stay active while paging.":"先按游戏筛选，再搜索角色名称并选择条目。翻页时会保留当前筛选条件。",
    "Select a character below to open its four-part Build dossier.":"选择下方角色以打开包含四个部分的配装档案。",
    "No records match this search. Change the game filter or clear the query.":"没有找到符合条件的角色。请更改游戏筛选条件或清空搜索内容。",
    "more entries are available in the character selector.":"个条目可在角色选择器中查看。",
    "This character picker belongs to another curator. Run a build command to open your own.":"此角色列表属于其他馆长。请运行 build 指令打开自己的列表。",
    "This archive belongs to another curator. Open your own with a build command.":"此图鉴属于其他馆长。请运行 build 指令打开自己的图鉴。",
    "That character entry is no longer available. Refresh a build and try again.":"该角色条目已不可用。请重新运行 a build 后再试。",
})
PHRASES["hi"].update({
    "Character Selection":"पात्र चुनें","Weapon Ranking":"हथियार रैंकिंग","Search Characters":"पात्र खोजें","Character name":"पात्र का नाम",
    "Search by character name, alias, or game...":"पात्र के नाम, उपनाम या गेम से खोजें...","Filter characters by game...":"गेम के अनुसार पात्र फ़िल्टर करें...",
    "All Games":"सभी गेम","Curated":"संपादित","Weapon verified":"हथियार सत्यापित","Research pending":"शोध लंबित","ARCHIVE CONTROLS":"आर्काइव नियंत्रण",
    "Filter by game, search by character name, then select an entry. Your filters stay active while paging.":"पहले गेम फ़िल्टर करें, फिर पात्र का नाम खोजकर प्रविष्टि चुनें। पेज बदलने पर फ़िल्टर बने रहेंगे।",
    "Select a character below to open its four-part Build dossier.":"चार भागों वाली Build जानकारी खोलने के लिए नीचे पात्र चुनें।",
    "No records match this search. Change the game filter or clear the query.":"इस खोज से कोई पात्र नहीं मिला। गेम फ़िल्टर बदलें या खोज मिटाएँ।",
    "more entries are available in the character selector.":"और प्रविष्टियाँ पात्र चयन सूची में उपलब्ध हैं।",
    "This character picker belongs to another curator. Run a build command to open your own.":"यह पात्र सूची किसी अन्य क्यूरेटर की है। अपनी सूची खोलने के लिए build कमांड चलाएँ।",
    "This archive belongs to another curator. Open your own with a build command.":"यह आर्काइव किसी अन्य क्यूरेटर का है। अपना आर्काइव खोलने के लिए build कमांड चलाएँ।",
    "That character entry is no longer available. Refresh a build and try again.":"यह पात्र अब उपलब्ध नहीं है। a build फिर चलाकर कोशिश करें।",
})

_SHARED_UI_COPY = {
"vi": {
"ASTRIX • Language preference is saved per user":"ASTRIX • Ngôn ngữ được lưu riêng cho từng người dùng",
"The Museum systems are still loading. Please try again in a moment.":"Hệ thống Bảo tàng đang khởi động. Vui lòng thử lại sau giây lát.",
"Could not open Language Settings":"Không thể mở Cài đặt ngôn ngữ",
"Please use a language command instead.":"Vui lòng dùng lệnh language để thay đổi ngôn ngữ.",
"Only the curator who opened this menu can use its navigation.":"Chỉ người đã mở menu này mới có thể sử dụng các nút điều hướng.",
"Only the person who opened this menu can change its language.":"Chỉ người mở menu này mới có thể thay đổi ngôn ngữ.",
"ASTRIX • Choose a section with the buttons below":"ASTRIX • Chọn một mục bằng các nút bên dưới",
"ASTRIX • Museum Command Guide":"ASTRIX • Hướng dẫn lệnh Bảo tàng",
"ASTRIX • Community feedback":"ASTRIX • Góp ý cộng đồng",
"ASTRIX • Character Build Image Archive":"ASTRIX • Kho ảnh Build nhân vật",
},
"ja": {
"ASTRIX • Language preference is saved per user":"ASTRIX • 言語設定はユーザーごとに保存されます",
"The Museum systems are still loading. Please try again in a moment.":"ミュージアムシステムを読み込み中です。少し待ってからもう一度お試しください。",
"Could not open Language Settings":"言語設定を開けませんでした",
"Please use a language command instead.":"language コマンドを使用してください。",
"Only the curator who opened this menu can use its navigation.":"このメニューを開いたユーザーのみ操作できます。",
"Only the person who opened this menu can change its language.":"このメニューを開いたユーザーのみ言語を変更できます。",
"ASTRIX • Choose a section with the buttons below":"ASTRIX • 下のボタンから項目を選択",
"ASTRIX • Museum Command Guide":"ASTRIX • ミュージアムコマンドガイド",
"ASTRIX • Community feedback":"ASTRIX • コミュニティからのフィードバック",
"ASTRIX • Character Build Image Archive":"ASTRIX • キャラクタービルド画像アーカイブ",
},
"zh-CN": {
"ASTRIX • Language preference is saved per user":"ASTRIX • 语言设置将按用户分别保存",
"The Museum systems are still loading. Please try again in a moment.":"博物馆系统仍在加载，请稍后重试。",
"Could not open Language Settings":"无法打开语言设置",
"Please use a language command instead.":"请改用 language 指令。",
"Only the curator who opened this menu can use its navigation.":"只有打开此菜单的用户才能使用导航功能。",
"Only the person who opened this menu can change its language.":"只有打开此菜单的用户才能更改语言。",
"ASTRIX • Choose a section with the buttons below":"ASTRIX • 点击下方按钮选择栏目",
"ASTRIX • Museum Command Guide":"ASTRIX • 博物馆指令指南",
"ASTRIX • Community feedback":"ASTRIX • 社区反馈",
"ASTRIX • Character Build Image Archive":"ASTRIX • 角色配装图片库",
},
"hi": {
"ASTRIX • Language preference is saved per user":"ASTRIX • भाषा सेटिंग हर उपयोगकर्ता के लिए अलग सहेजी जाती है",
"The Museum systems are still loading. Please try again in a moment.":"Museum सिस्टम अभी लोड हो रहे हैं। कृपया थोड़ी देर बाद फिर प्रयास करें।",
"Could not open Language Settings":"भाषा सेटिंग नहीं खुल सकी",
"Please use a language command instead.":"कृपया language कमांड का उपयोग करें।",
"Only the curator who opened this menu can use its navigation.":"केवल इस मेनू को खोलने वाला क्यूरेटर ही नेविगेशन का उपयोग कर सकता है।",
"Only the person who opened this menu can change its language.":"केवल इस मेनू को खोलने वाला व्यक्ति भाषा बदल सकता है।",
"ASTRIX • Choose a section with the buttons below":"ASTRIX • नीचे दिए बटनों से अनुभाग चुनें",
"ASTRIX • Museum Command Guide":"ASTRIX • Museum कमांड मार्गदर्शिका",
"ASTRIX • Community feedback":"ASTRIX • समुदाय की प्रतिक्रिया",
"ASTRIX • Character Build Image Archive":"ASTRIX • पात्र बिल्ड चित्र संग्रह",
},
}
for _locale, _entries in _SHARED_UI_COPY.items():
    PHRASES.setdefault(_locale, {}).update(_entries)

def normalize_language(language: str | None) -> str:
    value = str(language or "en").strip()
    aliases = {
        "english": "en", "en-us": "en", "en-gb": "en", "vietnamese": "vi", "vn": "vi", "vi-vn": "vi",
        "japanese": "ja", "jp": "ja", "ja-jp": "ja", "chinese": "zh-CN", "zh": "zh-CN", "zh-cn": "zh-CN",
        "hindi": "hi", "in": "hi", "hi-in": "hi",
    }
    value = aliases.get(value.casefold(), value)
    return value if value in LANGUAGES else "en"

def language_text(locale: str | None, key: str, **kwargs) -> str:
    """Return a translated settings string.

    The parameter is named locale so templates can safely use language=...
    as a formatting value (for example, the saved-language confirmation).
    """
    normalized = normalize_language(locale)
    template = TEXT.get(normalized, TEXT["en"]).get(key, TEXT["en"].get(key, key))
    return template.format(**kwargs)

_CATALOG_TRANSLATION_CACHE = OrderedDict()
_CATALOG_TRANSLATION_LOCK = threading.Lock()
_CATALOG_TRANSLATION_CACHE_LIMIT = 2048
_CATALOG_LOCALIZATION_PACKS = {}
_CATALOG_LOCALIZATION_PACKS_LOCK = threading.Lock()


def _catalog_source_key(value: str) -> str:
    return hashlib.sha256(str(value or "").strip().encode("utf-8")).hexdigest()


def _load_catalog_localization_pack(locale: str) -> dict:
    """Load a pre-generated, repository-stored translation pack once per process."""
    with _CATALOG_LOCALIZATION_PACKS_LOCK:
        cached = _CATALOG_LOCALIZATION_PACKS.get(locale)
        if cached is not None:
            return cached
        path = (
            Path(__file__).resolve().parent / "data" /
            "catalog_localizations" / f"{locale}.json"
        )
        try:
            with path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
            translations = payload.get("translations", {}) if isinstance(payload, dict) else {}
            pack = translations if isinstance(translations, dict) else {}
        except (OSError, ValueError, TypeError):
            pack = {}
        _CATALOG_LOCALIZATION_PACKS[locale] = pack
        return pack


def translate_catalog_description(language: str | None, value: str) -> str:
    """Return a pre-generated offline translation for catalog prose.

    No network request is made while a player opens an Index entry. If a pack
    has not yet been generated or a specific description is missing, the
    original English source is returned unchanged.
    """
    locale = normalize_language(language)
    source = str(value or "").strip()
    if not source or locale == "en":
        return source

    cache_key = (locale, source)
    with _CATALOG_TRANSLATION_LOCK:
        cached = _CATALOG_TRANSLATION_CACHE.get(cache_key)
        if cached is not None:
            _CATALOG_TRANSLATION_CACHE.move_to_end(cache_key)
            return cached

    pack = _load_catalog_localization_pack(locale)
    translated = pack.get(_catalog_source_key(source)) or pack.get(source)
    result = str(translated).strip() if translated else source
    with _CATALOG_TRANSLATION_LOCK:
        _CATALOG_TRANSLATION_CACHE[cache_key] = result
        _CATALOG_TRANSLATION_CACHE.move_to_end(cache_key)
        while len(_CATALOG_TRANSLATION_CACHE) > _CATALOG_TRANSLATION_CACHE_LIMIT:
            _CATALOG_TRANSLATION_CACHE.popitem(last=False)
    return result


def ui_text(language: str | None, value: str) -> str:
    """Translate known UI phrases in one pass without re-translating output."""
    locale = normalize_language(language)
    if locale == "en" or not isinstance(value, str) or not value:
        return value
    phrases = PHRASES.get(locale, {})
    # A single longest-first substitution prevents partial phrase collisions
    # and, critically, prevents translated words from being translated again.
    sources = sorted(phrases, key=len, reverse=True)
    lookup = {source.casefold(): translated for source, translated in phrases.items()}
    pattern = r"(?<![A-Za-z])(" + "|".join(re.escape(source) for source in sources) + r")(?![A-Za-z])"
    return re.sub(
        pattern,
        lambda match: lookup.get(match.group(0).casefold(), match.group(0)),
        value,
        flags=re.IGNORECASE,
    )

_EMBED_SOURCE_CACHE = OrderedDict()
_EMBED_SOURCE_CACHE_LIMIT = 512


def localize_embed(embed, language: str | None):
    """Render embed copy from its original source for the requested locale.

    discord.Embed uses slots in supported discord.py versions, so attaching
    arbitrary metadata to an Embed is not reliable. Keep a bounded source
    cache keyed by the returned clone instead; this makes locale changes
    reversible even when the same localized embed is edited again.
    """
    if embed is None:
        return embed
    cached = _EMBED_SOURCE_CACHE.get(id(embed))
    if cached is not None and cached[0] is embed:
        source = cached[1]
        _EMBED_SOURCE_CACHE.move_to_end(id(embed))
    else:
        source = copy.deepcopy(embed)
    localized = copy.deepcopy(source)
    locale = normalize_language(language)
    if locale != "en":
        for attr in ("title", "description"):
            value = getattr(localized, attr, None)
            if value:
                setattr(localized, attr, ui_text(locale, value))
        for field in getattr(localized, "_fields", []):
            field["name"] = ui_text(locale, field.get("name", ""))
            field["value"] = ui_text(locale, field.get("value", ""))
        footer = getattr(localized, "_footer", {})
        if footer.get("text"):
            footer["text"] = ui_text(locale, footer["text"])
        author = getattr(localized, "_author", {})
        if author.get("name"):
            author["name"] = ui_text(locale, author["name"])
    # Retain the clone alongside its source to prevent Python id reuse while
    # this bounded cache entry is alive.
    _EMBED_SOURCE_CACHE[id(localized)] = (localized, source)
    _EMBED_SOURCE_CACHE.move_to_end(id(localized))
    while len(_EMBED_SOURCE_CACHE) > _EMBED_SOURCE_CACHE_LIMIT:
        _EMBED_SOURCE_CACHE.popitem(last=False)
    return localized


def localize_modal(modal, language: str | None):
    """Localize modal titles and text inputs without losing their source labels."""
    if modal is None:
        return modal
    locale = normalize_language(language)
    source = getattr(modal, "_astrix_i18n_modal_source", None)
    if source is None:
        source = {
            "title": getattr(modal, "title", None),
            "children": {},
        }
        try:
            modal._astrix_i18n_modal_source = source
        except Exception:
            pass
    if source.get("title") is not None:
        modal.title = (
            ui_text(locale, source["title"]) if locale != "en"
            else source["title"]
        )
    child_sources = source["children"]
    for child in getattr(modal, "children", []):
        key = id(child)
        child_source = child_sources.get(key)
        if child_source is None:
            child_source = {
                "label": getattr(child, "label", None),
                "placeholder": getattr(child, "placeholder", None),
                "default": getattr(child, "default", None),
            }
            child_sources[key] = child_source
        for attr in ("label", "placeholder"):
            value = child_source.get(attr)
            if value is not None:
                setattr(
                    child, attr,
                    ui_text(locale, value) if locale != "en" else value,
                )
    return modal


def _walk_ui_components(view):
    """Yield nested Discord UI items, including Components V2 containers."""
    stack = list(getattr(view, "children", []) or [])
    seen = set()
    while stack:
        item = stack.pop(0)
        if item is None or id(item) in seen:
            continue
        seen.add(id(item))
        yield item
        children = getattr(item, "children", None)
        if children:
            stack.extend(list(children))
        accessory = getattr(item, "accessory", None)
        if accessory is not None:
            stack.append(accessory)


def localize_view(view, language: str | None):
    """Localize traditional Views and nested Components V2 text components."""
    if view is None:
        return view
    locale = normalize_language(language)
    source_map = getattr(view, "_astrix_i18n_sources", None)
    if source_map is None:
        source_map = {}
        try:
            view._astrix_i18n_sources = source_map
        except Exception:
            return view

    for item in _walk_ui_components(view):
        key = id(item)
        options = getattr(item, "options", []) or []
        option_ids = tuple(id(option) for option in options)
        source = source_map.get(key)
        if source is None or source.get("item") is not item or source.get("option_ids") != option_ids:
            source = {
                "item": item,
                "option_ids": option_ids,
                "label": getattr(item, "label", None),
                "placeholder": getattr(item, "placeholder", None),
                "content": getattr(item, "content", None),
                "description": getattr(item, "description", None),
                "options": [
                    (option.label, getattr(option, "description", None))
                    for option in options
                ],
            }
            source_map[key] = source

        for attr in ("label", "placeholder", "content", "description"):
            original = source.get(attr)
            if original is None:
                continue
            translated = ui_text(locale, original) if locale != "en" else original
            try:
                setattr(item, attr, translated)
            except (AttributeError, TypeError):
                pass

        for option, (label, description) in zip(options, source["options"]):
            option.label = ui_text(locale, label) if locale != "en" else label
            if description is not None:
                option.description = (
                    ui_text(locale, description) if locale != "en" else description
                )
    return view


# Additional Simplified Chinese coverage for navigation, collection, profile,
# equipment, progression, shop, expedition, summon, and command feedback.
PHRASES["zh-CN"].update({
    "Your identity, active team and multiverse progress.": "你的身份、当前队伍与多元宇宙进度。",
    "Could not open that ASTRIX screen. Run a menu again and choose another section.": "无法打开该 ASTRIX 页面。请重新打开菜单并选择其他栏目。",
    "Only the curator who opened this menu can use its navigation.": "只有打开此菜单的馆长才能使用其中的导航功能。",
    "Welcome back,": "欢迎回来，",
    "Unassigned": "未分配",
    "Unknown": "未知",
    "Character": "角色",
    "Weapon": "武器",
    "Previous": "上一页",
    "View Details": "查看详情",
    "Unlocked Entries": "已解锁条目",
    "Only Missing": "仅显示缺失项",
    "Only Unlocked": "仅显示已解锁",
    "All Games": "所有游戏",
    "All Rarities": "所有稀有度",
    "Owned Only": "仅显示已拥有",
    "Missing Only": "仅显示未拥有",
    "Name": "名称",
    "Newest": "最新",
    "Highest Rarity": "稀有度从高到低",
    "Lowest Rarity": "稀有度从低到高",
    "Ascending": "升序",
    "Descending": "降序",
    "Apply": "应用",
    "Clear": "清除",
    "Clear Filters": "清除筛选",
    "Search by name...": "按名称搜索……",
    "Search characters...": "搜索角色……",
    "Search armaments...": "搜索武装……",
    "No characters found.": "未找到角色。",
    "No armaments found.": "未找到武装。",
    "No relics found.": "未找到遗物。",
    "No unlocked entries yet.": "目前还没有已解锁条目。",
    "No missing entries.": "没有缺失条目。",
    "Select an entry to view its details.": "选择一个条目以查看详情。",
    "Select a character to view details.": "选择一个角色以查看详情。",
    "Select an armament to view details.": "选择一件武装以查看详情。",
    "Character Details": "角色详情",
    "Armament Details": "武装详情",
    "Relic Details": "遗物详情",
    "Description": "描述",
    "Lore": "背景故事",
    "Abilities": "技能",
    "Materials": "材料",
    "Source": "来源",
    "Element": "属性",
    "Path": "命途",
    "Faction": "阵营",
    "Weapon Type": "武器类型",
    "Attack": "攻击力",
    "Defense": "防御力",
    "HP": "生命值",
    "Critical Rate": "暴击率",
    "Critical DMG": "暴击伤害",
    "Energy Regeneration": "能量回复效率",
    "Equipped": "已装备",
    "Unequipped": "未装备",
    "Equip": "装备",
    "Unequip": "卸下",
    "Enhance": "强化",
    "Upgrade": "升级",
    "Ascend": "突破",
    "Restore": "修复",
    "Restoration": "修复",
    "Fragments": "碎片",
    "Fragment Progress": "碎片进度",
    "View Related": "查看关联内容",
    "Related Characters": "关联角色",
    "Related Armaments": "关联武装",
    "Favorite": "收藏",
    "Favorites": "收藏夹",
    "Showcase": "展示柜",
    "Custom Title": "自定义称号",
    "Player Title": "玩家称号",
    "Change Title": "更换称号",
    "Set as Favorite": "设为收藏",
    "Remove Favorite": "取消收藏",
    "No showcase entries selected.": "尚未选择展示条目。",
    "Your Resources": "你的资源",
    "Collection Progress": "收藏进度",
    "Total Characters": "角色总数",
    "Total Armaments": "武装总数",
    "Characters Owned": "已拥有角色",
    "Armaments Owned": "已拥有武装",
    "Relics Restored": "已修复遗物",
    "Total Achievements": "成就总数",
    "Daily Streak": "每日连续签到",
    "Total Summons": "累计召唤次数",
    "Expeditions": "远征",
    "Current Quest": "当前任务",
    "Experience": "经验值",
    "EXP": "经验",
    "Next Level": "下一级",
    "Level Up": "升级",
    "Coins": "金币",
    "Astral Shards": "星界碎片",
    "Geodes": "晶石",
    "Not enough Coins.": "金币不足。",
    "Not enough Astral Shards.": "星界碎片不足。",
    "Not enough Geodes.": "晶石不足。",
    "Purchase successful!": "购买成功！",
    "Purchase failed.": "购买失败。",
    "Item purchased": "物品已购买",
    "Insufficient materials.": "材料不足。",
    "Reward claimed!": "奖励已领取！",
    "Nothing to claim.": "暂无可领取的奖励。",
    "Daily Reward": "每日奖励",
    "Vote Reward": "投票奖励",
    "Claim Rewards": "领取奖励",
    "Expedition Dispatched!": "远征队伍已出发！",
    "Expedition Complete": "远征完成",
    "No active expedition!": "当前没有进行中的远征！",
    "Your expedition team is already digging!": "你的远征队伍已经开始挖掘！",
    "Dispatch Expedition": "派遣远征",
    "Start Expedition": "开始远征",
    "Collect Rewards": "收取奖励",
    "Summon Banner": "召唤卡池",
    "Summon History": "召唤记录",
    "Summon Rates": "召唤概率",
    "Pity": "保底次数",
    "Guaranteed": "必定获得",
    "Single Summon": "单次召唤",
    "Ten Summons": "十连召唤",
    "Summon x1": "召唤 ×1",
    "Summon x10": "召唤 ×10",
    "No summon history yet.": "暂无召唤记录。",
    "Team Builder": "队伍编成",
    "Current Team": "当前队伍",
    "Team Slots": "队伍位置",
    "Select a character": "选择角色",
    "Select an armament": "选择武装",
    "No character selected": "尚未选择角色",
    "No armament equipped": "尚未装备武装",
    "Save Team": "保存队伍",
    "Team saved!": "队伍已保存！",
    "Remove from Team": "从队伍中移除",
    "Active Team": "当前队伍",
    "Team Synergy": "队伍协同",
    "Achievements": "成就",
    "Achievement Unlocked!": "已解锁成就！",
    "Claim Achievement": "领取成就奖励",
    "Reward": "奖励",
    "Rewards": "奖励",
    "Locked": "未解锁",
    "Completed": "已完成",
    "In Progress": "进行中",
    "Not Started": "尚未开始",
    "Available": "可用",
    "Unavailable": "不可用",
    "Enabled": "已启用",
    "Disabled": "已停用",
    "On": "开启",
    "Off": "关闭",
    "Yes": "是",
    "No": "否",
    "Settings": "设置",
    "Language": "语言",
    "Language Settings": "语言设置",
    "Current language": "当前语言",
    "Select a language from the menu below.": "请从下方菜单选择语言。",
    "Your language preference has been saved.": "语言偏好已保存。",
    "Only the person who opened this menu can change its language.": "只有打开此菜单的用户才能更改语言。",
    "You don't own this item yet.": "你尚未拥有此物品。",
    "You need to own this pass before toggling it.": "拥有此通行证后才能切换状态。",
    "An error occurred. Please try again.": "发生错误，请重试。",
    "Something went wrong.": "出现问题了。",
    "Action completed successfully.": "操作已成功完成。",
    "This interaction has expired. Please open the menu again.": "此交互已过期，请重新打开菜单。",
    "You do not have permission to do that.": "你没有权限执行此操作。",
    "Only the user who opened this menu can use it.": "只有打开此菜单的用户才能使用。",
    "Loading...": "加载中……",
    "Please wait...": "请稍候……",
    "Try again": "重试",
    "Return to Menu": "返回菜单",
    "Back to Index": "返回图鉴",
    "Back to Collection": "返回收藏",
    "Back to Profile": "返回档案",
    "Open Index": "打开图鉴",
    "Open Collection": "打开收藏",
    "Open Profile": "打开档案",
    "Open Achievements": "打开成就",
    "Multiverse Index": "多元宇宙图鉴",
    "My Collection": "我的收藏",
    "Curator Profile": "馆长档案",
    "Astral Shop": "星界商店",
    "Museum": "博物馆",
    "Armaments": "武装",
    "Characters": "角色",
    "Relics": "遗物",
    "Overview": "总览",
    "Profile": "档案",
    "Inventory": "背包",
    "Shop": "商店",
    "Buy": "购买",
    "Claim": "领取",
    "Cancel": "取消",
    "Confirm": "确认",
    "Close": "关闭",
    "Reset": "重置",
    "Details": "详情",
    "Page": "页码",
    "Game": "游戏",
    "Rarity": "稀有度",
    "Level": "等级",
    "Search": "搜索",
    "Filter": "筛选",
    "Sort": "排序",
    "All": "全部",
    "Back": "返回",
    "Next": "下一页",
    "Previous": "上一页",
    "Unlocked": "已解锁",
    "Missing": "缺失",
    "Owned": "已拥有",
    "Common": "普通",
    "Rare": "稀有",
    "Epic": "史诗",
    "Legendary": "传说",
    "Mythic": "神话",
})


# Extended Hindi coverage for navigation, collection, profile, equipment,
# progression, shop, summon, achievements and common interaction feedback.
PHRASES["hi"].update({
    "Language Settings": "भाषा सेटिंग",
    "Current language": "वर्तमान भाषा",
    "Select a language from the menu below.": "नीचे दिए गए मेनू से भाषा चुनें।",
    "Your identity, active team and multiverse progress.": "आपकी पहचान, सक्रिय टीम और मल्टीवर्स की प्रगति।",
    "Could not open that ASTRIX screen. Run a menu again and choose another section.": "ASTRIX की यह स्क्रीन नहीं खुल सकी। मेनू फिर से खोलें और कोई दूसरा अनुभाग चुनें।",
    "Only the curator who opened this menu can use its navigation.": "केवल इस मेनू को खोलने वाला क्यूरेटर ही इसका नेविगेशन इस्तेमाल कर सकता है।",
    "Only the curator who opened this menu can change their language.": "केवल इस मेनू को खोलने वाला क्यूरेटर ही भाषा बदल सकता है।",
    "Choose a destination from the menu below to open its interactive panel.": "इंटरैक्टिव पैनल खोलने के लिए नीचे दिए गए मेनू से एक विकल्प चुनें।",
    "Welcome back,": "वापसी पर स्वागत है,",
    "Unassigned": "असाइन नहीं किया गया",
    "Unknown": "अज्ञात",
    "Common": "कॉमन",
    "Rare": "रेयर",
    "Epic": "एपिक",
    "Legendary": "लेजेंडरी",
    "Mythic": "मिथिक",
    "Unlocked Entries": "अनलॉक किए गए आइटम",
    "Only Missing": "केवल अनुपलब्ध",
    "Only Unlocked": "केवल अनलॉक किए गए",
    "All Games": "सभी गेम",
    "All Rarities": "सभी दुर्लभता स्तर",
    "Owned Only": "केवल स्वामित्व वाले",
    "Missing Only": "केवल अनुपलब्ध",
    "Highest Rarity": "सबसे अधिक दुर्लभता",
    "Lowest Rarity": "सबसे कम दुर्लभता",
    "Newest": "नवीनतम",
    "Name": "नाम",
    "Ascend": "असेंड",
    "Enhance": "अपग्रेड",
    "Equip": "सुसज्जित करें",
    "Unequip": "हटाएँ",
    "Favorite": "पसंदीदा",
    "Showcase": "प्रदर्शन",
    "Custom Title": "कस्टम उपाधि",
    "Player Title": "खिलाड़ी की उपाधि",
    "Daily Streak": "दैनिक सिलसिला",
    "Total Summons": "कुल समन",
    "Expeditions": "अभियान",
    "Current Quest": "वर्तमान मिशन",
    "Fragments": "टुकड़े",
    "Restored Relics": "पुनर्स्थापित अवशेष",
    "Collection Completion": "संग्रह पूर्णता",
    "Character Details": "पात्र का विवरण",
    "Weapon Details": "हथियार का विवरण",
    "Related Entries": "संबंधित प्रविष्टियाँ",
    "View Related": "संबंधित देखें",
    "Back to Collection": "संग्रह पर वापस जाएँ",
    "Back to Index": "सूची पर वापस जाएँ",
    "Search by name...": "नाम से खोजें...",
    "Search characters and armaments...": "पात्र और हथियार खोजें...",
    "No entries found.": "कोई प्रविष्टि नहीं मिली।",
    "No results found.": "कोई परिणाम नहीं मिला।",
    "Loading...": "लोड हो रहा है...",
    "Please wait...": "कृपया प्रतीक्षा करें...",
    "Page": "पृष्ठ",
    "of": "में से",
    "Unlocked": "अनलॉक",
    "Locked": "लॉक",
    "Missing": "अनुपलब्ध",
    "Owned": "स्वामित्व में",
    "Level": "स्तर",
    "Rarity": "दुर्लभता",
    "Game": "गेम",
    "Collection": "संग्रह",
    "Progress": "प्रगति",
    "Overview": "अवलोकन",
    "Equipment": "उपकरण",
    "Team": "टीम",
    "Stats": "आँकड़े",
    "Profile": "प्रोफ़ाइल",
    "Inventory": "इन्वेंटरी",
    "Shop": "दुकान",
    "Buy": "खरीदें",
    "Claim": "प्राप्त करें",
    "Cancel": "रद्द करें",
    "Confirm": "पुष्टि करें",
    "Daily": "दैनिक",
    "Weekly": "साप्ताहिक",
    "Rewards": "इनाम",
    "Quest": "मिशन",
    "Achievements": "उपलब्धियाँ",
    "Milestones": "मील के पत्थर",
    "Your Resources": "आपके संसाधन",
    "Collection Progress": "संग्रह की प्रगति",
    "Progression": "प्रगति",
    "Coins": "सिक्के",
    "Astral Shards": "एस्ट्रल शार्ड",
    "Armaments": "हथियार",
    "Characters": "पात्र",
    "Relics": "अवशेष",
    "Back": "वापस",
    "Next": "अगला",
    "Previous": "पिछला",
    "Close": "बंद करें",
    "Reset": "रीसेट",
    "Details": "विवरण",
    "View Details": "विवरण देखें",
    "Filter": "फ़िल्टर",
    "Sort": "क्रमबद्ध करें",
    "Search": "खोजें",
    "All": "सभी",
    "Select": "चुनें",
    "Select Game": "गेम चुनें",
    "Select Rarity": "दुर्लभता चुनें",
    "Select an option": "एक विकल्प चुनें",
    "Not enough Coins.": "पर्याप्त सिक्के नहीं हैं।",
    "Not enough Astral Shards.": "पर्याप्त एस्ट्रल शार्ड नहीं हैं।",
    "Purchase successful!": "खरीद सफल रही!",
    "Changes saved.": "बदलाव सहेज लिए गए।",
    "Action completed.": "कार्रवाई पूरी हुई।",
    "Something went wrong. Please try again.": "कुछ गलत हुआ। कृपया फिर से प्रयास करें।",
    "Only you can use this menu.": "इस मेनू का उपयोग केवल आप कर सकते हैं।",
    "Your collection, stats and showcase": "आपका संग्रह, आँकड़े और प्रदर्शन",
    "Browse characters, armaments and relics": "पात्र, हथियार और अवशेष देखें",
    "Owned entries and missing discoveries": "प्राप्त और अभी खोजे जाने वाले आइटम",
    "View rates, pity and summon options": "दर, पिटी और समन विकल्प देखें",
    "Manage your exhibition and upgrades": "अपनी प्रदर्शनी और अपग्रेड प्रबंधित करें",
    "Browse and manage shop items": "दुकान की वस्तुएँ देखें और प्रबंधित करें",
    "Arrange your active lineup and equipment": "अपनी सक्रिय टीम और उपकरण व्यवस्थित करें",
    "Milestones and curator titles": "मील के पत्थर और क्यूरेटर उपाधियाँ",
    "Choose an ASTRIX destination...": "ASTRIX का विकल्प चुनें...",
    "ASTRIX • One menu for your entire Multiverse journey": "ASTRIX • आपकी पूरी मल्टीवर्स यात्रा के लिए एक मेनू"
})


// Hindi coverage expansion: navigation, collection, index, profile, builds,
// weapons, rewards, errors, confirmations, and command feedback.
PHRASES["hi"].update({
    "Curator Profile": "क्यूरेटर प्रोफ़ाइल",
    "Multiverse Index": "मल्टीवर्स सूची",
    "My Collection": "मेरा संग्रह",
    "Your collection, stats and showcase": "आपका संग्रह, आँकड़े और प्रदर्शन",
    "Browse characters, armaments and relics": "पात्रों, हथियारों और अवशेषों को देखें",
    "Owned entries and missing discoveries": "प्राप्त प्रविष्टियाँ और बाकी खोजें",
    "View rates, pity and summon options": "दरें, पिटी और समन विकल्प देखें",
    "Manage your exhibition and upgrades": "अपनी प्रदर्शनी और उन्नयन प्रबंधित करें",
    "Browse and manage shop items": "दुकान की वस्तुएँ देखें और प्रबंधित करें",
    "Arrange your active lineup and equipment": "अपनी सक्रिय टीम और उपकरण व्यवस्थित करें",
    "Milestones and curator titles": "उपलब्धियाँ और क्यूरेटर उपाधियाँ",
    "Choose an ASTRIX destination...": "ASTRIX का एक अनुभाग चुनें...",
    "Your Resources": "आपके संसाधन",
    "Collection Progress": "संग्रह की प्रगति",
    "Progression": "विकास",
    "Coins": "सिक्के",
    "Astral Shards": "एस्ट्रल शार्ड",
    "Characters": "पात्र",
    "Armaments": "हथियार",
    "Relics": "अवशेष",
    "Search": "खोजें",
    "Filter": "छाँटें",
    "Sort": "क्रमबद्ध करें",
    "All": "सभी",
    "Back": "वापस",
    "Next": "अगला",
    "Previous": "पिछला",
    "Close": "बंद करें",
    "Reset": "रीसेट करें",
    "Details": "विवरण",
    "View Details": "विवरण देखें",
    "Page": "पृष्ठ",
    "Unlocked": "अनलॉक किया गया",
    "Locked": "लॉक किया गया",
    "Missing": "बाकी",
    "Owned": "प्राप्त",
    "Level": "स्तर",
    "Rarity": "दुर्लभता",
    "Game": "गेम",
    "Collection": "संग्रह",
    "Progress": "प्रगति",
    "Overview": "अवलोकन",
    "Equipment": "उपकरण",
    "Team": "टीम",
    "Stats": "आँकड़े",
    "Profile": "प्रोफ़ाइल",
    "Inventory": "सामान",
    "Shop": "दुकान",
    "Buy": "खरीदें",
    "Claim": "प्राप्त करें",
    "Cancel": "रद्द करें",
    "Confirm": "पुष्टि करें",
    "Loading...": "लोड हो रहा है...",
    "No entries found.": "कोई प्रविष्टि नहीं मिली।",
    "No results found.": "कोई परिणाम नहीं मिला।",
    "Your identity, active team and multiverse progress.": "आपकी पहचान, सक्रिय टीम और मल्टीवर्स की प्रगति।",
    "Could not open that ASTRIX screen. Run a menu again and choose another section.": "ASTRIX का यह पृष्ठ नहीं खुल सका। मेनू फिर से खोलें और कोई दूसरा अनुभाग चुनें।",
    "Only the curator who opened this menu can use its navigation.": "केवल इस मेनू को खोलने वाला क्यूरेटर ही इसके नेविगेशन का उपयोग कर सकता है।",
    "Only the curator who opened this menu can change their language.": "केवल इस मेनू को खोलने वाला क्यूरेटर ही भाषा बदल सकता है।",
    "Choose a destination from the menu below to open its interactive panel.": "इंटरैक्टिव पैनल खोलने के लिए नीचे दिए मेनू से कोई अनुभाग चुनें।",
    "Welcome back,": "वापसी पर स्वागत है,",
    "Unassigned": "निरुपित नहीं",
    "Unknown": "अज्ञात",
    "Common": "सामान्य",
    "Rare": "दुर्लभ",
    "Epic": "महाकाव्य",
    "Legendary": "प्रख्यात",
    "Mythic": "पौराणिक",
    "Character": "पात्र",
    "Weapon": "हथियार",
    "Armament": "हथियार",
    "Light Cone": "लाइट कोन",
    "W-Engine": "डब्ल्यू-इंजन",
    "Weapons": "हथियार",
    "Light Cones": "लाइट कोन",
    "W-Engines": "डब्ल्यू-इंजन",
    "Relic": "अवशेष",
    "Curios": "विचित्र वस्तुएँ",
    "Only Missing": "केवल बाकी",
    "Only Unlocked": "केवल अनलॉक किए गए",
    "All Games": "सभी गेम",
    "All Rarities": "सभी दुर्लभताएँ",
    "Name": "नाम",
    "Newest": "सबसे नया",
    "Ascending": "आरोही क्रम",
    "Descending": "अवरोही क्रम",
    "No artwork available": "कोई चित्र उपलब्ध नहीं",
    "Artwork unavailable": "चित्र उपलब्ध नहीं",
    "No character selected": "कोई पात्र नहीं चुना गया",
    "No weapon selected": "कोई हथियार नहीं चुना गया",
    "Select a character": "पात्र चुनें",
    "Select an armament": "हथियार चुनें",
    "Select a game": "गेम चुनें",
    "Select a rarity": "दुर्लभता चुनें",
    "Current Team": "वर्तमान टीम",
    "Team Slots": "टीम के स्थान",
    "Active Team": "सक्रिय टीम",
    "Team Builder": "टीम निर्माण",
    "Build Guide": "बिल्ड मार्गदर्शिका",
    "Build Overview": "बिल्ड का अवलोकन",
    "Recommended Build": "अनुशंसित बिल्ड",
    "Best Compatible Weapon": "सबसे उपयुक्त हथियार",
    "Alternative Weapons": "वैकल्पिक हथियार",
    "Weapon Ranking": "हथियारों की रैंकिंग",
    "Weapon Archive": "हथियार अभिलेख",
    "Weapon Details": "हथियार का विवरण",
    "Character Details": "पात्र का विवरण",
    "Character Profile": "पात्र की प्रोफ़ाइल",
    "Gameplay Focus": "गेमप्ले का मुख्य उद्देश्य",
    "Stat Priority": "आँकड़ों की प्राथमिकता",
    "Team Synergy": "टीम तालमेल",
    "Recommended Team": "अनुशंसित टीम",
    "Current Loadout": "वर्तमान साज-सज्जा",
    "Equip": "सुसज्जित करें",
    "Unequip": "हटाएँ",
    "Equipped": "सुसज्जित",
    "Not Equipped": "सुसज्जित नहीं",
    "Owned Characters": "प्राप्त पात्र",
    "Owned Armaments": "प्राप्त हथियार",
    "Missing Characters": "बाकी पात्र",
    "Missing Armaments": "बाकी हथियार",
    "Collection Completion": "संग्रह की पूर्णता",
    "Restoration": "पुनर्स्थापन",
    "Fragments": "टुकड़े",
    "Achievements": "उपलब्धियाँ",
    "Achievement Unlocked!": "उपलब्धि अनलॉक हुई!",
    "Daily Reward": "दैनिक इनाम",
    "Vote Reward": "मतदान इनाम",
    "Claim Rewards": "इनाम प्राप्त करें",
    "Expedition": "अभियान",
    "Expedition Dispatched!": "अभियान रवाना हो गया!",
    "No active expedition!": "कोई सक्रिय अभियान नहीं है!",
    "Your expedition team is already digging!": "आपकी अभियान टीम पहले से खुदाई कर रही है!",
    "Your Museum is already active!": "आपका संग्रहालय पहले से सक्रिय है!",
    "Summon": "समन",
    "Summon Banner": "समन बैनर",
    "Summon History": "समन इतिहास",
    "Drop Rates": "प्राप्ति दरें",
    "Pity": "पिटी काउंटर",
    "Guaranteed": "गारंटीशुदा",
    "Pull": "समन प्रयास",
    "Single Pull": "एक बार समन",
    "Ten Pulls": "दस बार समन",
    "Not enough Coins.": "पर्याप्त सिक्के नहीं हैं।",
    "Not enough Astral Shards.": "पर्याप्त एस्ट्रल शार्ड नहीं हैं।",
    "Purchase successful!": "खरीद सफल रही!",
    "You don't own this item yet.": "यह वस्तु अभी आपके पास नहीं है।",
    "You need to own this pass before toggling it.": "इसे चालू या बंद करने से पहले यह पास आपके पास होना चाहिए।",
    "Enabled": "चालू",
    "Disabled": "बंद",
    "On": "चालू",
    "Off": "बंद",
    "Yes": "हाँ",
    "No": "नहीं",
    "Settings": "सेटिंग",
    "Language Settings": "भाषा सेटिंग",
    "Current language": "वर्तमान भाषा",
    "Select a language from the menu below.": "नीचे दिए गए मेनू से भाषा चुनें।",
    "Only the person who opened this menu can change its language.": "केवल इस मेनू को खोलने वाला व्यक्ति भाषा बदल सकता है।",
    "An error occurred. Please try again.": "त्रुटि हुई। कृपया फिर से प्रयास करें।",
    "Something went wrong.": "कुछ गड़बड़ हो गई।",
    "This action is not available right now.": "यह कार्रवाई अभी उपलब्ध नहीं है।",
    "You do not have permission to do that.": "आपको ऐसा करने की अनुमति नहीं है।",
    "You cannot use someone else's menu.": "आप किसी दूसरे व्यक्ति का मेनू उपयोग नहीं कर सकते।",
    "This interaction has expired. Please run the command again.": "इस इंटरैक्शन की अवधि समाप्त हो गई है। कृपया कमांड फिर से चलाएँ।",
    "Please wait before trying again.": "दोबारा प्रयास करने से पहले कृपया प्रतीक्षा करें।",
    "Action cancelled.": "कार्रवाई रद्द कर दी गई।",
    "Are you sure?": "क्या आप सुनिश्चित हैं?",
    "Changes saved.": "बदलाव सहेज लिए गए।",
    "Settings saved.": "सेटिंग सहेज ली गई।",
    "Nothing to display.": "दिखाने के लिए कुछ नहीं है।",
    "No data available.": "कोई डेटा उपलब्ध नहीं है।",
    "Page {page} of {total}": "पृष्ठ {page} / {total}",
    "Showing {count} results": "{count} परिणाम दिखाए जा रहे हैं",
    "Search by name...": "नाम से खोजें...",
    "Filter by game": "गेम के अनुसार छाँटें",
    "Filter by rarity": "दुर्लभता के अनुसार छाँटें",
    "Filter by ownership": "प्राप्ति स्थिति के अनुसार छाँटें",
    "Sort by name": "नाम के अनुसार क्रमबद्ध करें",
    "Sort by rarity": "दुर्लभता के अनुसार क्रमबद्ध करें",
    "Sort by newest": "नवीनतम के अनुसार क्रमबद्ध करें"
})

# Expanded Simplified Chinese interface coverage for collection, catalog,
# progression, equipment, navigation, rewards, and common interaction feedback.
PHRASES["zh-CN"].update({
    "Language": "语言", "Language Settings": "语言设置",
    "Current language": "当前语言", "Select a language from the menu below.": "请从下方菜单选择语言。",
    "Characters": "角色", "Character": "角色", "Armaments": "武装", "Weapon": "武器",
    "Relics": "遗物", "Search": "搜索", "Filter": "筛选", "Sort": "排序",
    "All Games": "全部游戏", "All Rarities": "全部稀有度", "Only Missing": "仅显示未拥有",
    "Only Unlocked": "仅显示已解锁", "Owned": "已拥有", "Not Owned": "未拥有",
    "Unlocked": "已解锁", "Locked": "未解锁", "Missing": "缺失",
    "Collection": "收藏", "My Collection": "我的收藏", "Collection Progress": "收藏进度",
    "Progress": "进度", "Overview": "总览", "Details": "详情", "View Details": "查看详情",
    "Back": "返回", "Next": "下一页", "Previous": "上一页", "Close": "关闭",
    "Reset": "重置", "Page": "页", "of": "共", "Game": "游戏",
    "Rarity": "稀有度", "Level": "等级", "Rank": "阶级", "Description": "描述",
    "Abilities": "能力", "Effects": "效果", "Stats": "属性", "Base Stats": "基础属性",
    "Equipment": "装备", "Equipped": "已装备", "Unequipped": "未装备",
    "Equip": "装备", "Unequip": "卸下", "Enhance": "强化", "Upgrade": "升级",
    "Ascend": "突破", "Refine": "精炼", "Awaken": "觉醒",
    "Profile": "档案", "Curator Profile": "馆长档案", "Team": "队伍",
    "Team Builder": "队伍编成", "Current Team": "当前队伍", "Team Slots": "队伍位置",
    "Select a character": "选择角色", "Select an armament": "选择武装",
    "No character selected": "尚未选择角色", "No armament equipped": "尚未装备武装",
    "Museum": "博物馆", "Multiverse Index": "多元宇宙图鉴",
    "Astral Shop": "星界商店", "Summon": "召唤", "Achievements": "成就",
    "Inventory": "背包", "Shop": "商店", "Buy": "购买", "Claim": "领取",
    "Claim Rewards": "领取奖励", "Daily Reward": "每日奖励", "Vote Reward": "投票奖励",
    "Coins": "金币", "Astral Shards": "星界碎片", "Geodes": "星晶",
    "Loading...": "加载中...", "Please wait...": "请稍候……",
    "No entries found.": "没有找到条目。", "No results found.": "没有找到结果。",
    "Nothing to display.": "暂无可显示的内容。", "Unknown": "未知",
    "Common": "普通", "Rare": "稀有", "Epic": "史诗", "Legendary": "传说", "Mythic": "神话",
    "Confirm": "确认", "Cancel": "取消", "Settings": "设置",
    "Enabled": "已启用", "Disabled": "已停用", "On": "开启", "Off": "关闭",
    "Yes": "是", "No": "否", "Success": "成功", "Failed": "失败",
    "Something went wrong.": "发生错误。", "You don't own this item yet.": "你尚未拥有此物品。",
    "Not enough Coins.": "金币不足。", "Purchase successful!": "购买成功！",
    "Expedition Dispatched!": "远征队伍已出发！", "No active expedition!": "当前没有进行中的远征！",
    "Your Museum is already active!": "你的博物馆已经启用！",
    "Choose a destination from the menu below to open its interactive panel.": "请从下方菜单选择一个功能，打开对应的交互面板。",
    "Your collection, stats and showcase": "你的收藏、数据与展示",
    "Browse characters, armaments and relics": "浏览角色、武装与遗物",
    "Owned entries and missing discoveries": "已拥有与待发现条目",
    "Milestones and curator titles": "里程碑与馆长称号",
})



// Additional Hindi terminology for command help, weapon/build panels,
// progression, shop, museum, and interaction feedback.
PHRASES["hi"].update({
    "Help & Commands": "सहायता और कमांड",
    "Command Help": "कमांड सहायता",
    "Available Commands": "उपलब्ध कमांड",
    "Command Usage": "कमांड का उपयोग",
    "Examples": "उदाहरण",
    "Aliases": "वैकल्पिक नाम",
    "Prefix Commands": "प्रीफ़िक्स कमांड",
    "Slash Commands": "स्लैश कमांड",
    "Cooldown": "कूलडाउन",
    "You are on cooldown.": "आपका कूलडाउन अभी पूरा नहीं हुआ है।",
    "Try again in {seconds}s.": "{seconds} सेकंड बाद फिर प्रयास करें।",
    "Daily": "दैनिक",
    "Weekly": "साप्ताहिक",
    "Monthly": "मासिक",
    "Claim Daily Reward": "दैनिक इनाम प्राप्त करें",
    "Daily Streak": "दैनिक सिलसिला",
    "Login Streak": "लॉगिन सिलसिला",
    "Total Pulls": "कुल समन प्रयास",
    "Total Summons": "कुल समन",
    "Current Quest": "वर्तमान मिशन",
    "Quest Progress": "मिशन की प्रगति",
    "Quest Completed": "मिशन पूरा हुआ",
    "Quest Rewards": "मिशन के इनाम",
    "EXP": "अनुभव अंक",
    "Experience": "अनुभव",
    "Next Level": "अगला स्तर",
    "Max Level": "अधिकतम स्तर",
    "Upgrade": "उन्नत करें",
    "Upgrade Cost": "उन्नयन की लागत",
    "Upgrade Successful": "उन्नयन सफल रहा",
    "Not enough materials.": "पर्याप्त सामग्री नहीं है।",
    "Materials": "सामग्री",
    "Craft": "तैयार करें",
    "Crafting": "निर्माण",
    "Crafting Complete": "निर्माण पूरा हुआ",
    "Enhance": "बढ़ाएँ",
    "Enhancement": "संवर्धन",
    "Ascend": "आरोहण करें",
    "Ascension": "आरोहण",
    "Refine": "परिष्कृत करें",
    "Refinement": "परिष्करण",
    "Preset": "प्रीसेट",
    "Save Preset": "प्रीसेट सहेजें",
    "Load Preset": "प्रीसेट लोड करें",
    "Delete Preset": "प्रीसेट हटाएँ",
    "Showcase": "प्रदर्शन",
    "Featured Characters": "प्रमुख पात्र",
    "Favorite Characters": "पसंदीदा पात्र",
    "Favorite Armaments": "पसंदीदा हथियार",
    "Player Title": "खिलाड़ी उपाधि",
    "Custom Title": "कस्टम उपाधि",
    "Equip Title": "उपाधि सुसज्जित करें",
    "Title Equipped": "उपाधि सुसज्जित कर दी गई",
    "No title selected": "कोई उपाधि नहीं चुनी गई",
    "Museum": "संग्रहालय",
    "Museum Level": "संग्रहालय स्तर",
    "Museum Upgrade": "संग्रहालय उन्नयन",
    "Exhibition": "प्रदर्शनी",
    "Exhibits": "प्रदर्शित वस्तुएँ",
    "Display Case": "प्रदर्शन कक्ष",
    "Place Exhibit": "प्रदर्शनी में रखें",
    "Remove Exhibit": "प्रदर्शनी से हटाएँ",
    "Restore": "पुनर्स्थापित करें",
    "Restore Item": "वस्तु पुनर्स्थापित करें",
    "Restored Relics": "पुनर्स्थापित अवशेष",
    "Restoration Complete": "पुनर्स्थापन पूरा हुआ",
    "Shop Inventory": "दुकान का सामान",
    "Refresh Shop": "दुकान रीफ़्रेश करें",
    "Purchase": "खरीदारी करें",
    "Sell": "बेचें",
    "Price": "कीमत",
    "Quantity": "मात्रा",
    "Owned: {count}": "प्राप्त: {count}",
    "Required: {count}": "आवश्यक: {count}",
    "Available: {count}": "उपलब्ध: {count}",
    "Locked Content": "लॉक की गई सामग्री",
    "Unlock Requirement": "अनलॉक करने की शर्त",
    "Requirements": "आवश्यकताएँ",
    "Requirement not met.": "आवश्यक शर्त पूरी नहीं हुई है।",
    "Already unlocked.": "यह पहले से अनलॉक है।",
    "Successfully unlocked!": "सफलतापूर्वक अनलॉक हो गया!",
    "No characters found.": "कोई पात्र नहीं मिला।",
    "No weapons found.": "कोई हथियार नहीं मिला।",
    "No armaments found.": "कोई हथियार नहीं मिला।",
    "No builds found.": "कोई बिल्ड नहीं मिली।",
    "No achievements yet.": "अभी तक कोई उपलब्धि नहीं है।",
    "No rewards available.": "कोई इनाम उपलब्ध नहीं है।",
    "Choose an option": "एक विकल्प चुनें",
    "Select an entry": "एक प्रविष्टि चुनें",
    "Select a character to view details.": "विवरण देखने के लिए कोई पात्र चुनें।",
    "Select a weapon to view details.": "विवरण देखने के लिए कोई हथियार चुनें।",
    "Select a build to view details.": "विवरण देखने के लिए कोई बिल्ड चुनें।",
    "Search the catalog...": "कैटलॉग में खोजें...",
    "Search characters...": "पात्र खोजें...",
    "Search weapons...": "हथियार खोजें...",
    "Search armaments...": "हथियार खोजें...",
    "Search builds...": "बिल्ड खोजें...",
    "Search achievements...": "उपलब्धियाँ खोजें...",
    "Filter Results": "परिणाम छाँटें",
    "Clear Filters": "फ़िल्टर हटाएँ",
    "Apply Filters": "फ़िल्टर लागू करें",
    "No filters applied": "कोई फ़िल्टर लागू नहीं है",
    "Recently Added": "हाल ही में जोड़े गए",
    "Recently Updated": "हाल ही में अपडेट किए गए",
    "Highest Rarity": "सबसे अधिक दुर्लभता",
    "Lowest Rarity": "सबसे कम दुर्लभता",
    "A-Z": "अ से ज्ञ",
    "Z-A": "ज्ञ से अ",
    "Ascending Order": "बढ़ते क्रम में",
    "Descending Order": "घटते क्रम में",
    "Show More": "और दिखाएँ",
    "Show Less": "कम दिखाएँ",
    "View All": "सभी देखें",
    "Return to Menu": "मेनू पर लौटें",
    "Main Menu": "मुख्य मेनू",
    "Open Menu": "मेनू खोलें",
    "Refresh": "रीफ़्रेश करें",
    "Retry": "फिर प्रयास करें",
    "Copy": "कॉपी करें",
    "Copied!": "कॉपी हो गया!",
    "Share": "साझा करें",
    "Are you sure you want to reset?": "क्या आप वाकई रीसेट करना चाहते हैं?",
    "This cannot be undone.": "इसे पूर्ववत नहीं किया जा सकता।",
    "Operation successful.": "कार्रवाई सफल रही।",
    "Operation failed.": "कार्रवाई विफल रही।",
    "Data saved successfully.": "डेटा सफलतापूर्वक सहेजा गया।",
    "Failed to save data.": "डेटा सहेजने में विफल।",
    "Connection error. Please try again.": "कनेक्शन में त्रुटि। कृपया फिर प्रयास करें।",
    "The requested entry could not be found.": "अनुरोधित प्रविष्टि नहीं मिली।",
    "This feature is under maintenance.": "यह सुविधा रखरखाव के अधीन है।",
    "This feature is coming soon.": "यह सुविधा जल्द आ रही है।"
})
