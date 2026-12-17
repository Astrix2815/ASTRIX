"""Shared interaction policies for ASTRIX Discord views.

Keep this module dependency-light so command cogs and view modules can adopt
one consistent mode, row-planning, acknowledgement, and single-flight policy.
"""
from __future__ import annotations

from functools import wraps


def resolve_phone_mode(cog=None, user_id=None, *, player=None) -> bool:
    """Resolve only the user's saved preference; never infer the Discord client."""
    if isinstance(player, dict) and "phone_mode" in player:
        value = player.get("phone_mode")
        if isinstance(value, str):
            return value.strip().casefold() in {"1", "true", "yes", "on", "phone"}
        return bool(value)
    if cog is None or user_id is None:
        return False
    try:
        from museum.phone_mode import get_saved_phone_mode
        return bool(get_saved_phone_mode(cog, user_id))
    except Exception as exc:
        # A failed preference read must be visible in logs instead of silently
        # making every affected screen look like a deliberate PC selection.
        print(
            f"[ASTRIX UI] phone_mode lookup failed for user={user_id}: "
            f"{type(exc).__name__}: {exc}",
            flush=True,
        )
        return False


def plan_action_rows(actions, *, phone_mode: bool, max_rows: int = 5):
    """Pack action identifiers into Discord-safe rows and pages.

    Phone mode deliberately uses one action per row. PC mode uses four,
    leaving room for a fifth control such as Back/Close where appropriate.
    The return value is a list of pages, each containing rows of actions.
    """
    if max_rows < 1 or max_rows > 5:
        raise ValueError("Discord messages support between 1 and 5 action rows")
    capacity = 1 if phone_mode else 4
    rows = []
    current = []
    for action in actions:
        current.append(action)
        if len(current) == capacity:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    return [
        rows[index:index + max_rows]
        for index in range(0, len(rows), max_rows)
    ] or [[]]



# Recognizable icon-only actions receive a visible text name. Discord does not
# expose web-style aria-label/tooltip attributes on message buttons, so the
# component label is the accessible name announced by supported clients.
_BUTTON_EMOJI_LABELS = {
    "◀": "Previous", "◀️": "Previous", "⬅": "Back", "⬅️": "Back",
    "▶": "Next", "▶️": "Next", "➡": "Next", "➡️": "Next",
    "⏪": "Previous", "⏩": "Next", "❮": "Previous", "❯": "Next",
    "‹": "Previous", "›": "Next", "←": "Back", "→": "Next",
    "✕": "Clear", "×": "Clear",
    "🔍": "Search", "🔎": "Search", "✖": "Clear", "✖️": "Clear",
    "❌": "Clear", "↩": "Back", "↩️": "Back", "🔙": "Back",
    "🏠": "Home", "🔄": "Refresh", "❔": "Help", "❓": "Help",
    "🎁": "Claim", "📖": "Details", "📚": "Guide",
    "📦": "Inventory", "⏱": "Cooldown", "⏱️": "Cooldown",
    "⚡": "Use", "🪨": "Geode", "🛠": "Settings", "🛠️": "Settings",
}


def accessible_button_label(item) -> str | None:
    """Return a concise human-readable name for a known icon-only Discord button.

    Prefer a semantic custom_id when available; otherwise use a conservative
    emoji vocabulary. Unknown artwork/game icons remain untouched rather than
    receiving a misleading generic label.
    """
    # Some controls are intentionally icon-only because their meaning is
    # immediately recognizable (for example, left/right page arrows). Discord
    # has no separate aria-label property; their Unicode emoji is still exposed
    # by supported clients. Views opt in explicitly so other icon-only actions
    # continue to receive a visible semantic label.
    if getattr(item, "_astrix_icon_only", False):
        return None
    current_label = str(getattr(item, "label", None) or "").strip()
    if current_label:
        # Arrow-only labels are visually compact but not a meaningful action
        # name for assistive technology or players unfamiliar with the icon.
        mapped_label = _BUTTON_EMOJI_LABELS.get(current_label)
        if mapped_label:
            return mapped_label
        return None
    custom_id = str(getattr(item, "custom_id", "") or "").casefold()
    custom_labels = (
        (("previous", "prev", "page_back"), "Previous"),
        (("next", "page_forward"), "Next"),
        (("search", "find"), "Search"),
        (("clear", "reset"), "Clear"),
        (("back", "return", "close"), "Back"),
        (("home",), "Home"),
        (("refresh", "reload"), "Refresh"),
        (("claim", "collect"), "Claim"),
        (("detail", "inspect"), "Details"),
        (("inventory", "items"), "Inventory"),
        (("cooldown",), "Cooldown"),
        (("help", "guide"), "Help"),
    )
    for tokens, label in custom_labels:
        if any(token in custom_id for token in tokens):
            return label
    emoji = getattr(item, "emoji", None)
    if emoji is None:
        return None
    return _BUTTON_EMOJI_LABELS.get(str(emoji).strip())

