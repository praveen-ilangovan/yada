# Colour palettes

## Graphite baseline (2026-12-10)

A neutral charcoal palette, replacing Emerald Noir's pervasive green tint: the identity comes mainly from the
typography ([typography.md](typography.md)), and colour gives a comfortable, understated place to read and investigate.
Its values are the working baseline, approved for further refinement, not a final palette. No accent colour: primary
actions, links and the selected item use primary text.

| Role | Hex | Token | Used by |
|---|---|---|---|
| Main background | `#303030` | `background` | the page |
| Sidebar | `#262626` | `sidebar` | the sidebar |
| Navbar | `#363636` | `navbar` | the navbar: solid, with a soft shadow cast downwards (`shadow-navbar`), no rule |
| Cards and composer | `#3A3A3A` | `card` | collection cards at rest, the composer |
| Selected surface | `#424242` | `muted` | selected and hovered cards, hover fills, code backgrounds |
| Borders | `#484848` | `border` | dividers and the edges of dialogs, popovers and menus (decorative) |
| Control boundary | `#858585` | `input` | fields, the composer, selects: what can be typed in or chosen |
| Primary text | `#E8E6E1` | `foreground`, `primary`, `ring` | text, icons, primary actions and links, the selected item; focus |
| Secondary text | `#B0B0B0` | `muted-foreground` | metadata, counts, dates |
| Placeholder text | `#A3A3A3` | `faint-foreground` | placeholders (the trial's `#909090` was below 4.5:1) |
| User message | `#C8C8C8` | `user-message` | the question bubble |
| User message text | `#202020` | `user-message-foreground`, `primary-foreground` | its text; text on a primary action |
| Overlay | black at 50% | `overlay` | behind dialogs, sheets and the phone's sidebar and panel: it darkens what it covers |
| Sidebar hover | `#303030` | `sidebar-accent` | a hovered sidebar item |
| Sidebar selection | `#424242` | `sidebar-selected` | the selected sidebar item (hover keeps it) |

- **Contrast** (WCAG, measured 2026-12-10): primary text 8.1–12.1:1 on every surface; secondary text 4.6–7.0:1;
  placeholders 4.5:1 on the composer, 5.2:1 on the main ground; the question's text 9.7:1 on its bubble; control
  boundaries 3.1–4.1:1 against every ground (decorative borders stay at 1.1–1.4:1); sidebar hover 1.15:1 and
  selection 1.51:1 against the sidebar.
- **Focus:** the ring is primary text: 8.1–12.1:1 at full strength, 3.3–4.2:1 where a component draws it at half
  strength; the default outline is full strength (it was half). Every interactive component was checked by keyboard
  on the Library, collections, a session with its analysis panel, and the viewer.
- **Selected answer:** 60% of the selected surface, so its code blocks stay distinct.
- **Functional colours, outside the palette** (2026-12-10): evidence marked on a document's own page (a PDF, printed
  dark on light) is a pale yellow wash (`evidence`, `#FDE68A`, multiplied onto the page, so text keeps its printed
  darkness) with a 1px amber outline (`evidence-outline`, `#D97706`). They mean "this is the cited evidence", on the
  document's colours, not the app's: a palette change does not touch them.
- **Emerald Noir stays available for comparison:** `document.documentElement.dataset.palette = 'emerald-noir'` maps its
  values onto today's roles (as closely as the components allow); `main` at `0a02ddb` has it exactly.

## Approved: Emerald Noir (2026-12-05), superseded by Graphite

YADA's initial dark palette, approved by Praveen (with Harvey and Donna) at the start of the visual enhancement phase,
after three experiments on the working application. It is the working visual foundation, not an irreversible
decision: individual colours may be revisited as the components are refined. It replaces the provisional monochrome
token values of ADR 0007; the brand identity (ADR 0005) is unchanged.

