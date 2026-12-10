# Typography

## Approved: four roles, four typefaces (2026-12-10)

YADA's text is set in four roles, each with its own family token, so each can change on its own. Approved by Praveen
(with Harvey and Donna) after an audit of the application's typography and three experiments on the working
application (2026-12-09 and 2026-12-10), and a fourth for Reading (2026-12-10). It is the working foundation, not
an irreversible decision. The programme closed with Stage 3 (hierarchy and readability, 2026-12-10). The brand identity (ADR 0005) and its outlined
wordmark are unchanged.

| Role | Family token | Typeface | Used for |
|---|---|---|---|
| Display | `--font-display` | Jura | application headings, titles and navigation |
| Interface | `--font-interface` (also `--font-sans`) | IBM Plex Sans | controls and general interface text |
| Reading | `--font-reading` | Source Serif 4 | generated answers and rendered Markdown |
| Technical | `--font-mono` | IBM Plex Mono | code, filenames, identifiers, file-type badges |

The tokens are in `app/src/typography.css`, with the semantic styles that use them (below). A component takes a
style; it never names a family or a typeface.

### Display: Jura

Jura is the wordmark's "ada" (ADR 0005), so the application's titles echo the identity.

- **Where:** the welcome heading; the navbar's contextual title, the whole breadcrumb included (page titles and session
  titles); Library section headings and the Ready, Processing and Failed group headings; collection names on cards and
  the collection panel's title, with their counts; the analysis panel's title and section headings; dialog titles;
  the not-found headings; and, in the sidebar, the Library item and session names in Recents.
- **Not:** the Recents group heading, buttons, labels and form controls, document filenames, helper text, questions
  and answers, rendered Markdown and its headings, technical metadata.
- **Sizes:** unchanged, except the navbar's contextual title, raised from 14px to 20px (`text-xl`) at weight 600.
- **Weights:** Jura's strokes are thin, so at 20px and below a title is set one step heavier than it was in the system
  font: 500 became 600 (card names, the navbar title, sidebar items) and 600 became 700 (panel titles, section and
  group headings, dialog titles). The welcome heading (30px, 600) and the 24px section titles (700) keep their weight.
  The sidebar's selected item keeps 600, as the others (its colour and fill mark it).

### Interface: IBM Plex Sans

The body's family, so it reaches everything that is not given another role: buttons and action labels, search, form
labels and selects, helper text, counts and dates, status, sidebar group headings and general text. Sizes, weights
and line heights are unchanged; the interface uses 400, 500 and 600.

### Reading: Source Serif 4

A serif for sustained reading and an editorial character, kept to what is read at length: generated answers
(paragraphs, every heading level, lists, quotations, tables, emphasis and strong text, inline citation markers) and
Markdown documents in the viewer. Inline code and code blocks within them stay Technical. Bold, semibold and italic
are the font's own (its variable upright and italic files cover weights 200–900), never synthesised; its optical size
follows the font size. Its scale and the answer's width are Stage 3's (below).

Questions are not Reading: the question bubble and the composer's question box are Interface (IBM Plex Sans), so a
question and its answer read as two voices. What surrounds an answer (Analysis details, status messages, the
composer's labels) stays Interface. PDF and DOCX documents keep their own typography.

### Technical: IBM Plex Mono

One token, `--font-mono`, for everything technical (the experimental `--font-technical` was folded into it):

- document filenames wherever they appear: Library lists, collection card previews, the collection panel, the document
  viewer's header, the analysis panel's Sources and Documents presented, the upload field;
- model identifiers: the composer's model selects, the analysis panel's models, providers and revisions;
- tool names in the analysis panel's Activity (only the name, never the sentence around it);
- file-type badges, code blocks and inline code.

Only the identifier is set in monospace, never the prose around it ("Used `search_text`.", "revision `17ba…`"). Where
an identifier sits inside a sentence the API writes, the API gives it apart (an activity step's `tool` or `model`), and
the app sets that string where it occurs in the sentence; it does not depend on the sentence's wording. Filenames are
regular weight; the badge keeps its 600; code takes the weight and style of the text around it.

## Semantic styles and central ownership (Stage 1, 2026-12-10)

`app/src/typography.css` is the single source of truth for the app's typography: the family tokens, the font files
and the semantic styles. Components declare what their text is with one style (`type-*`, a Tailwind v4 custom
utility, so it takes variants like any class) and, where it sits inside other text, an inline modifier. They never
set a family, size, weight, style, line height, letter spacing, case or numeric feature; layout, colour and text flow
(truncation, wrapping, balance, alignment, decoration, list markers) stay with them. Markdown's typography (its
headings, table headers, code and image placeholders) is part of `type-reading`, so answers and Markdown documents
share it. The body's text is `type-body`.

The catalogue keeps the values the app had before they were gathered (the audit,
[`typography-audit.md`](typography-audit.md)); Stage 2 merges what differs by accident. Sizes are Tailwind's scale (12/16, 14/20, 16/24, 18/28, 20/28, 24/32,
30/36), plus `--text-2xs` (9/9).

