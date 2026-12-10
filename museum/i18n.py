"""Per-player localization for ASTRIX embeds and Discord components.

Unknown/canonical game data is deliberately left untouched; only known UI
phrases are translated, with English as the safe fallback.
"""
import re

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

def ui_text(language: str | None, value: str) -> str:
    """Translate known UI phrases while preserving unknown names and data."""
    locale = normalize_language(language)
    if locale == "en" or not isinstance(value, str):
        return value
    phrases = PHRASES.get(locale, {})
    # Longest-first prevents a short label replacing part of a longer phrase.
    for source in sorted(phrases, key=len, reverse=True):
        # Match whole UI words/phrases so labels such as "All" never corrupt
        # unrelated words such as "Allow" or canonical names.
        pattern = r"(?<![A-Za-z])" + re.escape(source) + r"(?![A-Za-z])"
        value = re.sub(pattern, lambda _m, translated=phrases[source]: translated, value, flags=re.IGNORECASE)
    return value

def localize_embed(embed, language: str | None):
    """Translate visible embed copy in-place; leave artwork and canonical names intact."""
    if normalize_language(language) == "en" or embed is None:
        return embed
    for attr in ("title", "description"):
        value = getattr(embed, attr, None)
        if value:
            setattr(embed, attr, ui_text(language, value))
    for field in getattr(embed, "_fields", []):
        field["name"] = ui_text(language, field.get("name", ""))
        field["value"] = ui_text(language, field.get("value", ""))
    footer = getattr(embed, "_footer", {})
    if footer.get("text"):
        footer["text"] = ui_text(language, footer["text"])
    author = getattr(embed, "_author", {})
    if author.get("name"):
        author["name"] = ui_text(language, author["name"])
    return embed

def localize_view(view, language: str | None):
    """Translate labels, placeholders and select-option copy on a Discord view."""
    if normalize_language(language) == "en" or view is None:
        return view
    for item in getattr(view, "children", []):
        if getattr(item, "label", None):
            item.label = ui_text(language, item.label)
        if getattr(item, "placeholder", None):
            item.placeholder = ui_text(language, item.placeholder)
        for option in getattr(item, "options", []) or []:
            option.label = ui_text(language, option.label)
            if option.description:
                option.description = ui_text(language, option.description)
    return view