def disable_view(view) -> int:
    """Disable every interactive child and return the number changed."""
    changed = 0
    walker = getattr(view, "walk_children", None)
    if callable(walker):
        try:
            children = list(walker())
        except (TypeError, RuntimeError):
            children = list(getattr(view, "children", ()))
    else:
        children = list(getattr(view, "children", ()))
    for item in children:
        if hasattr(item, "disabled") and not item.disabled:
            item.disabled = True
            changed += 1
    return changed


def claim_view_interaction(view) -> bool:
    """Atomically claim a view callback before its first await.

    Discord callbacks run on one event loop. Setting the flag synchronously
    prevents a second callback from entering while the first is doing I/O.
    """
    if getattr(view, "_astrix_interaction_processing", False):
        return False
    view._astrix_interaction_processing = True
    return True


def release_view_interaction(view) -> None:
    """Release a previously claimed callback after completion or failure."""
    view._astrix_interaction_processing = False


async def _send_duplicate_click_feedback(view, interaction) -> None:
    """Tell a player that another action on this view is still running."""
    response = getattr(interaction, "response", None)
    try:
        language = getattr(view, "language", None)
        player = getattr(view, "player", None)
        if not language and isinstance(player, dict):
            language = player.get("language")
        duplicate_message = "This action is already being processed. Please wait."
        try:
            from museum.i18n import ui_text
            duplicate_message = ui_text(language, duplicate_message)
        except Exception:
            pass
        if interaction_is_done(interaction):
            followup = getattr(interaction, "followup", None)
            sender = getattr(followup, "send", None)
        else:
            sender = getattr(response, "send_message", None)
        if callable(sender):
            await sender(duplicate_message, ephemeral=True)
    except Exception:
        # A duplicate acknowledgement must never trigger the action again or
        # mask the original in-flight operation.
        pass


async def _invoke_single_flight(view, callback, interaction, *args, **kwargs):
    if not claim_view_interaction(view):
        await _send_duplicate_click_feedback(view, interaction)
        return None
    try:
        return await callback(interaction, *args, **kwargs)
    finally:
        release_view_interaction(view)


def single_flight_callback(view, callback):
    """Guard a dynamically assigned component callback using its owning view.

    Use this for callbacks created inside _rebuild_controls(), where the
    callback signature receives only the interaction rather than self.
    """
    @wraps(callback)
    async def guarded(interaction, *args, **kwargs):
        return await _invoke_single_flight(
            view, callback, interaction, *args, **kwargs
        )
    return guarded


def single_flight_view_callback(callback):
    """Prevent overlapping state-changing callbacks on the same view.

    The claim is acquired synchronously before the callback's first await and
    always released, including when a callback raises. Duplicate clicks receive
    a private acknowledgement instead of running the transaction twice.
    """
    @wraps(callback)
    async def guarded(view, interaction, *args, **kwargs):
        return await _invoke_single_flight(
            view,
            lambda current_interaction, *inner_args, **inner_kwargs: callback(
                view, current_interaction, *inner_args, **inner_kwargs
            ),
            interaction,
            *args,
            **kwargs,
        )
    return guarded

def interaction_is_done(interaction) -> bool:
    """Return whether an interaction was acknowledged, tolerating lightweight mocks."""
    response = getattr(interaction, "response", None)
    is_done = getattr(response, "is_done", None)
    if not callable(is_done):
        return False
    try:
        return bool(is_done())
    except Exception:
        return False


async def defer_interaction(interaction, *, ephemeral: bool = False,
                            thinking: bool | None = None,
                            update_source: bool = False) -> bool:
    """Acknowledge once while preserving Discord's default component semantics."""
    response = getattr(interaction, "response", None)
    if response is None:
        raise AttributeError("interaction has no response object")
    if interaction_is_done(interaction):
        return False
    defer = getattr(response, "defer", None)
    if not callable(defer):
        raise AttributeError("interaction response does not support defer()")
    if update_source:
        await defer(thinking=False)
    elif thinking is None and not ephemeral:
        await defer()
    elif thinking is None:
        await defer(ephemeral=True)
    else:
        await defer(ephemeral=ephemeral, thinking=thinking)
    return True
