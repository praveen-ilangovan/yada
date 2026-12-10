# Frontend guidelines

How YADA's web app (`app/`) is built from components. They apply to all component work. The UI toolkit and the
design tokens are in ADR 0007; the application architecture is in ADR 0006.

## Components with one responsibility

Build each meaningful piece of the interface as its own component, with one clearly defined responsibility. It
receives the data and callbacks it needs through props, so that it can be composed and reused wherever it is
needed. Reusability should follow from good boundaries; it is not a reason to build for uses we don't have.

A component knows nothing about the components that use it. For example, FileTypeBadge knows nothing about DocumentItem,
ProgressRing knows nothing about document ingestion, and DocumentItem knows nothing about DocumentList.

## Four levels

| Level | Folder (`app/src/`) | What it is | Examples | May know about |
|---|---|---|---|---|
| **UI primitives** | `components/ui/` | Generic building blocks, with no knowledge of YADA | Button, Collapsible, Popover, Sidebar, SearchField, ProgressRing, FileTypeBadge, Wordmark | Design tokens only |
| **Domain components** | `components/domain/` | One of YADA's things or actions, independent of any page | DocumentItem, DocumentUploader, CollectionNameForm, CollectionPicker | Primitives, `@yada/core` domain types and logic |
| **Composite components** | `components/composite/` | Several domain components arranged together | DocumentList, DocumentGroup, CollectionList, LibrarySection, Navbar, RightPanel, AnalysisPanel | Domain components and primitives |
| **Pages** | `pages/` | Application views: they compose components, hold the application's state and connect it to the API | LibraryPage, CollectionsPage, CollectionPanel, ManageCollections, WelcomeView, Shell, AppSidebar | Everything above, and the hooks (`hooks/`) |

- UI primitives include the shadcn/ui components, which we own and edit. Their files use shadcn's kebab-case names
  (`progress-ring.tsx`); the other levels use the component's name (`DocumentItem.tsx`).
- FileTypeBadge is a primitive: a generic badge with a short label. DocumentItem is what gives it a document's type.
- `App.tsx` provides the query cache (`DataProvider`) around the router. The router's root route renders `Shell` (the
  three-panel layout below; the processing refresh and the shared preview), and each view inside it, in the centre.

## The application shell

The shell (`pages/Shell.tsx`) owns the layout every view shares (decided 2026-12-09):

- **The navbar** spans the viewport, above everything. Its application region holds the wordmark and the sidebar's
  controls; its contextual region, aligned with the view's own gutter, is filled by the view (`NavbarContext`, a
  portal into the shell's slot): where the view is (`Breadcrumb`, its parent steps navigable) and what belongs with
  it. A view does not repeat a title or breadcrumb the navbar shows. Below `md` its regions take a row each (the
  wordmark and actions, then the context); its height is `--navbar-height` (`index.css`), where the sidebar and the
  right panel begin, never a fixed `top-16`.
