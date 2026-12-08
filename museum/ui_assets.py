"""Helpers that attach the bundled UI artwork (assets/ui) to embeds."""

from __future__ import annotations

import os

import discord

ASSET_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "ui"
)


def _path(filename: str) -> str | None:
  p = os.path.join(ASSET_DIR, filename)
  return p if os.path.isfile(p) else None


def banner_file(key: str) -> discord.File | None:
  """A fresh File for assets/ui/banner_<key>.png (None if it is missing)."""
  p = _path(f"banner_{key}.png")
  return discord.File(p, filename=f"banner_{key}.png") if p else None


def set_banner(embed: discord.Embed, key: str) -> discord.Embed:
  """Point the embed image at the banner (call banner_file() when sending)."""
  if _path(f"banner_{key}.png") and not embed.image.url:
    embed.set_image(url=f"attachment://banner_{key}.png")
  return embed


def add_emblem(embed: discord.Embed, files: list, key: str) -> None:
  """Small emblem as thumbnail, for screens that already show artwork."""
  p = _path(f"emblem_{key}.png")
  if p and not embed.thumbnail.url:
    embed.set_thumbnail(url=f"attachment://emblem_{key}.png")
    files.append(discord.File(p, filename=f"emblem_{key}.png"))
