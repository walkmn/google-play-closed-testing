# DESIGN.md — Closed Testing Tracker

Read this whole file before UI work. Every value in `site.css` comes from the tokens below.
Add a missing role here and in `site.css` together.

Updated: 2026-11-28

## Direction

- **Concept:** a station departure board for app releases. Internal testing, closed testing,
  production access and production are departures; your app's status is what the board shows.
- **Scene:** an indie Android developer at their desk in the evening, Play Console in the
  next tab, counting days until the 14-day test ends.
- **Qualities:** legible from across the room, factual, calm under pressure.
- **Avoid:** glowing gradients and halos, rows of identical cards, pill badges and eyebrows.
- **Motion:** mechanical and short, like a split-flap board: values flip into place, nothing
  floats or bounces. Signature: a board status cell flips when its value changes.
- **Signature details:** the release board in the first screen, fed by the visitor's own
  tracker data; the step list with a sliding signal-yellow marker.
- **Effects from the pool:** none.
- **Deal:** 6a771159, material 3/3 departure-board, built rank #2 of 7 (road not taken, #1:
  graphite instrument panel with phosphor-green readouts).

## Code tokens

| Platform | File | Naming |
| --- | --- | --- |
| web | `site.css` (`:root`) | `--c-*` colour, `--s-*` space, `--r-*` radius, `--t-*` type, `--m-*` motion |
| web | `ui-kit.css`, `ui-kit.js` | interaction kit; `--ui-*` mapped in `site.css` |

## Fonts

| Role | Family | Fallback | Weights | Notes |
| --- | --- | --- | --- | --- |
| Display, board, wordmark | Big Shoulders Display | Impact, "Arial Narrow", sans-serif | 700, 800 | Chicago transit signage; tabular figures for board numbers |
| Text, UI | Public Sans | system-ui, sans-serif | 400, 600, 700 | US public-signage grotesk, legible at 14–18 px |
| Code / generated text | ui-monospace stack | Menlo, monospace | 400 | only for `pre.out` and `code` |

Loaded from Google Fonts with `display=swap`. No other families.

## Type scale

| Role | Token | Size | Line height | Weight | Family | Usage |
| --- | --- | --- | --- | --- | --- | --- |
| display | `--t-display` | clamp(2.6rem, 6vw, 4.25rem) | 0.95 | 800 | display | h1, once per page |
| h2 | `--t-h2` | 2rem | 1.05 | 800 | display | section heads |
| board | `--t-board` | 1.375rem | 1.1 | 700 | display | board cells, step names |
| h3 | `--t-h3` | 1.0625rem | 1.35 | 700 | text | sub-heads, guide titles in lists |
| body | `--t-body` | 1rem | 1.6 | 400 | text | text (guides: 1.0625rem) |
| small | `--t-small` | 0.875rem | 1.5 | 400 | text | hints, table cells, captions |

## Color

| Role | Token | Dark (default) | Light | Usage |
| --- | --- | --- | --- | --- |
| canvas | `--c-canvas` | #131312 | #f3f3f0 | page |
| surface | `--c-surface` | #1c1c1a | #ffffff | board rows, panels, fields |
| surface-2 | `--c-surface-2` | #252522 | #e9e9e4 | hover row, stat cells |
| text | `--c-text` | #ece9df | #151514 | text |
| muted | `--c-muted` | #a5a297 | #5a5952 | secondary text |
| line | `--c-line` | #3a3934 | #d6d5cf | hairlines (decorative) |
| field-border | `--c-field` | #6c6a61 | #8d8b84 | input borders (≥ 3:1) |
| signal | `--c-signal` | #f5c431 | #f5c431 | primary button fill, active step, board highlight |
| on-signal | `--c-on-signal` | #131312 | #151514 | text on signal |
| link | `--c-link` | #f5c431 | #7a5600 | links in text |
| danger | `--c-danger` | #ff8a73 | #b3261e | errors, always with words |

Measured contrast: text/canvas 15.3 (dark) and 16.4 (light); muted/surface 6.7 and 7.0;
on-signal/signal 11.4; link/canvas 11.4 (dark) and 6.0 (light); field/surface 3.4 (light)
and ≥ 3 (dark); danger/surface 7.4 and 6.5. Status never relies on colour alone.

## Spacing

Scale (px): 4, 8, 12, 16, 24, 32, 48, 72 → `--s-1` … `--s-8`.
Inside a control ≤ 8, between items 12–16, between groups 24–32, between sections 72.
Content column: 1080 px max, 16 px side gutter on phones, 24 px from 768 px.

## Radius

`--r-1` 3 px (buttons, fields, board cells), `--r-2` 6 px (panels). Nothing is round except
the focus ring's own curve.

## Components

- **Button** `.btn` (signal fill) and `.btn.ghost` (field-border outline), height 44 px,
  `ui-press ui-focus` from the kit.
- **Board** `.board`: a table-like grid of rows; columns track, requirement, status, action.
  Status cells use the display face; they flip when their text changes.
- **Steps** `.steps-nav`: vertical list on ≥ 860 px, horizontal scroll strip below; one
  sliding signal marker shows the current step.
- **Rows** for guides and FAQ: hairline-separated, no cards.

## Motion

| Token | Value | Use |
| --- | --- | --- |
| `--m-flip` | 380ms cubic-bezier(0.3, 0, 0.2, 1) | board status flip |
| `--m-slide` | 320ms var(--ui-spring-snap) | step marker |
| kit | `ui-kit.css` defaults | press, hover, focus, disclosure |

Reduced motion: flips become a crossfade, the marker jumps, presses keep fill and bloom.
