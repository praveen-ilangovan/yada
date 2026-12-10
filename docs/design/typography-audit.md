# Typography audit and semantic system proposal (2026-12-10)

Stage 1 is implemented (2026-12-10; the catalogue as built, with `type-entity-name` and `type-technical` for the
proposed `type-name` and `type-mono`, is in [typography](typography.md)); Stages 2 and 3 are not. The approved typefaces are Jura (Display), IBM Plex Sans (Interface),
Source Serif 4 (Reading) and IBM Plex Mono (Technical) ([typography](typography.md)). This audit asks where the
typography of every piece of text is defined, whether equal things look equal, and how one central file can own it.

Method: a scan of every non-test `.tsx`, `.ts` and `.css` file in `app/src` for typography utilities (with variants
and arbitrary values), inline styles and CSS declarations, then a reading of each component for what it inherits,
its conditional classes, primitives' defaults and variants, native UI and the external renderers.

## 1. Implementation inventory

### What is defined centrally today

`app/src/index.css` holds the four family tokens (`--font-display`, `--font-interface` with `--font-sans` as its
alias, `--font-reading`, `--font-mono`), the extra size step `--text-2xs` (9px, line height 1), the eleven
`@font-face` rules and their fallbacks, and the body's default (`font-interface`, so 16px Plex Sans at weight 400 and
Tailwind's line height of 1.5). Nothing else: every size, weight, line height, letter spacing and feature is written
in a component, as Tailwind utilities over Tailwind's default scale (whose line heights come with each size: 12/16,
14/20, 16/24, 18/28, 20/28, 24/32, 30/36).

- **Families:** 37 `font-display`, `font-mono` and `font-reading` uses in 26 files; everything else inherits
  Interface.
- **Sizes:** `text-sm` 56 times (2 more as `md:text-sm`), `text-xs` 15, `text-2xs` 2, `text-base` 4, `text-lg` 3,
  `text-xl` 3, `text-2xl` 4, `text-3xl` 2. Much text has no size and takes its container's (16px, or 14px inside a `text-sm`
  container).
- **Weights:** `font-medium`, `font-semibold`, `font-bold`, `font-normal` (to undo an inherited weight).
- **Style:** no `italic` utility; italic only from Markdown's `em`.
- **Line height:** one explicit (`leading-none` on the dialog title); all others are Tailwind's per-size defaults.
- **Letter spacing:** one (`tracking-wider` on the file-type badge).
- **Features:** `tabular-nums` in 8 places; Source Serif's optical size is automatic.
- **Responsive:** one pattern, `text-base md:text-sm`, on the `Input` and `Textarea` primitives (16px on phones,
  14px from 768px), and `file:text-sm file:font-medium` on `Input` (unused file-input styling).
- **Inline styles and arbitrary values:** none for typography.
- **State-dependent:** `data-[active=true]:font-medium` on the sidebar's menu button (overridden by the item's own
  weight, so it has no effect); `hover:underline` on links (decoration, not typography).

### Per component

Treatments are written family · size/line height · weight. "inherits" means the element sets nothing and takes its
container's. Interface is Plex Sans.

