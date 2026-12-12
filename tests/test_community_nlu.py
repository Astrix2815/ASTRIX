"""Regression tests for the offline multilingual assistant normalizer."""
from museum.community_nlu import normalize_message

def test_vietnamese_teencode_and_unaccented_text_keep_game_terms():
    value = normalize_message("crack la lam j v, ko hieu", "vi")
    assert "crack" in value
    assert "what can you do" in value
    assert "khong" in value

def test_vietnamese_accented_and_unaccented_feature_phrases():
    accented = normalize_message("Mình muốn xem bộ sưu tập", "vi")
    unaccented = normalize_message("minh muon xem bo suu tap", "vi")
    assert "collection" in accented
    assert "collection" in unaccented

def test_english_slang_and_typos_are_normalized():
    value = normalize_message("wut does crack do rn? plz help", "en")
    assert "what" in value
    assert "crack" in value
    assert "right now" in value
    assert "please" in value
    assert "help" in value

def test_japanese_feature_words_are_recognized_without_transliteration():
    value = normalize_message("ガチャのやり方を教えて", "ja")
    assert "ガチャ" in value
    assert "pull" in value

def test_simplified_chinese_feature_words_are_recognized():
    value = normalize_message("抽卡怎么用", "zh-CN")
    assert "抽卡" in value
    assert "pull" in value

def test_korean_feature_words_are_recognized():
    value = normalize_message("캐릭터 뽑기", "ko")
    assert "캐릭터" in value
    assert "character" in value
    assert "pull" in value

def test_hindi_feature_words_are_recognized():
    value = normalize_message("नमस्ते मदद", "hi")
    assert "hello" in value
    assert "help" in value

def test_mentions_and_urls_do_not_pollute_intent_text():
    value = normalize_message("<@123456> how do I use crack https://example.com", "en")
    assert "<@123456>" not in value
    assert "URL" in value
    assert "crack" in value