| Style | Family | Size / line height | Weight | Other | For |
|---|---|---|---|---|---|
| `type-hero` | Display | 30 / 36 | 600 | | the welcome heading |
| `type-title-lg` | Display | 24 / 32 | 700 | | page and Library section titles, not-found headings |
| `type-title-nav` | Display | 20 / 28 | 600 | | the navbar's title and breadcrumb |
| `type-title` | Display | 16 / 24 | 700 | | panel titles (but a collection's) and sections, the Library's groups; dialog and sheet titles |
| `type-entity-name` | Display | 16 / 24 | 600 | | a collection's name heading its card or panel, and the field that names or renames it |
| `type-entity-name-sm` | Display | 14 / 20 | 600 | | a name in a list or beside a title: sessions in Recents, collections in the Manage collections popover, the session's collection in the navbar |
| `type-entity-field` | Display | 16 / 24; 14 / 20 from md | 600 | | the field that renames a session (16px on phones, so iOS does not zoom) |
| `type-nav-item` | Display | 14 / 20 | 600 | | the sidebar's Library item |
| `type-lead` | Interface | 18 / 28 | 500 | | a lead sentence (New session's and the Library's guidance), the drop zone's title |
| `type-body` | Interface | 16 / 24 | 400 | | default text (the body), questions, descriptions |
| `type-ui` | Interface | 14 / 20 | 400 | | panels, menus, pickers, descriptions, labels, notes; every status and feedback line (errors, loading, a session's status, a field's feedback, empty states) |
| `type-ui-strong` | Interface | 14 / 20 | 500 | | buttons, action status, panel sub-headings |
| `type-meta` | Interface | 12 / 16 | 400 | | dates, a field's counter, helper text, tooltips; status and errors in compact places (a card, a sidebar row, a list row's details) |
| `type-meta-strong` | Interface | 12 / 16 | 500 | | the sidebar's group labels, a row's actions |
| `type-field` | Interface | 16 / 24 | 400 | its file button 14/20 at 500 | general text fields: search, the question being asked, upload, page number (16px everywhere: the question typed reads as it is shown, and iOS never zooms) |
| `type-reading` | Reading | 16 / 26 | 400 | Markdown within it: h1 22/30·700, h2 20/28·600, h3 18/26·600, h4 16/24·600, h5 16/24·500, h6 16/24·500 italic; tables 14/22·400 (headers 600); code and pre Technical 14/22 | answers, Markdown documents |
| `type-technical` | Technical | 14 / 20 | 400 | | filenames in lists and previews, model selects |
| `type-stamp` | Technical | 9 / 9 | 600 | letter spacing 0.05em | file-type badges |

Every style also sets `font-style: normal` and, but for `type-stamp`, `letter-spacing: normal`.

**Inline modifiers** change one property of the text they sit in and inherit the rest, by design:

| Modifier | Sets | For |
|---|---|---|
| `type-identifier` | the Technical family | a model, tool, revision or filename inside other text, at that text's size and weight |
| `type-count` | weight 400, tabular figures | a count beside a title, in the title's family and size |
| `type-numeric` | tabular figures | numbers that are compared or aligned: counts, dates and times, durations, page numbers, tokens |

Two adjustments to the audit's proposal keep Stage 1 exact: the meta styles do not include tabular figures (they are
added with `type-numeric` where they were), and `type-count` sets the weight only.

### Entity consistency (Stage 2A, 2026-12-10)

- **Collection names are Jura everywhere:** cards and the collection panel's title at 16/600 (one weight for the name
  heading its surface; the panel's title was 700), the Manage collections popover and the session's collection in the
  navbar at 14/600, and the fields that create or rename a collection in the name's own style. In the popover a
  collection's document count sits beside its name, as in the cards: "All docs (13)". An instruction in a name's
  field (its placeholder) is Interface. A collection's count is described to assistive technology in words ("All docs,
  13 documents"); the bare "(13)" is hidden from it.
