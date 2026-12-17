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

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Modal** → `@components/modal.html` — `modal-standard`, `modal-alert`, `modal-drawer`
- **Select** → `@components/select.html` — `select-native`, `select-custom`
