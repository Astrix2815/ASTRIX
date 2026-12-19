"""Language exposure policy for ASTRIX UI controls.

Legacy Spanish, French and German locale recognition remains available to the
community assistant, but those incomplete UI packs are not offered in settings.
"""
# Active player-facing UI locales for the current release.
SELECTABLE_LANGUAGE_CODES = ("en", "vi", "ja", "zh-CN", "hi", "ko")

# Recognized legacy/future locales remain in i18n metadata for compatibility,
# but must not be added to player settings or active UI parity gates yet.
FUTURE_LANGUAGE_CODES = ("es", "fr", "de")