| Surface | Source (component) | Element | Treatment | Purpose |
|---|---|---|---|---|
| Body | `index.css` (base) | `body` | Interface · 16/24 · 400 | the default for all text |
| Welcome, empty states | `pages/WelcomeView.tsx` | h1 | Jura · 30/36 · 600, balanced | welcome heading |
| | | p | inherits 16/24 · 400, balanced | welcome description |
| | `components/domain/DocumentDropzone.tsx` | p | inherits 16 · 500 | drop zone title |
| | | p | 14/20 | "or browse files" |
| | | p | 12/16 | formats line |
| | `pages/LibraryPage.tsx:363` | p | 18/28 · 500 | New session guidance |
| | `components/domain/CollectionItem.tsx:70` | p | 12/16 | "No documents yet" |
| | `components/composite/CollectionList.tsx:112`, `DocumentList.tsx:81` | p | 14/20 | empty and error lines |
| Navbar, breadcrumbs | `pages/Breadcrumb.tsx` | ol, links, current | Jura · 20/28 · 600 | page title and its trail |
| | `pages/SessionPage.tsx:69` | h1 | Jura · 20/28 · 600, truncated | session title |
| | `pages/SessionPage.tsx:72` | p | 14/20 | the session's collection |
| Left panel | `pages/AppSidebar.tsx:62` | span | Jura · 14/20 · 600 | Library item |
| | `components/ui/sidebar.tsx:424` | group label | 12/16 · 500 | "Recents" |
| | `components/domain/SessionItem.tsx:67` | span | Jura · 14/20 · 600, truncated | session name |
| | `components/ui/sidebar.tsx:493–504` | menu button | 14/20 (12 for `sm`), active 500 | primitive default |
| | `components/ui/sidebar.tsx:605` | menu badge | 12/16 · 500, tabular | primitive (unused) |
| | `components/domain/SessionTitleField.tsx` → `SidebarInput` → `Input` | input | Interface · 16/24, 14/20 from md | renaming a session |
| | `SessionItem.tsx:91`, `AppSidebar.tsx:99`, `SessionTitleField.tsx:88` | p | 12/16 | errors |
| Library, All Collections | `components/composite/LibrarySection.tsx:95` | h2 | Jura · 24/32 · 700 | section title ("Collections (11)") |
| | `components/ui/heading-count.tsx` | span | inherits family and size · 400 | count beside a title |
| | `components/domain/CollectionItem.tsx:44` | div | Jura · 16/24 · 600 | collection name on a card |
| | `CollectionItem.tsx:65` | span | tabular | its count |
| | `CollectionItem.tsx:76–78` | li, span | Plex Mono · 14/20 · 400 | filenames in the preview |
| | `CollectionItem.tsx:83` | p | 12/16 | "and 9 more" |
| | `components/domain/DocumentItem.tsx:66,71` | button, p | Plex Mono · 14/20 · 400 | filename in a list |
| | `DocumentItem.tsx:78` | p | 12/16, tabular | date and status |
| | `DocumentItem.tsx:97–128` | Button `xs` | 12/16 · 500 | row actions (Retry, Delete…) |
| | `pages/LibraryPage.tsx:332`, `components/composite/DocumentGroup.tsx:23` | h3, trigger | Jura · 16/24 · 700 | Ready, Processing, Failed |
| | `pages/CollectionsPage.tsx:53` | p | 14/20, tabular | "11 collections" |
| | `components/ui/file-type-badge.tsx` | span | Plex Mono · 9/9 · 600, tracking 0.05em | PDF, DOCX, MD |
| Collection management | `components/domain/CollectionPicker.tsx` | p, li, span | 14/20; names inherit; 12/16 counts | adding a document to collections |
| | `components/domain/CollectionNameForm.tsx:170` | textarea | Interface · inherits (16/24) · 400 | naming or renaming a collection |
| | `CollectionNameForm.tsx:177` | p | 12/16 | character counter |
| | `components/ui/action-field.tsx:34` | status | 14/20 · 500 | "Saving…", "Uploading…" |
| | `action-field.tsx` `FieldFeedback` | p | inherits its container's size | errors and confirmations |
| Right panel, collection details | `pages/CollectionPanel.tsx:85` | h2 | Jura · 16/24 · 700 | collection name |
| | `CollectionPanel.tsx:89` | span | tabular | its count |
| | `CollectionPanel.tsx:112–172` | p | 14/20 | empty, error and guidance lines |
| New Session workspace | `pages/LibraryPage.tsx` (mode) | as Library, plus the guidance (18/28 · 500) and the welcome | | |
| Conversation, composer | `components/domain/QuestionBubble.tsx` | p | Interface · 16/24 · 400 | the question |
| | `QuestionBubble.tsx:15` | div | 14/20 | a note under it |
| | `components/domain/TurnView.tsx:68` | div | Source Serif 4 · inherits 16/24 | the answer |
| | `TurnView.tsx:72` | p | inherits 16/24 | why a turn paused or stopped |
| | `TurnView.tsx:78` | button | 14/20 | "Analysis details" |
| | `components/composite/Conversation.tsx:54` | p | inherits 16/24 | progress line |
| | `components/domain/QuestionComposer.tsx` → `Textarea` | textarea | Interface · 16/24, 14/20 from md | the question being typed |
| | `QuestionComposer.tsx:93,163` | p | 14/20 | status notes |
| | `QuestionComposer.tsx:194` | label | 14/20 | Analyser, Curator |
| | `QuestionComposer.tsx:200` | select | Plex Mono · 14/20 | model identifiers |
| Answers, Markdown | `components/ui/markdown.tsx` | h1–h6 | 30/36·700, 24/32·700, 20/28·600, 18/28·600, 16/24·600, 16/24·600 | headings |
| | | p, li, blockquote, td | inherits | body |
| | | th | inherits · 600 | table header |
| | | code, pre | Plex Mono · 14/20 | code |
| | | span (citation fallback) | 14/20 | a key that did not resolve |
| | `components/domain/DocumentViewer/MarkdownDocument.tsx:49` | article | Source Serif 4 · inherits | Markdown document |
| Analysis | `components/composite/AnalysisPanel.tsx:47–48` | h2, p | Jura · 16/24 · 700; 14/20 truncated | title, question |
| | `AnalysisPanel.tsx:113` | h3 | Jura · 16/24 · 700 | section headings |
| | `AnalysisPanel.tsx:86`, `AnalysisRuns.tsx:21`, `AnalysisSources.tsx:28,49` | h4 | Interface · 14/20 · 500 | sub-headings |
| | `components/domain/AnalysisOverview.tsx` | dl | 14/20; identifiers Plex Mono | overview |
| | `components/domain/AnalysisRuns.tsx` | dl, spans | 14/20; identifiers Plex Mono | runs |
| | `components/domain/AnalysisActivity.tsx`, `ActivitySection.tsx` | ol, spans | 14/20; times tabular; identifiers Plex Mono | activity |
| | `components/domain/AnalysisSources.tsx`, `PresentedDocuments.tsx` | p, li | 14/20; filenames Plex Mono 400 | sources, documents presented |
| Document viewers | `components/domain/DocumentViewer/DocumentViewer.tsx:58` | h2 | Plex Mono · inherits 16/24 · 400 | filename |
| | `DocumentViewer.tsx:59–61` | p | 14/20 | caption and notes of a source |
| | `ViewerStatus.tsx` | p | inherits 16/24 | "Loading…", errors |
| | `PdfDocument.tsx:180–192` | input, span | 14/20, tabular | page number, "of 128" |
| | `PdfDocument` (pdf.js), `DocxDocument` (docx-preview) | | the document's own | external |
| Dialogs, prompts | `components/ui/dialog.tsx:94,104` | title, description | Jura · 18/18 · 700; 14/20 | no visible use today |
| | `components/ui/sheet.tsx:114,127` | title, description | Interface · inherits · 600; 14/20 | screen-reader titles |
| | `window.confirm` (3 places) | native | the system's | delete confirmations |
| Menus, tooltips | `components/ui/dropdown-menu.tsx:43` | item | 14/20 · 400 | menu actions |
| | `components/ui/tooltip.tsx:42` | content | 12/16, balanced | tooltips |
| | `components/ui/button.tsx` | all variants | 14/20 · 500 (`xs` 12/16) | actions |
| | `components/ui/search-field.tsx` | input | inherits 16/24 | search |
| | `components/ui/file-icon.tsx` | stamp | Interface · 9/9 · 600 | unused component |

