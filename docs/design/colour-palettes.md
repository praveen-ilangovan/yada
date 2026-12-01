# Colour palettes (exploration, 2026-12-01)

Six candidate palettes, previewed on the working application before the visual design. No palette was chosen. The
app stays monochrome until the layout, components, typography and user journeys are settled; this is the
reference for when colour is revisited.

## The palettes

| | Anchors (darkest → lightest) |
|---|---|
| 01 Petroleum & Terracotta | `#0F3040` `#464858` `#A56F63` `#D99B7F` |
| 02 Midnight & Clay | `#202940` `#4B4038` `#9A8678` `#CAAA98` |
| 03 Emerald & Mint | `#091413` `#285A48` `#408A71` `#B0E4CC` |
| 04 Forest & Parchment | `#1B211A` `#628141` `#8BAE66` `#EBD5AB` |
| 05 Graphite & Ash | `#37353E` `#44444E` `#715A5A` `#D3DAD9` |
| 06 Charcoal & Sand | `#222831` `#393E46` `#948979` `#DFD0B8` |

## How they were previewed

- **Dark grounds.** The palettes were chosen partly for the character of their darker colours, so the darkest
  anchor is the ground and the lightest is the text and the wordmark. The intermediate anchors provide the hover
  surfaces, borders, focus rings and muted text, adjusted per palette for contrast rather than by one formula.
- **Only colour tokens changed** (ADR 0007): the layout, typography and components stayed as they are. Each palette
  was a block of token overrides in a temporary stylesheet, selected by `?palette=0N` in the URL. That mechanism has
  been removed.
- **A scratch library** showed every document state: waiting, analysing (with progress), failed with Retry, and
  ready.

## Token values

The `secondary` and `muted` surfaces equal `accent`; `input` equals `border`; `destructive` and its foreground
equal `foreground` and `background`.

| Token | 01 | 02 | 03 | 04 | 05 | 06 |
|---|---|---|---|---|---|---|
| `background` | `#0F3040` | `#202940` | `#091413` | `#1B211A` | `#37353E` | `#222831` |
| `foreground` | `#D99B7F` | `#CAAA98` | `#B0E4CC` | `#EBD5AB` | `#D3DAD9` | `#DFD0B8` |
| `wordmark` | `#D99B7F` | `#CAAA98` | `#B0E4CC` | `#EBD5AB` | `#D3DAD9` | `#DFD0B8` |
| `primary` | `#D99B7F` | `#CAAA98` | `#4B937A` | `#8BAE66` | `#D3DAD9` | `#DFD0B8` |
| `primary-foreground` | `#0F3040` | `#202940` | `#091413` | `#1B211A` | `#37353E` | `#222831` |
| `accent` | `#253A4A` | `#423B3A` | `#285A48` | `#465B31` | `#44444E` | `#393E46` |
| `muted-foreground` | `#C98E77` | `#AD9485` | `#4B937A` | `#8BAE66` | `#ACA7A6` | `#A39786` |
| `border` | `#5F5253` | `#575359` | `#22493D` | `#4D603C` | `#6C5758` | `#555451` |
| `ring` | `#B77E6D` | `#9A8678` | `#408A71` | `#8BAE66` | `#9D9493` | `#948979` |

**Contrast:** text on the ground is 5.9:1 (01) to 13.2:1 (03); muted text, text on a hovered button and the primary
button's text are at least 5:1; focus rings are at least 4:1 (they are drawn at 50% opacity).

**Primary actions:** 03 and 04 use their mid accent (emerald, lightened slightly; olive green), which can carry dark
text. The other four use the lightest anchor: their mid accents reach only 1.9–4.3:1 against the darkest anchor
(terracotta 3.3:1, 05's red-grey 1.9:1), below the 4.5:1 that button text needs.

## Observations

- **The progress bar ignores the tokens.** Chrome does not apply `accent-color` to `<progress>`, so the bar keeps
  its native green and grey under every palette, and under the monochrome baseline too. It needs styling from the
  tokens (or shadcn/ui's Progress) before any palette is adopted.
- **Hover is faint where the second anchor is close to the ground:** 1.2:1 in 05 (`#44444E` on `#37353E`), 1.3:1
  in 01 and 02. 03, 04 and 06 show a clear hover.
- **The hierarchy looked flat** because the interface does not use the muted text token yet: headings, table text
  and statuses are all the lightest anchor. A fair comparison needs the real layout and typography.
- **Light grounds** were considered first (the lightest anchor mixed into white for the ground, the darkest anchor
  for text and primary actions) and set aside: so pale a ground dilutes the palettes' character.
