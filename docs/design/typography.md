# Typography

## Approved: four roles, four typefaces (2026-12-10)

YADA's text is set in four roles, each with its own family token, so each can change on its own. Approved by Praveen
(with Harvey and Donna) after an audit of the application's typography and three experiments on the working
application (2026-12-09 and 2026-12-10), and a fourth for Reading (2026-12-10). It is the working foundation, not
an irreversible decision; the type scale itself is not yet revised. The brand identity (ADR 0005) and its outlined
wordmark are unchanged.

| Role | Token (utility) | Typeface | Used for |
|---|---|---|---|
| Display | `--font-display` (`font-display`) | Jura | application headings, titles and navigation |
| Interface | `--font-interface` (`font-interface`; `font-sans`, the body's) | IBM Plex Sans | controls and general interface text |
| Reading | `--font-reading` (`font-reading`) | Source Serif 4 | generated answers and rendered Markdown |
| Technical | `--font-mono` (`font-mono`) | IBM Plex Mono | code, filenames, identifiers, file-type badges |

The tokens are in `app/src/index.css`. A component takes a role through its utility; it never names a typeface.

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
follows the font size. Sizes, weights, line heights and Markdown's hierarchy are unchanged.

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
- At 16px, Jura's "!!" reads close to "ll".
- Answers run about 170 characters a line on a wide screen with the panels closed (about 75 with the analysis panel
  open); the serif makes the long measure more noticeable. The reading width is still open.
- Models write straight quotes, which read as typewriter marks in the serif; a citation range ("[S1–S4]") can break
  after its dash; Markdown's h5 matches strong body text and h6 differs only in colour. All for the hierarchy and
  readability round.

## The audit (2026-12-09), in brief

Before: one sans family (`system-ui`) and one monospace (`ui-monospace`), no web fonts, Tailwind's type scale with one
extra step (`--text-2xs`), and typography written into each component. The audit found page titles in four different
treatments, Markdown headings in answers larger than any page title, bold and semibold both used for titles, headings
at the same level in two sizes, a question typed at 14px and shown at 16px, and no reading width. A semantic type scale
(display, interface, reading and technical steps, with weights 400, 500 and 600) was proposed; it is not introduced
yet: sizes are unchanged so far.
