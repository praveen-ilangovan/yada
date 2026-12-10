# Design

This folder holds the YADA application's design baseline, recorded on 2026-11-30, before any application code was written. We will refine the visual identity, typography, components and interaction design step by step as the application is built.

## Contents

- [`system/README.md`](system/README.md): the γada design system brief. It covers the product, the four phases, the identity brief agreed so far, the interface vocabulary and the open questions.
- [`system/design-system.json`](system/design-system.json): the design system's index file.
- [`brand/`](brand/README.md): the locked γada brand identity (ADR 0005) and its reusable assets: the wordmark and the γ symbol as outlined SVG and PNG, for light and dark grounds.
- [`backend-review-phases-1-2.md`](backend-review-phases-1-2.md): what the backend provides for Phases 1 and 2, and what it lacks.
- [`frontend-guidelines.md`](frontend-guidelines.md): how the web app is built from components (primitives, domain components, composites and pages), and the principles they follow.
- [`colour-palettes.md`](colour-palettes.md): the Graphite baseline (2026-12-10), Emerald Noir before it (2026-12-05) and its three experiments, and the six candidate palettes explored on 2026-12-01.
- [`typography.md`](typography.md): the approved typography (2026-12-10): four roles, their typefaces (Jura, IBM Plex
  Sans, Source Serif 4, IBM Plex Mono), where each applies, and how the self-hosted fonts load.
- [`deferred-observations.md`](deferred-observations.md): visual observations from reviews, set aside until the
  typography programme is complete.

## The live design system

The working copy is a private Claude Design System artifact. The files in `system/` mirror its `project/` folder (`project/README.md` → `system/README.md`). When the design system changes, copy its changed files here and commit them, so the repository keeps every iteration.

## Baseline status

- Decided: γ as the standalone symbol and γada as the basis for the wordmark. The identity should be minimalistic, futuristic and sophisticated, and avoid the conventional AI chatbot aesthetic. A magnifying glass is to be explored.
- Not decided: palette, typefaces, wordmark treatment, components and platform. The system has no tokens, components, assets or cover yet.

## Since the baseline

- 2026-11-30: the brand identity was locked ([ADR 0005](../adr/0005-brand-identity.md)). The identity is purely typographic: γ in Noto Serif Display 300, ada in Jura 400, monochrome. The magnifying-glass motif was dropped. Palette, interface typefaces, components and platform are still open.
- Application implementation has not started.
- 2026-12-05: no Settings for now ([product decisions](../product-decisions.md)). The brief's third experience,
  Settings, is superseded: models are chosen in the composer, credentials stay in `.env`, and the sidebar has no
  Settings entry.
- 2026-12-05: the visual enhancement phase began with colour. Emerald Noir is the initial dark palette
  ([colour-palettes.md](colour-palettes.md)); the working visual foundation, open to refinement.
- 2026-12-09: the navbar spans the viewport above the sidebar, which begins below it on every screen (the mobile drawer
  too, its backdrop dimming only the view). The wordmark is on the left and the sidebar's toggle and New session on
  the right (within the expanded sidebar's width, or the viewport's on a narrow screen); a collapsed sidebar keeps
  them on its rail and the navbar shows the γ alone. Content scrolling up fades beneath the navbar over 16px (until
  2026-12-10: the navbar is now solid, with a soft shadow).
- 2026-12-09: the Library's presentation, after a short visual research round (Linear, Raycast, Granola, Arc, Notion,
  NotebookLM). Collections are quiet, borderless containers previewing up to four documents (with "and N more", and a
  one-line empty state), in a masonry wall across the full width: columns of at least 18rem, up to six, in list order
  (a CSS grid with measured row spans; native CSS masonry is not yet available). Documents are one compact,
  borderless list with small file-type badges, the same on the Library and a collection's page. To revisit with a
  larger, more representative library.
