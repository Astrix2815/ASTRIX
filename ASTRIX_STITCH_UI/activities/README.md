# Astral Activities — Stitch UI References

These 18 HTML files are static desktop/phone design references for the four solo Activities games. They are not imported by the Discord bot and do not replace the production Discord-native views in `museum/activities.py`.

## Current gameplay values reflected in these references

- Four solo games: Constellation Memory, Astral Cipher, Geode Expedition and Astral Raid.
- One scored run per game per player per day. Practice remains available without AP after the scored run is used.
- Shared daily limit: **400 AP per player** across all four games.
- Base reward: **50 AP per game**. Current difficulty multipliers: Initiate 50% (25 AP), Adept 75% (38 AP), Expert 100% (50 AP), Master 125% (63 AP), Nightmare 150% (75 AP), Impossible 200% (100 AP).
- The six-tier difficulty picker is represented in both desktop and phone references.
- AP figures shown are illustrative UI copy. Production results are governed by server-side daily eligibility and the remaining 400 AP balance.

## Integration note

The HTML files are visual references only. They do not contain working Discord interactions, cannot read player data and are not loaded as web pages at runtime. When changing the live bot UI, port the intended layout into the existing Discord Components/embeds/views and keep unit tests in sync with that implementation.