- **Session names are Jura everywhere:** 20/600 in the navbar, 14/600 in Recents, and the rename field in Recents'
  style (16px on phones). `Input` takes its typography as a semantic style (`typography`), `type-field` by default.
- **Filenames are IBM Plex Mono** wherever they are text of their own: lists, previews, the collection panel, the
  viewer's header, the upload field, Sources and Documents presented. Where a filename is inside a sentence the API
  writes (an activity step: "Read page 3 of act.pdf."), or inside a message the app builds or a native dialog, it
  stays in the sentence's face (see the audit).

### Interface consistency (Stage 2B, 2026-12-10)

- **Fields:** one general treatment, `type-field`, Interface 16/24 on every screen: search, the composer's question
  (now the size of the question as shown in its bubble), the upload field and the PDF page number. Fields that edit
  a name keep the name's style. Placeholders are Interface.
- **Status and feedback** take `type-ui` wherever they are, set on the element itself, never inherited from a
  container: errors, "Loading…", a session's status ("It was stopped on request."), a field's feedback, empty
  states, the viewer's messages. Compact places (a collection card, a sidebar row, a list row's details) take
  `type-meta`. New session's guidance is a lead (`type-lead`) in both its states, its explanation `type-ui`.
- **Numbers that are compared or aligned** are tabular: counts beside titles, collection counts, dates and times,
  durations, page numbers, token, model-call and tool-call counts (the analysis panel's overview, runs, activity,
  sources and documents presented), a field's character counter.
- **Upload errors** set each filename apart as an identifier; the app has the name on its own, so nothing is parsed.

### Temporary styles merged (Stage 2C, 2026-12-10)

- **Dialog and sheet titles are `type-title`** (Jura 16/24 at 700): the dialog's was Jura 18 at line height 1 (no
  dialog shows its title today), the sheet's Interface 16/24 at 600 (read by screen readers only).
- **The drop zone's title is a lead** (`type-lead`, Interface 18/28 at 500); it was 16/24 at 500.
- **`FileIcon` is removed**, unused since the Library's redesign, with its stamp style. The file-type badge
  (`type-stamp`) is the one stamp for a file's type.
- The catalogue has no temporary styles left: `type-title-dialog`, `type-title-sheet`, `type-body-strong` and
  `type-stamp-interface` are gone.

### Hierarchy and readability (Stage 3, 2026-12-10)

- **Reading's scale** (Source Serif 4), for answers and Markdown documents alike:

  | Element | Size / line height | Weight |
  |---|---|---|
  | Body (paragraphs, lists, quotations) | 16 / 26 | 400 |
  | h1 | 22 / 30 | 700 |
  | h2 | 20 / 28 | 600 |
  | h3 | 18 / 26 | 600 |
  | h4 | 16 / 24 | 600 |
  | h5 | 16 / 24 | 500 |
  | h6 | 16 / 24 | 500 italic |
  | Table content | 14 / 22 | 400 (header cells 600) |
  | Code, inline and in blocks (IBM Plex Mono) | 14 / 22 | 400 |

  Markdown's headings now stay below the page's own titles (h1 was 30/36, as large as the welcome heading). The
  Display, Interface and Technical styles are unchanged; the audit's proposed scale was not adopted wholesale.
- **The answer's width** (`TurnView`): from `md`, at most 80% of the conversation's width, left-aligned, while no
  analysis details show; all of it while they do; all of it on a phone. Tables and code blocks keep within the answer
  and scroll horizontally. The question bubble, its alignment and the full-width composer are unchanged. Markdown
  documents in the viewer are not limited.
- **Citation ranges stay on one line:** in an answer, each range of keys ("S1–S4", "S3-5", with a hyphen or an en or
  em dash) is kept unbroken (`MarkdownContent`'s `keepTogether`, given the pattern by `TurnView`); a group ("[S5,
  S9]") wraps naturally after its comma. Only the rendering changes: the model's text is shown as written, and code
  is left alone.