- 2026-12-09: a shared three-panel application shell, with a contextual navbar
  ([frontend guidelines](frontend-guidelines.md#the-application-shell)):
  - **The shell owns the layout:** the navbar across the viewport; below it the left panel (navigation: the Library,
    New session, Recents), the centre panel (the view: the primary workspace) and the right panel (contextual
    inspection and management: a collection, a turn's analysis), closed until the view opens it.
  - **The navbar is the shell's, its context the view's:** the application region keeps the wordmark and the sidebar's
    controls; the contextual region, aligned with the view's gutter, shows where the view is (a breadcrumb or its
    title, the parent steps navigable) and what belongs with it (a session's collection). Page titles, breadcrumbs and
    back links it represents were removed from the views.
  - **Desktop panels take part in the layout:** the left panel beside the view from `md`, the right panel from `xl`;
    the view narrows to make room and nothing is covered. Beside the view, the right panel stays open while the view
    is used and closes with Close or Escape.
  - **Narrow screens use overlay drawers:** below those widths each panel slides over the view below the navbar, its
    backdrop dimming the workspace (the left panel included), and closes on a click outside too.
  - **Content adapts to its container's width, not the window's:** the collections' wall and the conversation follow
    the centre panel as either side opens or closes; the Library's preview of collections shows two for each column
    the centre panel has room for.
  - **Collections are managed in the right panel, not on a page of their own:** clicking a collection opens it there
    (its documents, Remove from collection, Rename, Delete), another one switches it. The collection page
    (`/collections/$collectionId`) was removed; its earlier experiments (expanding in place, a floating dialog,
    column-stable masonry) were superseded and not kept.

- 2026-12-09: the session composer: the question box starts at two lines and grows to 12rem, then scrolls (the
  composer grows upwards, its controls staying at its foot); both model selectors, the investigator shown as the
  Analyser and the curator, sit at its bottom left, the action at its bottom right (no Advanced options).
- 2026-12-10: the first-time experience. Every library has a default collection, "All docs", which documents join as
  they first become ready ([product decisions](../product-decisions.md); ADR 0009), so no collection has to be made
  before a first analysis. An empty library (no documents, only the empty default collection) shows a welcome: the γ,
  "Discover what's in your documents." and a drop zone (`DocumentDropzone`: the whole area opens the file picker, or
  takes dropped files, each uploaded at once), centred a little above the middle; New session's welcome invites the
  first analysis with its own words. New session is the Library workspace in its own mode: its collection panel leads
  with Start analysis.
- 2026-12-10: the CLI as a second interface to the same analysis (`src/yada/cli_ask.py`). On an interactive
  terminal, `yada ask` follows the web app's hierarchy: the question, then the steps as `SessionService.progress` tells
  them (the web app's sentences, from the same log), each a permanent line; beneath them, live, the current phase
  (`phase_of`, the signal a job records) with a spinner, and the step count with the run's elapsed time; then how the
  run ended. The turn follows on stdout: the answer rendered from its Markdown, the Overview, the sources by document
  and section (each section's whole path, wrapped: a terminal cannot reveal what it hides), and how to follow up or
  continue. Emphasis is typographic: bold, dim, blank lines (top-level list items a line apart, the turn's parts two),
  and a subtle rule beneath Overview and Sources and validation; no boxes. Each source's section heading comes first,
  its whole path muted beneath it. Colour is functional only, from the terminal's palette: green when every citation
  resolves, amber for warnings and pauses, red for errors; `NO_COLOR` removes it. A stream that is not an interactive
  terminal keeps its plain lines, byte for byte. The phrasing (phase, outcome, pause, validation and protocol words) is mirrored from
  `@yada/core` and `AnalysisSources`; `tests/test_cli_presentation.py` reads the TypeScript tables and fails when the
  two differ. Rich renders it (declared directly; it already came with Typer).
- 2026-12-10: one uploader. The Library's Add document panel reveals the same drop zone as the welcome
  (`DocumentDropzone`), in place of the file field and Upload button it had: browse or drop, several files at once, each
  uploaded at once. The panel closes once every file is added; if any is not, it stays open and says which and why. The
  drop zone fills the panel's width, as it does the welcome's column.
- 2026-12-10: the sidebar's three regions: the primary navigation (never scrolled); Recents, not there until there is
  a session, growing to the room left, then its list scrolling under its heading; and a footer at the foot, in the
  navbar's colour, empty for now.
- 2026-12-10: Graphite replaces Emerald Noir ([colour-palettes.md](colour-palettes.md)): neutral charcoal grounds,
  slightly warm text, no accent; a solid navbar with a soft shadow in place of its fade.
- 2026-12-10: typography ([`typography.md`](typography.md)), after an audit (2026-12-09) and three experiments. Four
  roles, each a family token: Display in Jura (titles, headings, the navbar's title at 20px, sidebar navigation),
  Interface in IBM Plex Sans (the body's), Reading in Source Serif 4 (answers and Markdown documents; questions are
  Interface) and
  Technical in IBM Plex Mono (code, filenames, identifiers, badges; one token, `--font-mono`). The fonts are
  self-hosted and unmodified, under the OFL; sizes are unchanged except the navbar's title. An activity step now gives
  the tool it names apart (`tool`), so the app can set it as an identifier.
- 2026-12-10: collection identity. One mark for a collection everywhere (`CollectionIcon`: cards, the panel's heading,
  the picker, the navbar). A session's collection is an outlined pill in its navbar (`CollectionPill`), the same on
  desktop and phone, its name giving way to the title (at most 40% of the row); it opens the collection in the right
  panel, read-only, without leaving the session. The composer's placeholder is "Ask a question…", the same for every
  collection.
- 2026-12-10: the model selectors and the phone layout. The selectors are YADA's own `Select` (Radix, in
  `components/ui/select.tsx`): what serves the model, then the model in Technical type, an unavailable model's reason
  beneath it in the list (what serves it is named as below, from 2026-12-10). On a phone each selector is two lines (the
  role and provider, then the model), the composer's actions stay on one row as 44px round buttons (Ask, Resume,
  Stop), and the navbar has two rows: the wordmark and actions, then the view's context (`--navbar-height`).
- 2026-12-10: the analysis panel, redesigned: evidence first, how it ran second, in five sections that open and close
  on their own (Overview and Sources and validation open; Documents presented, Activity and Runs closed, their
  headings counting what they hold). The overview leads with four figures (outcome, elapsed, model calls, tool calls),
  pauses grouped by reason in a few words with every time kept, and each model with its revision (a long hash
  shortened, copied whole with `CopyButton`) and its tokens as separate figures. Sources group their citations by
  document and section: the file-type badge and filename, the most specific heading (its full path on request, a
  button, so touch reaches it), and each citation a chip that opens the evidence. Documents presented show coverage as
  a segmented bar (`SegmentedBar`, `BlockCoverage`): in full solid, in part hatched, not presented flat, unavailable
  dotted (`coverage-*` fills, Graphite tokens only), with the exact counts beside it and a key; never one figure.
  Activity is a timeline: time, then each step's action, input, what it acted on and what came of it. Runs show their
  analyser, curator and curation at once, and their full configuration (protocol apart) and what took part on request.
  "Analyser" throughout. All of it is read from the API's structured facts (ADR 0013, amended 2026-12-10), never
  parsed from its words.
- 2026-12-10: what serves a model, wherever one is named (`ModelLabel`, `servedBy` in `@yada/core`): the provider its
  profile names (`provider_name`), when configured; otherwise the protocol, named as the API it is ("Ollama API ·
  gemma4-31b"), never as who provides it; nothing when neither is recorded. A model shown by its profile's display name
  shows its identifier apart.
- 2026-12-10: conversation turns closer: 2rem between turns (was 4rem), beyond the answer's action row, whose space is
  kept while its action is hidden (no layout shift on hover); a question stays nearer its answer than the previous
  answer. Paragraph spacing and the answer's typography unchanged.
- 2026-12-10: whole names without hover. A name cut short where space is tight has a place, a tap away, where it is
  whole: a collection's in its panel's heading (which wraps; the navbar pill and the cards open it), a session's in
  the sidebar (the current session's title wraps; the sidebar is a drawer on a phone), a document's in the viewer's
  header (which wraps; a row opens it). No tooltip or control was added for it.
- 2026-12-10: the shipped model profiles name who provides them (`provider_name`: Ollama for the Ollama profiles,
  OpenAI for the OpenAI ones), so the selectors read "Ollama · gemma4-31b" again, a provider, not a protocol. Custom
  profiles name theirs only if they set it; historical records are not changed.
- 2026-12-10: the composer follows its own width, not the viewport's (a container): narrower than 42rem (a phone, or
  beside an open analysis or collection panel) it takes the compact treatment (two-line selectors, the action as its
  44px icon, its name kept for assistive technology); wider, its selectors shrink before anything overflows. Ask,
  Resume, Stop and Stopping fit at every width.
- 2026-12-10: live feedback while an analysis runs. Its heading counts the run's elapsed time ("Analysing · 2 steps ·
  00:38", from the run's recorded start, visible when collapsed), and beneath the completed steps a line says what the
  run is doing now, as its job records it: "Waiting for the analyser…", "Curating the context…", or the tool at work
  ("Searching passages “Construct”…"). Nothing is said when no phase is recorded. "Nothing yet." is gone.
- 2026-12-10 (acceptance): PDF evidence is a pale yellow wash multiplied onto the page, so the words under it keep
  their printed darkness, with a 1px amber outline: functional colours (`evidence`, `evidence-outline`), independent of
  Graphite ([colour-palettes.md](colour-palettes.md)). The marks are the recorded regions, unchanged.
- 2026-12-10 (acceptance): the docked analysis panel scrolls on its own. Its scroll area contains what is placed
  absolutely in it and its own overscroll, so scrolling it never moves the conversation or the composer, which stays
  anchored at the foot of the conversation. The phone's sheet is unchanged.
- 2026-12-10 (acceptance): live feedback, the elapsed time and the current phase (above), approved as shown; the phase
  is the job's transient metadata (ADR 0013, "How long, and doing what").

## For the visual design round

- Evidence highlighting (2026-12-04, status corrected 2026-12-05). The evidence viewer highlights a source's blocks
  in all three formats: Markdown by their stored lines (T6.2), DOCX in a marked copy of the document, and PDF by their
  stored regions (T6.5). It works, but it is visually insufficient. Establish one highlighting style for Markdown, DOCX
  and PDF.
  Seen again in the final review (2026-12-10): in PDF, the dark fill over black text made the highlighted words hard
  to read. PDF since resolved (2026-12-10, acceptance): a pale yellow wash with a thin amber outline (below). Markdown
  and DOCX keep the provisional mark; one style across the three remains for this round.
- Delete confirmations (2026-12-10, final review). Deleting a document, a collection or a session asks with the
  browser's own confirm, which Graphite does not style (and which blocks browser automation). A confirmation in the
  app's own dialog would match the rest.

## Pending UI improvements

- Why an attempt failed (2026-12-05). The analysis panel lists each run of a turn; one that failed before its first
  step shows "Nothing recorded" with no reason. The reason (for example, a model that did not answer within its
  timeout) is kept on the analysis job, not in the turn's log or its runs, so the panel cannot show it. Seen in the
  model-selection check (step 9), where three attempts failed this way.
- Error messages (noted 2026-12-01, recorded 2026-12-05). Failures are shown as the API's message, or the browser's
  network error, as they come (`errorMessage` in `@yada/core`). Two improvements are pending: friendly failure
  messages, and a clearer message when the API cannot be reached.
- Document rows in a narrow window with a pointer (2026-12-10, final review). Below about 360px with a mouse, a
  document row keeps its date beside the name, so the name is cut very short (a touch screen moves the date below it).
  The full name is in the viewer a click away.
- The composer's Stopping state (2026-12-10, final review). In the compact composer, Stopping keeps its words
  ("Stopping…") beside its ring, and the selectors give way to it; it fits, but an icon-only treatment, as Ask, Resume
  and Stop have, would match them.
