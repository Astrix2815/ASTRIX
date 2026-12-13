"""Fake bot / Context / cog helpers shared by bench_commands.py and the concurrency test.

Importing this module needs discord.py (museum.cog imports it). Nothing here
touches the network or the real museum_saves.json: ``make_cog`` chdir()s into a
temp directory because MuseumGame hard-codes the relative save path.
"""
import os
import tempfile
from types import SimpleNamespace
from unittest.mock import MagicMock

for _var in ("GITHUB_TOKEN", "astrix_save", "GITHUB_REPO", "GITHUB_RAW_BASE"):
    os.environ.pop(_var, None)


class FakeAvatar:
    async def read(self):
        return b""

    url = "https://example.invalid/avatar.png"


class FakeCtx:
    """Just enough of commands.Context for the cog commands; records every send()."""

    def __init__(self, uid=1, name="Tester"):
        self.author = SimpleNamespace(id=uid, display_name=name, name=name,
                                      display_avatar=FakeAvatar(), mention=f"<@{uid}>")
        self.guild = None
        self.channel = SimpleNamespace(id=1, send=self._send)
        self.interaction = None
        self.sent = []

    async def _send(self, *args, **kwargs):
        self.sent.append((args, kwargs))
        return SimpleNamespace(edit=self._edit, id=len(self.sent))

    send = _send
    reply = _send

    async def _edit(self, *args, **kwargs):
        return None

    async def defer(self, *args, **kwargs):
        return None

    def typing(self):
        class _T:
            async def __aenter__(s):
                return None

            async def __aexit__(s, *a):
                return False
        return _T()

    @property
    def text(self):
        """All plain-text content sent so far, for assertions."""
        return "\n".join(str(a[0]) for a, _ in self.sent if a)


def make_cog():
    """Return (cog, tmpdir, old_cwd). Caller must call cleanup(tmpdir, old_cwd)."""
    from museum.cog import MuseumGame
    old = os.getcwd()
    tmp = tempfile.TemporaryDirectory()
    os.chdir(tmp.name)
    bot = MagicMock()
    bot.get_user.return_value = None
    cog = MuseumGame(bot)
    # MuseumGame hard-codes a RELATIVE save path. Background save threads can finish
    # after cleanup() has chdir()ed back (e.g. when one command raises and gather()
    # returns early), which would write into the real museum_saves.json. Pin the
    # storage to an absolute path inside the temp dir so that can never happen.
    from museum.storage import SaveStorage
    cog.save_file = os.path.join(tmp.name, "museum_saves.json")
    cog.storage = SaveStorage(cog.save_file)
    return cog, tmp, old


def cleanup(tmp, old):
    os.chdir(old)
    tmp.cleanup()