- **Three panels** below it: the left panel for navigation (`AppSidebar`: New session, the Library, Recents, then a
  footer region; only Recents' list scrolls), the
  centre panel for the primary workspace (the view), and the right panel for contextual inspection and management
  (`RightPanel`: a collection's `CollectionPanel`, a turn's `AnalysisPanel`), closed until the view opens it. The
  view says what the right panel shows and when; the shell says where. Collection management and investigation
  analysis stay separate components; they share only `RightPanel`. A session opens its collection from the
  navbar's pill (`CollectionPill`) in the same `CollectionPanel`, read-only (`readOnly`): its name, count and
  documents, each opening in the preview, with no action that changes it (hidden, not disabled); it and the turn's
  analysis replace each other.
- **On desktop the panels take part in the layout:** the left panel from `md` (768px), the right panel from `xl`
  (1280px), where there is room for three columns. The centre panel takes the width left and narrows as either side
  opens; nothing covers it.
- **On narrower screens the panels are overlay drawers**, sliding over the view below the navbar with a backdrop
  over the workspace (`useIsMobile`, `usePanelOverlays` in `hooks/use-mobile.ts`).
- **Content responds to its container's width**, not the window's: layouts that depend on width use container
  queries (the collections' wall, its columns at least 18rem), so they follow the centre panel as the side panels
  open and close.

## Typography

A component declares what its text is with one semantic style (`type-hero`, `type-title`, `type-ui`, `type-meta`,
`type-reading`, `type-technical`, …) and, where it sits inside other text, an inline modifier (`type-identifier`,
`type-count`, `type-numeric`). It never sets a family, size, weight, style, line height or letter spacing itself:
those belong to `src/typography.css`, the single source of truth, and `make app-check` rejects them anywhere else.
Layout, colour and text flow stay in the component. Equivalent text takes the same style; a new style is added only
for a new kind of text, never for one component. [`typography.md`](typography.md) lists the styles and what each is
for.

## Principles

- **Composition over duplication.** Build from existing components instead of copying their markup.
- **Generic stays generic.** UI primitives know nothing about YADA's domain: no documents, no ingestion, no API
  types.
- **Domain components don't depend on pages.** They work the same on any page that uses them.
- **Data and state stay outside presentational components.** Fetching, polling and application-level state belong
  in hooks, which pages use. Components receive the results as props and report what the user does through
  callbacks. The hooks read through the query cache (`app/src/data/`: the client, the query keys, the processing
  refresh; ADR 0012), never keeping their own copy of what the API holds.
- **Views are routes.** A view is a page rendered by a route (`app/src/router.ts`), inside the shell every view
  shares (`pages/Shell.tsx`: the panels, the navbar, the processing refresh, the shared preview). A view does not
  render the sidebar, the navbar, the right panel's frame or the preview itself: it supplies its navbar context
  (`NavbarContext`) and its right panel's contents (`RightPanel`), and opens a document with `usePreview()`.
- **One mutation per action, one policy per change.** Every action goes through its mutation hook
  (`useDocumentMutations`, `useCollectionMutations`), whichever view starts it; what it makes stale is decided once,
  in `app/src/data/invalidation.ts`. A view never refreshes another view's data by hand. Domain logic that is not about presentation, such as statuses, labels and rules, belongs in
  `@yada/core`.
- **Structured data stays structured.** The app reads what the API records as data (an action, a target, a section
  path, a document's type, a model's provenance) from its structured fields; it never parses a description the API
  gives in words, nor splits a joined string, to recover them. Where the API gives no fact, the app shows its words as
  they are, uninterpreted.
- **A protocol is not a provider.** Where a model is named (`ModelLabel`), who provides it is shown only from a
  configured provider name; otherwise the protocol is named as the API it is. A profile's display name and the
  model's identifier are told apart.
- **A name cut short is whole a tap away.** Where space is tight (a navbar, a card, a list row) a name may be cut
  short; it is then whole, wrapping, where that thing opens or is current (a panel's heading, the viewer's header, the
  sidebar's current session), never only in a tooltip or an editing field. Detail panels let names wrap.
- **Design tokens only.** Every visual value comes from the tokens in `app/src/index.css`, through Tailwind
  utilities. No hardcoded colours or arbitrary measurements in components. Functional colours (the PDF evidence mark,
  `evidence`) are tokens too, kept apart from the palette's roles.
- **A panel scrolls on its own.** A docked panel's scroll area is a positioned container with contained overscroll,
  so nothing in it lengthens the page and scrolling it never moves the view beside it.
- **Tooltips supplement; they never explain.** A tooltip names an icon-only control (the sidebar's actions, a
  panel's header actions, the collapsed rail's links) or shows the whole of a name that may be truncated (a
  document, a collection, a session title). A control with a visible text label has no tooltip: if the label is
  ambiguous, the label is what needs changing, so raise it for review instead of explaining it on hover. A
  control's accessible name comes from its visible text or its `aria-label`, never from the tooltip, so it stays
  named where nothing hovers. Nothing essential is only in a tooltip: touch screens have no hover, so whatever a
  tooltip shows must also be visible somewhere a tap reaches.
- **No premature abstraction.** No options or configuration for needs we don't have yet. Don't extract every div,
  label or piece of text into its own component: a component should be meaningful on its own.

## Testing

Test what we build; trust the libraries we use. Automated tests do not replace checking the app in a browser:
layout, motion, focus and scrolling are still verified there.

- **Tools.** Vitest, in a simulated browser (jsdom), with Testing Library (`@testing-library/react`, `user-event`
  for what a person does, and `jest-dom`'s matchers). `make app-check` runs them with `@yada/core`'s tests.
- **Where.** A test sits beside what it tests: `DocumentItem.test.tsx` next to `DocumentItem.tsx`. Shared set-up is
  in `app/src/test/`.
- **What.** Behaviour a person relies on: what is shown in each state, what each action does and reports, where
  focus goes. Query by role and accessible name, as assistive technology would, never by class names or
  structure. No snapshots.
- **Components** are tested through their props and callbacks only, as they are used.
- **Pages and hooks** reach the API through the app's client. In tests it is replaced by one that talks to a fake
  API (`app/src/test/api.ts`): each test says how the API answers (`answer`, with `pageFor` answering a list request
  as the API would), and can see what was asked (`requests`). A view is rendered as the app runs it, at its path,
  through the real routes and shell with a fresh cache (`renderApp(path)`). Apart from browser dialogs such as `window.confirm`, nothing else is replaced.
- **Not tested:** library internals (Radix, Tailwind, PDF.js), styling, and anything the type checker already
  guarantees.
