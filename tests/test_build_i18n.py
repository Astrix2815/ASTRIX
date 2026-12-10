from museum.build_i18n import build_text


def test_build_archive_picker_copy_is_localized_for_all_supported_locales():
    for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
        assert build_text(locale, "Character Selection") != "Character Selection"
        assert build_text(locale, "CHARACTERS FOUND") != "CHARACTERS FOUND"
        assert build_text(locale, "ARCHIVE CONTROLS") != "ARCHIVE CONTROLS"
        assert build_text(locale, "Weapon verified") != "Weapon verified"
        assert build_text(locale, "Research pending") != "Research pending"


def test_build_banner_labels_are_localized():
    for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
        assert build_text(locale, "CHARACTER PROFILE") != "CHARACTER PROFILE"
        assert build_text(locale, "TEAM SYNERGY BLUEPRINT") != "TEAM SYNERGY BLUEPRINT"
        assert build_text(locale, "WEAPON FIT METHODOLOGY") != "WEAPON FIT METHODOLOGY"


def test_dynamic_build_confirmation_preserves_character_name():
    assert build_text("vi", "✦ Opened the Build Guide for **Acheron**.") == (
        "✦ Đã mở Hướng dẫn Build cho **Acheron**."
    )


def test_canonical_character_names_are_not_translated():
    assert build_text("vi", "Acheron") == "Acheron"
