"""Small, auditable reasoning helpers over authoritative ASTRIX config."""
from __future__ import annotations

from museum.config import GEODE_STONES


def compare_geodes(language: str = "en") -> str:
    """Compare configured Geodes using cost and unlock chance, without false EV claims.

    Cost-per-chance-point is a descriptive ratio only: Geodes have different
    guaranteed rarity floors and fragment outcomes, so it is not a universal
    measure of reward value.
    """
    rows = []
    for key, stone in GEODE_STONES.items():
        chance = float(stone["full_item_chance"])
        cost = int(stone["cost"])
        if not 0 < chance <= 1 or cost <= 0:
            return None
        rows.append({
            "key": key,
            "name": str(stone["name"]),
            "cost": cost,
            "tier": str(stone["min_tier"]),
            "chance": chance,
            "chance_percent": chance * 100,
            "fragments": int(stone["bonus_fragments"]),
            "event_only": bool(stone.get("event_only")),
            "cost_per_point": cost / (chance * 100),
        })
    if len(rows) < 2:
        return None

    lang = str(language or "en").casefold()
    if lang.startswith("vi"):
        title = "**So sánh Geode theo cấu hình ASTRIX**"
        header = "• **{name}** — {cost:,} Coins · bảo đảm {tier}+ · {chance:.0f}% mở nguyên món · trượt nhận +{fragments} mảnh{event}"
        ratio = "Chi phí trên mỗi 1 điểm phần trăm cơ hội mở nguyên món: **{ratio:,.1f} Coins**."
        note = ("Đây chỉ là tỷ lệ chi phí/cơ hội, không phải giá trị kỳ vọng hay kết luận món nào lời nhất: "
                "mỗi loại có mức phẩm bảo đảm và phần thưởng mảnh khác nhau.")
        footer = "Dữ liệu: museum.config.GEODE_STONES."
    else:
        title = "**Geode comparison — ASTRIX configuration**"
        header = "• **{name}** — {cost:,} Coins · guaranteed {tier}+ · {chance_percent:.0f}% full unlock · +{fragments} fragments on failure{event}"
        ratio = "Cost per 1 percentage point of full-unlock chance: **{ratio:,.1f} Coins**."
        note = ("This is a cost/chance ratio, not expected value or proof that one option is universally best: "
                "each Geode has a different guaranteed rarity floor and fragment outcome.")
        footer = "Source: museum.config.GEODE_STONES."

    lines = [title]
    for row in rows:
        event = " · event-only" if row["event_only"] else ""
        if lang.startswith("vi") and row["event_only"]:
            event = " · chỉ có trong event"
        lines.append(header.format(**row, event=event))
        lines.append(ratio.format(ratio=row["cost_per_point"]))
    lines.extend([note, footer])
    return "\n".join(lines)
