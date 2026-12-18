---
name: "ASTRAL ARCADE — Design System"
description: "Dark Astral Archive & Discord-native multi-game interactive challenge UI system for ASTRIX."
---

## Overview

ASTRAL ARCADE is a Discord-native multi-game challenge system inside the ASTRIX bot. Its visual identity blends a **Dark Astral Archive / Cosmic Observatory** aesthetic with **real Discord interaction architecture**: every screen separates atmospheric artwork, structured information UI, and authentic Discord components (buttons, select menus, and modals) without fake controls inside images.

## Colors

The palette anchors on deep cosmic obsidian surfaces (`#10111B`, `#191B2B`, `#202238`), illuminated with restrained Astral Violet (`#9B7BFF`) and Observatory Cyan (`#55C8E8`) accents, paired with crisp high-contrast typography (`#F3F1FF` and `#A7A9C2`). Authentic Discord button and embed surfaces are included as dedicated semantic tokens so real Discord controls remain immediately recognizable.

```yaml
colors:
  surface: "#10111B"
  on-surface: "#F3F1FF"
  surface-low: "#191B2B"
  on-surface-low: "#F3F1FF"
  surface-elevated: "#202238"
  on-surface-elevated: "#F3F1FF"
  primary: "#9B7BFF"
  on-primary: "#10111B"
  primary-dim: "#2B254A"
  on-primary-dim: "#E2D9FF"
  secondary: "#55C8E8"
  on-secondary: "#10111B"
  secondary-dim: "#1A3342"
  on-secondary-dim: "#BCEEFF"
  on-muted: "#A7A9C2"
  outline: "#323554"
  outline-subtle: "#252842"
  success: "#34D399"
  on-success: "#0B1F17"
  warning: "#FBBF24"
  on-warning: "#1F1605"
  error: "#F87171"
  on-error: "#260B0B"
  discord-canvas: "#1E1F22"
  discord-message: "#313338"
  on-discord-message: "#F2F3F5"
  discord-embed: "#2B2D31"
  on-discord-embed: "#DBDEE1"
  discord-primary: "#5865F2"
  on-discord-primary: "#FFFFFF"
  discord-secondary: "#4E5058"
  on-discord-secondary: "#FFFFFF"
  discord-success: "#248046"
  on-discord-success: "#FFFFFF"
  discord-danger: "#DA373C"
  on-discord-danger: "#FFFFFF"
```

## Typography

**Space Grotesk** provides geometric precision for display and section headings, **Plus Jakarta Sans** delivers high legibility across English, Vietnamese, Japanese, Simplified Chinese, Hindi, and Korean fallbacks, and **JetBrains Mono** renders tabular telemetry, encounter counters, cipher glyphs, and Discord command annotations.

```yaml
typography:
  display-lg:
    fontFamily: "Space Grotesk"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Space Grotesk"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Space Grotesk"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Space Grotesk"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-sm:
    fontFamily: "Space Grotesk"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  mono-xs:
    fontFamily: "JetBrains Mono"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.3px
```

## Layout & Spacing

