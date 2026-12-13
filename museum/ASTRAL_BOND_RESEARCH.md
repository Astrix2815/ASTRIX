# ASTRAL RESONANCE — Multiverse Bond Research

**Research revision:** 2026-12-09  
**Roster reference:** 386 indexed characters across HSR, Genshin Impact, Wuthering Waves, Zenless Zone Zero and Arknights: Endfield.  
**Curated cross-game catalog:** 39 Bonds (about 10.1% of the indexed roster).

## Design decision

ASTRIX Bonds are not restricted to characters from the same game, universe, faction or canon storyline. A Bond may be based on:

1. **Combat language:** shields, summons, follow-up actions, DoT, debuffs, break windows, reactions or coordinated attacks.
2. **Role and profession:** commanders, healers, researchers, performers, merchants, law enforcers or travellers.
3. **Character motif:** memory, dragons, strings, machinery, music, fire, stagecraft or protection.
4. **Playful parallels:** tiny demolition experts, serial procrastinators, suspicious merchants, smooth-talking hustlers or over-the-top action heroes.

The catalog intentionally mixes serious and humorous pairings. Humorous Bonds are marked `playful` in data and shown as such in the character synergy lookup.

## Research model

The HSR Currency Wars system is a useful design precedent because it allows more than one kind of Bond: faction identity, specific character combinations and shared combat schools. HoYoverse's Version 3.7 announcement describes Bond activations for characters sharing combat types or factions. ASTRIX adopts the flexible tagging principle, not HSR's game-specific numbers or effects.

For lore-aware relationship research, Star Rail Ties is a useful unofficial index because it separates direct relationships, voice-line mentions, shared groups and story interactions. ASTRIX uses those categories as research prompts, not as proof that characters from different franchises know one another.

## ASTRIX implementation rules

- **39 curated Bonds:** the first catalog target is approximately one Bond per ten indexed characters. The existing seven were retained and 32 new cross-game entries were added.
- **Cross-franchise by design:** every curated catalog entry is validated against the canonical roster and joins two different supported games.
- **No invented canon:** all new cross-universe pairings are labelled as ASTRIX-original Museum discoveries. They do not claim that the characters met in their source stories.
- **Collection + archaeology reward:** curated cross-game Bonds retain their visual identity and grant small Museum perks when both members are on the active team. Perks cover Rare+ discovery luck, Coin yield, Geode discovery chance, bonus Fragment chance and Museum Synergy.
- **Independent caps:** cross-game Bond perks are capped separately at +10% Coin yield, +12% Luck, +10% Geode chance, +10% bonus Fragment chance and +0.10 Museum Synergy. These are ASTRIX balance values, not copied source-game stats.
- **No combat yet:** no Bond grants ATK, DEF, HP, Crit, damage, speed or other combat effects. A future combat layer can be added without changing the current archaeology reward pipeline.
- **Gameplay synergies stay separate:** the source-backed `PAIR_SYNERGIES` table remains distinct from cross-universe Bonds. It continues to apply its own small ASTRIX Museum bonuses with independent caps.
- **Dynamic discoveries:** compatible shared mechanics may still reveal additional collection-only Bonds for curated character profiles. These are labelled as discovered and remain separate from the 39-entry fixed catalog.
- **Future game support:** add a game's canonical roster first, then add explicitly reviewed Bond entries using its normalized character names and game code. The matching logic does not assume a fixed list of franchises.
- **Alias compatibility:** legacy shorthand names are normalized to canonical roster identities so existing saved teams and command inputs keep activating the same Bonds.

## Bond catalog themes

The 32 new entries cover:
- **Serious:** guardians, commanders, dragon-linked warriors, swordmasters, memory keepers, researchers, healers, law enforcers, travellers and performers.
- **Playful:** tiny demolition committee, off-duty club, procurement duel, receipts and debt, suspicious prescriptions, scammers anonymous, cybernetic cowpokes and comic-hero union.
- **New franchise coverage:** Arknights: Endfield joins the cross-game catalog through Heatwave Duo and Garden of Recovery.

## Validation

Automated tests verify:
- The fixed catalog reaches at least 10% of the 386-character roster.
- Every catalog Bond has exactly two members from different games.
- Every member exists in the matching canonical game roster.
- Catalog Bonds never apply combat effects.
- Playful Bonds are marked and visible from `a synergy <character>` lookups.

## Research references

- [HoYoverse — Honkai: Star Rail Version 3.7 announcement](https://www.hoyoverse.com/en-us/news/160640) — official description of Currency Wars and its Bond activation principle.
- [Star Rail Ties](https://ties.catforest.dev/en/starrail) — unofficial, source-linked HSR relationship index using voice lines and story references.
- [HoYoWiki — Factions](https://wiki.hoyolab.com/pc/hsr/entry/967?crawler=Googlebot&lang=) — faction beliefs, alliances and rivalries.
- [Icy Veins — Currency Wars Bonds Guide](https://www.icy-veins.com/honkai-star-rail/currency-wars-bonds) — secondary breakdown of faction, character-specific and school Bond categories.
- [Prydwen — HSR character guides](https://www.prydwen.gg/star-rail/characters), [KeqingMains](https://keqingmains.com/), [Prydwen — Wuthering Waves](https://www.prydwen.gg/wuthering-waves/characters), [Prydwen — Zenless Zone Zero](https://www.prydwen.gg/zenless/characters), [Endfield Hub](https://endfieldhub.org/tools/operator-builds) — role and combat-mechanic reference points for game-specific synergy research.

**Important distinction:** the research references support the design framework and source-game mechanics. The 39 cross-franchise pairings themselves are original ASTRIX creative content, not official/canon relationships.


## Equipped Armament Archaeology Resonance

Equipped armaments now contribute a second, trait-driven reward layer to the
current Museum loop. The existing compatibility/score layer remains intact;
the new layer translates ASTRIX weapon tags into small rewards:

- Debuff, defense-shred, reaction, mastery and precision traits improve Luck
  and Geode discovery.
- Energy, resource, uptime and tempo traits improve Coin yield and bonus
  Fragment discovery.
- Healing, shield, defense and sustain traits improve Geode and Fragment
  discovery.
- Team amplification, support, combo and follow-up traits improve Museum
  Synergy and Coin yield.
- Area, multi-wave, break, finisher and burst traits can grant a capped extra
  expedition find.

These are ASTRIX archaeology rewards, not source-game combat stats. A curated
Signature or ASTRIX Primary Fit receives a modest resonance multiplier and
retains its display Bond/Resonance EXP identity. Compatible alternatives and
F2P choices still receive useful rewards according to their own tags and fit
score. Incompatible or unverified weapons receive no archaeology reward.
Armament rewards have independent team caps and are kept separate from
character abilities, same-game Pair Synergies and cross-game Bonds.


## Expedition reward integration notes

- Armament and Bond Coin/Luck/Museum Synergy budgets are calculated independently and then combined in the team result.
- Geode Chance increases the Geode Stone drop roll; Astral Shards retain their separate excavation chance.
- Bond bonus Fragment chance (up to 10%) and Armament bonus Fragment chance (up to 8%) combine to a maximum 18% team roll.
- Armament and Bond effects remain archaeology/economy rewards only; they do not alter source-game combat stats.