## 2. Semantic consistency

Each finding says whether it looks deliberate (a contextual variation worth keeping) or accidental.

1. **Collection names.** On a card Jura 16 at 600, as the panel's title Jura 16 at 700 (accidental: both moved one
   weight step from different starts). As the session's label in the navbar, in the collection picker and in New
   session's guidance, Interface 14 (deliberate where the name is metadata or an option in a control; decide for the
   picker).
2. **Editing does not look like what it edits.** The collection name is shown in Jura 16/700 but renamed in a Plex
   Sans 16/400 field; a session name is shown in Jura 14/600 (Recents) or 20/600 (navbar) but renamed in Plex Sans
   14 on desktop and 16 on phones. Accidental.
3. **Session titles.** Navbar 20/600 and Recents 14/600, both Jura: a deliberate contextual size.
4. **Document filenames.** Plex Mono 14 in every list, preview and the analysis panel, but 16 in the viewer's header
   and the upload field (the header is a title: probably deliberate; the upload field accidental). Filenames written
   inside sentences stay in the sentence's face: the activity ("Read page 3 of act.pdf."), error messages and the
   native delete confirmation. Tool and model names inside sentences are now Plex Mono, so filenames in sentences are
   the one identifier treated differently. Accidental by omission (the API would have to give them apart, as it does
   for tools).