| Role | Hex | Token | Used by |
|---|---|---|---|
| Main background | `#092328` | `background` | the page and the topbar |
| Sidebar background | `#273338` | `sidebar` | the sidebar |
| Card surface | `#12544F` | `card` | collection and document cards |
| Primary foreground | `#DCD7C9` | `foreground` | the wordmark, headings, primary text and icons |
| Secondary foreground | `#9CB080` | `muted-foreground` | metadata, counts and dates |
| Accent | `#8BBB92` | `primary`, `ring`, `sidebar-primary` | selected navigation, primary actions and links, focus rings |

- **Derived colours** are mixed from the foreground and the background, as before: borders, dividers and inputs
  (20% foreground), hover and selection fills and the evidence highlight's fill (`muted`, 6%), the overlay behind
  sheets and dialogs (20%) and the shadow (5%).
- **Selected navigation:** the sidebar's selected item takes the accent (`sidebar-primary`); hovering keeps the derived
  fill (`sidebar-accent`).
- **One theme, dark** (`color-scheme: dark`, so native controls and scrollbars are dark too). Semantic status colours
  are not defined yet.

### The experiments (2026-12-05)

The same role mappings and derived colours in each; only the six values differed.

| Role | 01 Forest & Parchment | 02 Emerald Noir (approved) | 03 Olive Archive |
|---|---|---|---|
| Main background | `#181C14` | `#092328` | `#1B211A` |
| Sidebar background | `#1B211A` | `#273338` | `#181C14` |
| Card surface | `#2C3930` | `#12544F` | `#3C3D37` |
| Primary foreground | `#ECDFCC` | `#DCD7C9` | `#EBD5AB` |
| Secondary foreground | `#9CB080` | `#9CB080` | `#9CB080` |
| Accent | `#8BAE66` | `#8BBB92` | `#8BAE66` |

## Exploration (2026-12-01)

Six candidate palettes, previewed on the working application before the visual design. No palette was chosen then;
the app stayed monochrome until the layout, components, typography and user journeys were settled.

### The palettes

| | Anchors (darkest → lightest) |
|---|---|
| 01 Petroleum & Terracotta | `#0F3040` `#464858` `#A56F63` `#D99B7F` |
| 02 Midnight & Clay | `#202940` `#4B4038` `#9A8678` `#CAAA98` |
| 03 Emerald & Mint | `#091413` `#285A48` `#408A71` `#B0E4CC` |
| 04 Forest & Parchment | `#1B211A` `#628141` `#8BAE66` `#EBD5AB` |
| 05 Graphite & Ash | `#37353E` `#44444E` `#715A5A` `#D3DAD9` |
| 06 Charcoal & Sand | `#222831` `#393E46` `#948979` `#DFD0B8` |

### How they were previewed

- **Dark grounds.** The palettes were chosen partly for the character of their darker colours, so the darkest
  anchor is the ground and the lightest is the text and the wordmark. The intermediate anchors provide the hover
  surfaces, borders, focus rings and muted text, adjusted per palette for contrast rather than by one formula.
- **Only colour tokens changed** (ADR 0007): the layout, typography and components stayed as they are. Each palette
  was a block of token overrides in a temporary stylesheet, selected by `?palette=0N` in the URL. That mechanism has
  been removed.
- **A scratch library** showed every document state: waiting, analysing (with progress), failed with Retry, and
  ready.

### Token values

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

### Observations

- **The progress bar ignores the tokens.** Chrome does not apply `accent-color` to `<progress>`, so the bar keeps
  its native green and grey under every palette, and under the monochrome baseline too. It needs styling from the
  tokens (or shadcn/ui's Progress) before any palette is adopted.
- **Hover is faint where the second anchor is close to the ground:** 1.2:1 in 05 (`#44444E` on `#37353E`), 1.3:1
  in 01 and 02. 03, 04 and 06 show a clear hover.
- **The hierarchy looked flat** because the interface does not use the muted text token yet: headings, table text
  and statuses are all the lightest anchor. A fair comparison needs the real layout and typography.
- **Light grounds** were considered first (the lightest anchor mixed into white for the ground, the darkest anchor
  for text and primary actions) and set aside: so pale a ground dilutes the palettes' character.