PC Mode uses a landscape-first `1200x770` banner artboard inside a `1440px` Discord desktop message & interaction mapping frame, prioritizing side-by-side artwork and telemetry panels. Phone Mode uses a compact single-column `460px` portrait layout with large readable type, tab/card breakdowns, and zero horizontal squeezing.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 20px
```

## Elevation & Depth

Hierarchy is conveyed through stepped dark cosmic tonal layers (`surface` -> `surface-low` -> `surface-elevated`) and crisp 1px `outline` / `outline-subtle` borders rather than heavy drop shadows or excessive neon glow.

## Shapes

Panels and banner cards use structured `12px` (`md`) and `16px` (`lg`) corners; Discord-native buttons and select menus use `4px` (`sm`) to `8px` (`DEFAULT`) corners matching real Discord client geometry.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

State transitions are crisp and restrained (`120ms` ease-out for component state changes; `200ms` for tab or panel swaps). No looping decorative animations.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

Concise, tactical, observatory-archive tone. Never use fake buttons inside banner artwork. Every interactive control must be a real Discord component (Button, String Select, or Modal) with a clear purpose, availability condition, and state transition.

## Discord-native interaction contract

The HTML artboards in this folder are visual specifications. They are not web
pages embedded in Discord, and their illustrated controls are not live. The
runtime must never draw button, select, or modal controls into the banner image.

- The banner is an information/artwork layer only: title, mission context,
  encounter data, state, progress and concise telemetry.
- Real actions are rendered separately as Discord-native buttons, string
  selects and modals. Each visible control must invoke a real callback and
  change or inspect game state.
- Never repeat a control as decorative text in the banner. Never show an action
  that is unavailable in the current game state.
- Prefer contextual controls over large generic button grids. Disabled
  controls are reserved for genuine progression gates; irrelevant actions
  should be omitted.
- Discord Action Rows may contain at most five buttons, or one select menu.
  Keep every row within that limit and stay below Discord's 40-component
  message limit.
- PC and Phone Mode use the same game rules and server-side validation.
  Phone Mode reduces the visible action set and uses modals/selects for input;
  it must not remove a viable solution path.

### Runtime action mapping

| Game | Action | Required state transition |
|---|---|---|
| Astral Paradox | Timeline | Reveal the temporal record without submitting |
| Astral Paradox | Inspect | Reveal the selected record |
| Astral Paradox | Pin Fact | Toggle one of two evidence slots |
| Astral Paradox | Compare | Validate the pinned pair; PC then unlocks Submit, Phone submits a verified pair |
| Fracture Protocol | Rotate / Connect / Isolate | Edit the selected crystal network and invalidate the prior simulation |
| Fracture Protocol | Undo | Restore the previous network snapshot |
| Fracture Protocol | Stabilize / Simulate / Execute | Verify configuration, run the simulation, then submit; Phone uses a compact simulation-to-submit path |
| Astral Cipher | Key Lab | Accept a candidate repeating key through a modal |
| Astral Cipher | Frequency / Pattern / Transform / Compare | Analyze or reverse the layered signal |
| Astral Cipher | Validate / Submit | Verify the checksum before exact-answer submission |
| Astral Raid | Scout / Target | Inspect the telegraph or mark the exposed core |
| Astral Raid | Attack / Defend / Skill / Interrupt | Select the tactical response to the current Warden intent |
| Astral Raid | Coordinate | Prepare a one-use bonus for the next strike |
| Astral Raid | Confirm Turn | Resolve exactly one turn and advance the encounter |

## Question-generation quality contract

Every generated encounter must be validated before it is shown to a player. A valid puzzle is not automatically a good puzzle: generators must also enforce a unique intended answer, meaningful evidence, a coherent explanation, a clear submission schema, and a difficulty profile that is more than a larger number of rows.

### Difficulty dimensions

- **Initiate:** teach the core mechanic with a short, direct inference and explicit input format.
- **Adept:** add distractors, boundary cases, or a second inference step without hiding the rules.
- **Expert:** combine multiple evidence sources, require transitive reasoning or multi-stage verification, and make shallow shortcuts fail.
- **Master:** introduce branching dependencies, competing hypotheses, and interacting constraints.
- **Nightmare:** require longer proof chains, cross-checks, and careful resource or state planning.
- **Impossible:** require a complete, independently verifiable proof object; every required field is validated against generated ground truth. The challenge must remain unambiguous and solvable.

Difficulty must be measured through solver effort and dependency depth, not just prompt length, event count, larger numbers, or arbitrary word limits. Each generator should expose metadata for its variant, solution, evidence, validation rules, and complexity features so tests can verify the intended challenge.

### Current question families

- **Astral Paradox:** branching causal graphs. The player identifies the only reversed claim and proves the opposite direction with a continuous directed path. Unrelated events do not need a total order; the event index and all verified records must be visible.
- **Geode Fracture Protocol:** dual-limit energy auditing across the global reactor limit and each link's local BUS CAP. A load equal to either limit is safe; only a strictly greater load is a violation. The full generated link table (every link's LOAD and BUS CAP) is mandatory prompt evidence and must be visible in both PC and Phone banners before the player opens a select menu or submits. Inspect panels and select menus are supplementary controls, never the only place where puzzle evidence exists. The written diagnosis cites the overload's exact load, global limit and local bus cap; Impossible additionally validates the complete alphabetical AUDIT certificate and unique overload letter.
- **Astral Cipher:** layered reversible encryption with varied positive or negative Caesar shifts. The displayed transform order and key alignment rules must always match the server-side decoder.
- **Astral Raid:** tactical intent sequences and doctrine variants. The Impossible protocol is encoded and must be decoded before selecting the action plan. Action names remain stable machine tokens while surrounding instructions are localized.

### Question-type taxonomy

The eight types are cognitive formats, not eight separate Discord games. The live Arcade currently has four engines; each encounter declares one primary type and its supporting skills. The Rules control displays the same Type / How to play guide in all six supported locales.

| Type | How to play | Current ASTRAL mapping |
|---|---|---|
| Open-ended | Enter the answer manually and include the requested evidence; no answer choices are shown. | Written proofs and Impossible certificates in Paradox, Fracture and Cipher |
| Logical reasoning | Combine multiple clues and follow each valid implication to reach the conclusion. | Paradox causal graph |
| Scenario analysis | Evaluate the situation, choose a viable response and justify it with the given facts. | Fracture diagnosis and Raid incident decisions |
| Mathematics | Show the calculation or pattern that connects the supplied values to the result. | Fracture capacity thresholds and Cipher modular transforms |
| Cryptography | Identify the cipher layers, derive the key and reverse each transformation in order. | Astral Cipher |
| Investigation | Inspect the case-file evidence and identify the claim that verified records contradict. | Astral Paradox |
| Strategy | Plan the full sequence of turns, balancing actions, timing and limited resources. | Astral Raid |
| Constraint challenge | Find a valid solution while respecting every stated limit, step count and resource budget. | Geode Fracture Protocol |

A game may carry several supporting tags; do not misrepresent a tag as an independent generator. Each question displays its primary type and a concise solving cue. The Rules button exposes the full eight-row guide so players know what kind of reasoning and answer format is expected.

### Submission and localization rules

- Written prompts must tell players exactly what to submit, in which order, with a concrete format, required evidence, length range, and whether certificate lines count toward the length.
- Certificate lines are parsed as structured evidence and checked exactly against the generated solution; they are never accepted as decorative keywords.
- Japanese and Simplified Chinese use character-count guidance and character-count validation rather than whitespace word counting. Vietnamese, Hindi, Korean and English use their corresponding space-delimited word budgets.
- Localize every explanatory sentence, label, dynamic count, clue, arena description, and instruction. Preserve event IDs, numeric values, cipher text, protocol codes, and certificate keywords as machine-stable tokens.
- PC and Phone receive the same generated puzzle, answer contract, and server-side validation. Layout changes must not change the solution or reduce the evidence required.
- Seeded generation must be reproducible. Question fingerprints must prevent repeats within a run and against saved history.

### Generator regression requirements

Test many deterministic seeds per tier. Verify unique answers, valid graph paths or constraint solutions, exact certificate rejection on tampering, accepted localized input, proof length boundaries, variant diversity, no repeat fingerprints, and monotonically increasing solver complexity where the tier design requires it. A benchmark pass is not a substitute for correctness tests or player-facing clarity checks.

## Results and scoring contract

- Performance Score is a non-economic run score: 1,000 base points per encounter,
  minus 100 per wrong submission and tiered hint penalties.
- Hint penalties: Observation −25, Reasoning −50, Guidance −100.
- AP reward is calculated separately from completed encounters and reward
  eligibility. Hints never reduce AP, and rewards are credited automatically.
- The Results screen must show Performance Score, Hint Penalty, Accuracy,
  Attempts, and AP Reward as separate values. Do not imply per-encounter AP,
  time tracking, ranks, achievements, or item drops unless those systems are
  actually implemented.
- The live result view currently exposes only Practice Again and Back to Hub.
  Do not add decorative or nonfunctional Review/My Records buttons to the
  Results artboard.

The renderer is the Discord-native adaptation of these artboards. Keep its
PC canvas at 1200×770 and Phone canvas at 460×960, with readable text and
state information beside or below the artwork.