5. **Model identifiers.** Consistent (Plex Mono, at the surrounding size), except the select's open list, which is
   native.
6. **Questions.** Shown at 16 in the bubble, typed at 14 on desktop (16 on phones). Accidental; the audit of
   2026-12-09 noted it.
7. **Text fields** take four sizes: search and collection names 16 everywhere, the composer and session names 16 on
   phones and 14 on desktop, the PDF page number 14. The 16px phone size is deliberate (iOS Safari zooms into fields
   under 16px); the desktop differences are accidental.
8. **Session status messages.** Why a turn paused or stopped is 16 (inherited); the composer's notes ("The last
   analysis did not finish…") and the question's note are 14. Accidental.
9. **Errors** are 12 in the sidebar and session items, 14 in lists and panels, 16 in the viewer and wherever
   `FieldFeedback` sits in a 16px container (drop zone, uploader, collection names): one kind of text, three sizes,
   mostly by inheritance. Accidental.
10. **Empty states and guidance.** "No documents yet" 12 on cards, 14 in lists and panels, New session's guidance
    18/500, the welcome description 16/400. The card's smaller line is deliberate (a compact card); the two lead
    sentences (welcome and guidance) differ by accident.
11. **Counts and dates.** Dates are 12 in lists and 14 in the analysis panel (deliberate: a list's metadata versus a
    panel's facts). Tabular numerals are applied to some numbers (counts in titles, "11 collections", list dates,
    activity times, page numbers) but not others of the same kind (analysis dates, token and tool-call counts,
    pages in sources). Accidental.
12. **Section headings.** Library sections Jura 24/700; groups within them and panel sections Jura 16/700; panel
    sub-headings Plex Sans 14/500. A clear three-level ladder: deliberate.
13. **Titles of the same rank.** The collection panel's and the analysis panel's titles match (Jura 16/700). The
    dialog title (Jura 18, line height 1) and the sheet title (Plex Sans, semibold) differ from them, but neither is
    visible today. Dormant: align before either is shown.
