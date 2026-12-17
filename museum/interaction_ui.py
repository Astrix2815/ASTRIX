"""Shared user-facing error handling for ASTRIX Discord views and modals."""
from __future__ import annotations

import logging

import discord

from museum.i18n import normalize_language, ui_text
from museum.ui_policy import interaction_is_done

_LOG = logging.getLogger(__name__)


def _interaction_language(owner) -> str:
    """Resolve a saved locale from a view, modal, or its parent without I/O."""
    seen = set()
    current = owner
    for _ in range(4):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        language = getattr(current, "language", None)
        if not language:
            player = getattr(current, "player", None)
            if isinstance(player, dict):
                language = player.get("language")
        if language:
            return normalize_language(language)
        current = (
            getattr(current, "parent_view", None)
            or getattr(current, "picker", None)
            or getattr(current, "view", None)
        )
    return "en"


async def _send_interaction_error(interaction, owner, *, surface: str) -> None:
    language = _interaction_language(owner)
    message = (
        ui_text(language, "Something went wrong.")
        + " "
        + ui_text(language, "Please try again.")
    )
    try:
        if interaction_is_done(interaction):
            followup = getattr(interaction, "followup", None)
            sender = getattr(followup, "send", None)
            if callable(sender):
                await sender(message, ephemeral=True)
                return
        response = getattr(interaction, "response", None)
        sender = getattr(response, "send_message", None)
        if callable(sender) and not interaction_is_done(interaction):
            await sender(message, ephemeral=True)
    except discord.HTTPException:
        _LOG.warning("Could not deliver %s interaction error feedback", surface)


class AstrixView(discord.ui.View):
    """Base View that reports callback failures and expires controls safely."""

    async def on_timeout(self) -> None:
        from museum.ui_policy import disable_view

        disable_view(self)
        message = getattr(self, "message", None)
        if message is not None:
            try:
                await message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                _LOG.debug("Could not update expired ASTRIX view %s", type(self).__name__)

    async def on_error(self, interaction, error, item) -> None:
        _LOG.exception(
            "ASTRIX view callback failed: view=%s item=%s",
            type(self).__name__,
            getattr(item, "custom_id", None) or type(item).__name__,
            exc_info=(type(error), error, error.__traceback__),
        )
        await _send_interaction_error(interaction, self, surface="view")


class AstrixLayoutView(discord.ui.LayoutView):
    """LayoutView counterpart with shared error and timeout handling."""

    async def on_timeout(self) -> None:
        from museum.ui_policy import disable_view

        disable_view(self)
        message = getattr(self, "message", None)
        if message is not None:
            try:
                await message.edit(view=self)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                _LOG.debug("Could not update expired ASTRIX layout %s", type(self).__name__)

    async def on_error(self, interaction, error, item) -> None:
        _LOG.exception(
            "ASTRIX layout callback failed: view=%s item=%s",
            type(self).__name__,
            getattr(item, "custom_id", None) or type(item).__name__,
            exc_info=(type(error), error, error.__traceback__),
        )
        await _send_interaction_error(interaction, self, surface="layout view")


class AstrixModal(discord.ui.Modal):
    """Base Modal that reports unexpected submit failures privately."""

    async def on_error(self, interaction, error) -> None:
        _LOG.exception(
            "ASTRIX modal submission failed: modal=%s",
            type(self).__name__,
            exc_info=(type(error), error, error.__traceback__),
        )
        await _send_interaction_error(interaction, self, surface="modal")
