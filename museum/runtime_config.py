"""Safe environment configuration helpers for ASTRIX runtime startup."""
from __future__ import annotations

import os
from collections.abc import Mapping


DISCORD_TOKEN_VARIABLES = ("DISCORD_TOKEN", "BOT_TOKEN", "TOKEN")


def resolve_discord_token(
    environ: Mapping[str, str] | None = None,
) -> tuple[str | None, str | None]:
    """Return (token, variable_name) without exposing the secret in logs.

    Surrounding whitespace and accidental matching quote wrappers are removed.
    Empty values are ignored so a blank preferred alias does not block fallback.
    """
    source = os.environ if environ is None else environ
    for variable_name in DISCORD_TOKEN_VARIABLES:
        raw_value = source.get(variable_name)
        if not isinstance(raw_value, str):
            continue
        token = raw_value.strip()
        if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
            token = token[1:-1].strip()
        if token:
            return token, variable_name
    return None, None