- **Decided against:** no curly-quote transformation (models' straight quotes are shown as written) and no change to
  the model's instructions. Jura's punctuation is accepted as it is: at 14–16px its "!!" sits tight and comes close
  to "ll", at 20px it reads clearly.

### Enforcement

`app/scripts/check-typography.mjs`, run by the app's `lint` script (so by `make app-check`), with its own tests
(`check-typography.test.mjs`). It fails on, in any non-test source file under `app/src`:

- a Tailwind typography utility in any string (class lists, `cn()` and `cva()` arguments, template literals): size,
  weight, family, line height, letter spacing, style, case and numeric features, with or without variants
  (`md:text-sm`, `data-[active=true]:font-medium`, `!font-bold`) and in arbitrary forms (`text-[15px]`, `text-sm/6`,
  `leading-[1.3]`, `font-[550]`, `[font-feature-settings:"tnum"]`);
- a typography property in an inline style (`fontSize`, `lineHeight`, …);
- in any stylesheet but `typography.css`, a typography declaration, an `@font-face` or a typography utility applied.

It allows colour (`text-muted-foreground`, `text-[#…]`), alignment, text flow, decoration, list markers and the
`type-*` styles. An exception is a comment `typography-exception: <reason>` on the line or the one above; the check
lists every exception it accepts. There are none today.

### Outside the system

- **Native UI** (`window.confirm`, a select's open list, the file picker, validation messages) is drawn by the system.
- **PDF and DOCX documents** keep their own typography: pdf.js draws pages to canvases with its own text layer
  (`pdf_viewer.css`, imported as is), and docx-preview applies the document's styles. A DOCX does not inherit the
  app's faces (verified 2026-12-10): docx-preview sets the font the document names (`Calibri` in a test document) on
  its text, and where that font is not installed the browser falls back to its default, a serif, not to Plex Sans.
- **The wordmark and the γ** are outlined SVG.

## Fonts, loading and licences

Every face is self-hosted in `app/src/assets/fonts/`, built into the app as hashed local files: no request leaves the
app, and it works offline. No runtime dependency was added (fontTools was used once, as a temporary tool, to compress
the fonts to WOFF2).

| Face | Files | Source (google/fonts) |
|---|---|---|
| Jura | `Jura-Variable.woff2` (weights 300–700), 79 KB | `ofl/jura`, commit `4e4afd57a6` |
| IBM Plex Sans | `IBMPlexSans-Variable.woff2` (weights 100–700, widths 75–100), 230 KB | `ofl/ibmplexsans`, commit `0b58fb3700` |
| IBM Plex Mono | six static styles (400, 400 italic, 500, 600, 700, 700 italic), about 40 KB each | `ofl/ibmplexmono`, commit `431022a4ee` |
| Source Serif 4 | `SourceSerif4-Variable.woff2` and `SourceSerif4-Italic-Variable.woff2` (weights 200–900, optical sizes 8–60), 428 and 346 KB | `ofl/sourceserif4`, commit `b1748ccf96` |

- **Licences:** all four are under the SIL Open Font License 1.1; each folder holds its `OFL.txt` and a `README.md`
  with its source, upstream commit and checksums.
- **Unmodified:** the fonts are only compressed, never subset, instanced or renamed. IBM Plex keeps the Reserved Font
  Name "Plex", which a modified font may not use, so Plex Sans ships whole rather than reduced to the weights in use.
- **Loading:** `font-display: swap`, so text shows at once in a fallback, then in its face. Each face has a local
  fallback sized to its metrics (`size-adjust`, `ascent-override`, `descent-override`): Arial for Jura and Plex Sans,
  Georgia for Source Serif 4, Courier New for Plex Mono (the same 0.6em advance). Where the fallback is missing, the
  system stack follows. Static styles, and Source Serif 4's italic, are fetched only when the page uses them.

## Observations

- Jura is about 10% wider than the system font at heading sizes, and Plex Mono wider than proportional text, so long
  titles, session names and filenames truncate a little sooner (the full text stays in their tooltip). The navbar's
  session title on a phone is where it shows most.
- An open native select lists its options in the system's own menu font.
- At 14–16px, Jura's "!!" reads close to "ll" (accepted, Stage 3).
- Models write straight quotes, which read as typewriter marks in the serif (kept as written, Stage 3).
- At 16px, h4 (600) and h5 (500) differ by weight alone; the space above them does the rest.

## The audit (2026-12-09), in brief

Before: one sans family (`system-ui`) and one monospace (`ui-monospace`), no web fonts, Tailwind's type scale with one
extra step (`--text-2xs`), and typography written into each component. The audit found page titles in four different
treatments, Markdown headings in answers larger than any page title, bold and semibold both used for titles, headings
at the same level in two sizes, a question typed at 14px and shown at 16px, and no reading width. A semantic type scale
(display, interface, reading and technical steps, with weights 400, 500 and 600) was proposed. It was not adopted
wholesale: the visual experiments' decisions took precedence, and Stage 3 revised Reading's scale only.
