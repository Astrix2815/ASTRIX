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

def normalize_language(language: str | None) -> str:
    value = str(language or "en").strip()
    aliases = {
        "english": "en", "en-us": "en", "en-gb": "en", "vietnamese": "vi", "vn": "vi", "vi-vn": "vi",
        "japanese": "ja", "jp": "ja", "ja-jp": "ja", "chinese": "zh-CN", "zh": "zh-CN", "zh-cn": "zh-CN",
        "hindi": "hi", "in": "hi", "hi-in": "hi",
    }
    value = aliases.get(value.casefold(), value)
    return value if value in LANGUAGES else "en"

def language_text(language: str | None, key: str, **kwargs) -> str:
    locale = normalize_language(language)
    template = TEXT.get(locale, TEXT["en"]).get(key, TEXT["en"].get(key, key))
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
        value = re.sub(pattern, lambda _m, translated=phrases[source]: translated, value)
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
