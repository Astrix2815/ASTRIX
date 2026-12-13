"""ASTRIX museum package.

Keep package initialization side-effect free. The Discord extension is
`museum.cog`; importing it here causes stale View classes to be captured
before bot.py finishes reloading museum.views.
"""
