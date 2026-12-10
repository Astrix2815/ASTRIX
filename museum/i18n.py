"""Per-player language preferences and compact ASTRIX UI translations."""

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
        "current": "Current language",
        "prompt": "Select a language from the menu below.",
        "saved": "Language preference saved: **{language}**.",
        "button": "Language",
        "not_owner": "Only the person who opened this menu can change its language.",
    },
    "vi": {
        "title": "Cài đặt ngôn ngữ ASTRIX",
        "description": "Chọn ngôn ngữ ASTRIX hiển thị cho tài khoản của bạn. Lựa chọn được lưu riêng và không ảnh hưởng người khác.",
        "current": "Ngôn ngữ hiện tại",
        "prompt": "Chọn ngôn ngữ trong menu bên dưới.",
        "saved": "Đã lưu ngôn ngữ: **{language}**.",
        "button": "Ngôn ngữ",
        "not_owner": "Chỉ người mở menu này mới có thể thay đổi ngôn ngữ.",
    },
    "ja": {
        "title": "ASTRIX 言語設定",
        "description": "ASTRIXで使用する言語を選択してください。この設定は保存され、あなたのアカウントにのみ適用されます。",
        "current": "現在の言語",
        "prompt": "下のメニューから言語を選択してください。",
        "saved": "言語設定を保存しました：**{language}**。",
        "button": "言語",
        "not_owner": "このメニューを開いたユーザーのみ言語を変更できます。",
    },
    "zh-CN": {
        "title": "ASTRIX 语言设置",
        "description": "选择 ASTRIX 在你的账户中使用的语言。设置会自动保存，且仅影响你本人。",
        "current": "当前语言",
        "prompt": "请从下方菜单选择语言。",
        "saved": "语言偏好已保存：**{language}**。",
        "button": "语言",
        "not_owner": "只有打开此菜单的用户才能更改语言。",
    },
    "hi": {
        "title": "ASTRIX भाषा सेटिंग",
        "description": "ASTRIX के लिए अपनी पसंदीदा भाषा चुनें। आपकी पसंद सेव होगी और केवल आपके खाते पर लागू होगी।",
        "current": "वर्तमान भाषा",
        "prompt": "नीचे दिए गए मेनू से भाषा चुनें।",
        "saved": "भाषा सेटिंग सेव हो गई: **{language}**।",
        "button": "भाषा",
        "not_owner": "केवल इस मेनू को खोलने वाला व्यक्ति भाषा बदल सकता है।",
    },
}


def normalize_language(language: str | None) -> str:
    value = str(language or "en").strip()
    aliases = {
        "english": "en", "en-us": "en", "en-gb": "en",
        "vietnamese": "vi", "vn": "vi", "vi-vn": "vi",
        "japanese": "ja", "jp": "ja", "ja-jp": "ja",
        "chinese": "zh-CN", "zh": "zh-CN", "zh-cn": "zh-CN",
        "hindi": "hi", "in": "hi", "hi-in": "hi",
    }
    value = aliases.get(value.casefold(), value)
    return value if value in LANGUAGES else "en"


def language_text(language: str | None, key: str, **kwargs) -> str:
    locale = normalize_language(language)
    template = TEXT.get(locale, TEXT["en"]).get(key, TEXT["en"].get(key, key))
    return template.format(**kwargs)