14. **Action labels.** Buttons 14/500 (12/500 for row actions), menu items 14/400, text buttons ("Analysis details",
    a source's link) 14/400. The shadcn convention (buttons medium, menu items regular) is deliberate; the text
    buttons read as links, also deliberate.
15. **Two stamps for a file's type.** The badge (Plex Mono 9/600, tracked) and `FileIcon`'s stamp (Plex Sans 9/600)
    differ; `FileIcon` is no longer used.
16. **Answers and Markdown documents** are consistent (one component, one container style). Within them, Markdown's
    h1 (30/700) equals the welcome heading and h5 equals strong body text: hierarchy, for stage 3.
17. **Dead and hidden rules.** The sidebar primitive's active weight (`data-[active=true]:font-medium`) has no effect;
    `Input`'s `file:` styles are unused.

## 3. Coverage

Every surface in the brief is in the inventory above, including what only appears in some states:

- **Loading:** `ViewerStatus` ("Loading…", 16), the conversation's progress line (16), `ActionFieldStatus` (14/500),
  the model select's "Loading models…" option (native), the search field's spinner (no text).
- **Errors:** listed in finding 9; `role="alert"` lines in the sidebar, lists, panels, the viewer and forms.
- **Disabled:** conveyed by opacity and cursor only; no typographic change.
- **Responsive:** no type size changes between breakpoints except text fields (finding 7); the navbar title stays
  20 on phones, and truncation takes up the slack.
- **Native and external:** `window.confirm` (three deletions), the select's option list, the file picker and
  browser validation are drawn by the system; PDF (pdf.js) and DOCX (docx-preview) render the documents' own type.

## 4. Proposed semantic catalogue

Each style is a complete treatment: family, size, line height, weight, style, letter spacing and features. Values
are today's, so stage 1 changes nothing on screen; stage 2 merges the styles that differ by accident.

| Style | Family | Size / line height | Weight | Other | Used for |
|---|---|---|---|---|---|
| `type-hero` | Display | 30 / 36 | 600 | | the welcome heading |
| `type-title-lg` | Display | 24 / 32 | 700 | | page and Library section titles, not-found headings |
| `type-title-nav` | Display | 20 / 28 | 600 | | the navbar's title and breadcrumb |
| `type-title` | Display | 16 / 24 | 700 | | panel and dialog titles, panel sections, Library groups |
| `type-name` | Display | 16 / 24 | 600 | | collection names on cards |
| `type-nav-item` | Display | 14 / 20 | 600 | | the sidebar's Library item and session names |
| `type-lead` | Interface | 18 / 28 | 500 | | New session's guidance |
| `type-body` | Interface | 16 / 24 | 400 | | default text, questions, welcome description, viewer status |
| `type-ui` | Interface | 14 / 20 | 400 | | panel text, menus, descriptions, labels, text buttons, notes |
| `type-ui-strong` | Interface | 14 / 20 | 500 | | buttons, action status, panel sub-headings |
| `type-meta` | Interface | 12 / 16 | 400 | tabular numerals | helper text, list dates, counters, tooltips, compact errors |
| `type-meta-strong` | Interface | 12 / 16 | 500 | tabular numerals | sidebar group labels, row actions |
| `type-field` | Interface | 16 / 24, 14 / 20 from md | 400 | | text fields (the one responsive style) |
| `type-reading` | Reading | 16 / 24 | 400 | optical sizing; its Markdown elements styled within it (headings, `th`, `code`, `pre`) | answers, Markdown documents |
| `type-mono` | Technical | 14 / 20 | 400 | | filenames in lists, model selects |
| `type-stamp` | Technical | 9 / 9 | 600 | letter spacing 0.05em | file-type badges |

Three inline styles change one property of the text they sit in, by design, and leave the rest inherited:

| Style | Sets | Used for |
|---|---|---|
| `type-identifier` | the Technical family | a model, tool, revision or filename inside a sentence, a heading or a field of any size |
| `type-count` | weight 400, tabular numerals | a count beside a title, in the title's family and size |
| `type-numeric` | tabular numerals | numbers in running text that must align (times, page numbers) |

Sixteen block styles and three inline ones, against about 140 lines of typography utilities today. Stage 2 is expected to
remove a few (`type-lead` into `type-body` or a title, `type-meta-strong` into `type-meta`, `type-name` into
`type-title` if card and panel names match).

### Component-to-style mapping (stage 1)

| Current | Style |
|---|---|
| `WelcomeView` h1 | `type-hero` |
| `LibrarySection` h2, `NotFoundView` h1, `SessionPage` not-found h1 | `type-title-lg` |
| `Breadcrumb` ol, `SessionPage` h1 | `type-title-nav` |
| `CollectionPanel` h2, `AnalysisPanel` h2 and h3, `LibraryPage` h3, `DocumentGroup` trigger, `DialogTitle` | `type-title` (the dialog title's 18/18 becomes 16/24: not visible today) |
| `CollectionItem` name | `type-name` |
| `AppSidebar` Library span, `SessionItem` name | `type-nav-item` |
| `LibraryPage` guidance | `type-lead` |
| `body`, `QuestionBubble`, `WelcomeView` p, `DocumentDropzone` title (with weight 500: see below), `ViewerStatus`, `TurnView` reason, `Conversation` progress, `SheetTitle` | `type-body` |
| every `text-sm` paragraph, list, `dl` and label in panels, pickers and the composer; `DropdownMenuItem`, `DialogDescription`, `SheetDescription`, `SidebarMenuButton` default, `TurnView` details button, `DocumentViewer` caption and notes | `type-ui` |
| `Button` (default sizes), `ActionFieldStatus`, the analysis panel's h4s | `type-ui-strong` |
| `text-xs` lines: `CollectionItem` empty and "more", `DocumentItem` details, `DocumentDropzone` formats, `CollectionNameForm` counter, sidebar and session errors, `Tooltip`, `CollectionPicker` counts | `type-meta` |
| `SidebarGroupLabel`, `Button` `xs`, `SidebarMenuBadge` | `type-meta-strong` |
| `Input`, `Textarea`, search field, `CollectionNameForm` textarea, PDF page input | `type-field` (stage 2 decides whether all fields share it; stage 1 maps each to its current size) |
| `TurnView` answer, `MarkdownDocument` article; `markdown.tsx` headings, `th`, `code`, `pre`, citation fallback | `type-reading` (the elements' typography moves into the style's nested rules) |
| `DocumentItem` name, `CollectionItem` preview name, `QuestionComposer` select | `type-mono` |
| `FileTypeBadge` | `type-stamp` |
| Plex Mono spans in `AnalysisOverview`, `AnalysisRuns`, `AnalysisActivity`, `AnalysisSources`, `PresentedDocuments`, `DocumentUploader`, `DocumentViewer` h2 | `type-identifier` |
| `HeadingCount`, counts in `CollectionItem` and `CollectionPanel` | `type-count` |
| `tabular-nums` in `AnalysisActivity`, `CollectionsPage`, `PdfDocument` | `type-numeric` (or the meta styles, which include it) |

The drop zone's title (16/500) is the only 16px medium text; stage 1 can give it `type-body` plus the one
remaining weight exception, or stage 2 can decide it is `type-ui-strong` at 16 (a new step) or `type-body`.

## 5. Central ownership in Tailwind v4

- **One file:** move everything typographic out of `index.css` into `app/src/typography.css`, imported by
  `index.css`: the family tokens (`@theme`), the `@font-face` rules, and the styles as `@utility` blocks. It is the
  single source of truth; `index.css` keeps colours, spacing and radii.
- **Styles as `@utility`:** each `type-*` is a Tailwind v4 custom utility, so it is used like any class, works with
  variants (`md:`, `hover:`, `data-*:`) and is ordered with the other utilities. Its declarations name the theme's
  tokens (`var(--font-display)`, `var(--text-sm)`, `var(--text-sm--line-height)`), so the scale stays in one place.
  The one responsive style (`type-field`) holds its own breakpoint.
- **Why not `--text-*` tokens alone:** a size token can carry its line height, letter spacing and weight
  (`--text-title--font-weight`), but not its family, so every use would still need two classes. `@utility` keeps
  each style one class.
- **Markdown:** `type-reading` styles its own elements through nested selectors (`& h1`, `& th`, `& code`, …), so
  `markdown.tsx` keeps only spacing, borders and behaviour, and answers and Markdown documents cannot drift apart.
- **Components** declare a role (`type-ui`) and may still use layout and text-flow utilities that are not typography:
  `truncate`, `wrap-*`, `whitespace-*`, `text-balance`, alignment, colour, `underline` and its offset, list markers.

### Justified exceptions

1. **Native UI** (`window.confirm`, a select's open list, the file picker, validation messages): drawn by the system;
   no CSS reaches them.
2. **External documents:** PDF pages are canvases with pdf.js's own text layer (its vendor CSS positions transparent
   text over the glyphs, so it must keep its own metrics), and DOCX is rendered by docx-preview with the document's
   styles. Both stay untouched. One thing to verify in stage 1: a DOCX paragraph that names no font inherits from
   the viewer's container, so it could fall back to Plex Sans rather than the document's default; the container
   should reset to a neutral default rather than inherit the app's.
3. **The wordmark and the γ** are outlined SVG: no text, outside the system.
4. **Third-party CSS** (`pdf_viewer.css`) is imported as is.
5. **Tests** may assert on classes; they are not checked.

The shadcn primitives in `components/ui` are not exceptions: they are ours and move to the styles like any
component.

## 6. Enforcement

A small check run by `make app-check`, beside the linter, with no new dependency:

- **What:** `app/scripts/check-typography.mjs`, a Node script added to the app's `lint` script
  (`oxlint && node scripts/check-typography.mjs`). The linter is oxlint, which has no rule for matching class
  strings, so a script is simpler than a plugin.
- **It fails on**, in any non-test `.ts`/`.tsx` under `app/src`: Tailwind size, weight, family, line height, letter
  spacing, style, case and numeric-feature utilities, with or without variants (`md:text-sm`), and their arbitrary
  forms (`text-[15px]`, `leading-[1.3]`, `font-[550]`); inline `style` properties for font, line height, letter
  spacing or text transform; and in any `.css` file other than `typography.css`, `font-*`, `line-height`,
  `letter-spacing` and `@font-face`.
- **It ignores** colour utilities (`text-muted-foreground`), alignment (`text-left`), text flow (`truncate`,
  `wrap-*`, `text-balance`) and the `type-*` styles.
- **Exceptions** are explicit and rare: a comment `typography-exception: <reason>` on the line, which the script
  accepts and lists, so each stays visible in review.
- **Output** names the file, line and class, and the style to use where the mapping is known.

It runs on stage 1's last commit, when the count of violations reaches zero, so it never has to allow a backlog.

## 7. Migration plan

### Stage 1: structural consolidation, no visual change

1. Create `typography.css` with the tokens, faces and the catalogue at today's values; import it from `index.css`.
2. Move components to the styles, one area per commit (primitives; Library and collections; sidebar and navbar;
   conversation and composer; analysis panel; viewers and dialogs), replacing typography classes and nothing else.
3. Move Markdown's element typography into `type-reading`.
4. Verify each commit against a computed-style snapshot: a browser script records the family, size, line height,
   weight, style, letter spacing and numeric features of every text element on each screen of a scratch library
   (Library, All Collections, panel, session with both panels, analysis tabs, viewers, empty and error states, phone
   width) before and after; the only differences allowed are the invisible dialog and sheet titles.
5. Add the check, with no exceptions but the justified ones.
6. Update `typography.md` and the frontend guidelines: components choose a `type-*` style.

### Stage 2: deliberate consistency corrections (each a visible change, for approval)

- One weight for collection names (finding 1); editing fields match what they edit (2).
- One size for text fields on desktop, and the composer's question at the bubble's size (6, 7).
- One size each for session status messages, errors and empty-state lines (8, 9, 10); one lead style.
- Tabular numerals wherever numbers are compared (11).
- Dialog and sheet titles as `type-title` (13); remove `FileIcon` and the sidebar's dead active weight (15, 17).
- Filenames inside sentences as identifiers, if the API gives them apart (4).

### Stage 3: hierarchy and readability

- The type scale itself (the audit's proposed steps), with Markdown's headings capped below page titles and h5/h6
  made distinct.
- Reading comfort: the answer's line height (1.6–1.7 for the serif), the conversation's reading width, curly quotes,
  citation ranges kept together.
- Display tracking at large sizes; Jura's "!!".
