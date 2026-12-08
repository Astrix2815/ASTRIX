"""Load museum modules by file path so tests don't need discord.py installed."""
import importlib.util
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name: str):
  if "aiohttp" not in sys.modules:
    try:
      import aiohttp  # noqa: F401
    except ImportError:
      sys.modules["aiohttp"] = types.ModuleType("aiohttp")
  path = os.path.join(ROOT, "museum", f"{name}.py")
  spec = importlib.util.spec_from_file_location(f"_museum_{name}", path)
  mod = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(mod)
  return mod
