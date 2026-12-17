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


def single_flight_view_callback(callback):
    """Prevent overlapping state-changing callbacks on the same view.

    The claim is acquired synchronously before the callback's first await and
    always released, including when a callback raises. Duplicate clicks receive
    a private acknowledgement instead of running the transaction twice.
    """
    @wraps(callback)
    async def guarded(view, interaction, *args, **kwargs):
        if not claim_view_interaction(view):
            response = getattr(interaction, "response", None)
            try:
                if response is not None and not interaction_is_done(interaction):
                    sender = getattr(response, "send_message", None)
                    if callable(sender):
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
                        await sender(duplicate_message, ephemeral=True)
            except Exception:
                # A duplicate acknowledgement must never trigger the action
                # again or mask the original in-flight operation.
                pass
            return None
        try:
            return await callback(view, interaction, *args, **kwargs)
        finally:
            release_view_interaction(view)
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
