"""Regression tests for the ASTRAL ARCADE cosmetic detail catalogue."""

from museum.arcade_progression import COSMETIC_CATALOG


def test_every_cosmetic_has_a_player_facing_detail_description():
    assert len(COSMETIC_CATALOG) == 14
    for item_id, item in COSMETIC_CATALOG.items():
        description = item.get("description")
        assert isinstance(description, str), item_id
        assert len(description.strip()) >= 30, item_id


def test_seasonal_cosmetics_explain_their_limited_availability():
    for item_id, item in COSMETIC_CATALOG.items():
        if item.get("seasonal"):
            assert "season" in item["description"].lower(), item_id
