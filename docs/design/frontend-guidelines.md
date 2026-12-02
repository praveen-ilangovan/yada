# Frontend guidelines

How YADA's web app (`app/`) is built from components. They apply to all component work. The UI toolkit and the
design tokens are in ADR 0007; the application architecture is in ADR 0006.

## Components with one responsibility

Build each meaningful piece of the interface as its own component, with one clearly defined responsibility. It
receives the data and callbacks it needs through props, so that it can be composed and reused wherever it is
needed. Reusability should follow from good boundaries; it is not a reason to build for uses we don't have.

A component knows nothing about the components that use it. For example, FileIcon knows nothing about DocumentItem,
ProgressRing knows nothing about document ingestion, and DocumentItem knows nothing about DocumentList.

## Four levels

| Level | Folder (`app/src/`) | What it is | Examples | May know about |
|---|---|---|---|---|
| **UI primitives** | `components/ui/` | Generic building blocks, with no knowledge of YADA | Button, Collapsible, Popover, Sidebar, SearchField, ProgressRing, FileIcon, Wordmark | Design tokens only |
| **Domain components** | `components/domain/` | One of YADA's things or actions, independent of any page | DocumentItem, DocumentUploader, CollectionNameForm, CollectionPicker | Primitives, `@yada/core` domain types and logic |
| **Composite components** | `components/composite/` | Several domain components arranged together | DocumentList, DocumentGroup, CollectionList, LibrarySection, Navbar | Domain components and primitives |
| **Pages** | `pages/` | Application views: they compose components, hold the application's state and connect it to the API | LibraryPage, CollectionsPage, CollectionPage, ManageCollections, WelcomeView, Shell, AppSidebar | Everything above, and the hooks (`hooks/`) |

- UI primitives include the shadcn/ui components, which we own and edit. Their files use shadcn's kebab-case names
  (`progress-ring.tsx`); the other levels use the component's name (`DocumentItem.tsx`).
- FileIcon is a primitive: a generic file with a stamped label. DocumentItem is what gives it a document's extension.
- `App.tsx` provides the query cache (`DataProvider`) around the router. The router's root route renders `Shell` (the
  application's sidebar, `pages/AppSidebar.tsx`; the navbar; the processing refresh and the shared preview), and each
  view inside it, beside the sidebar.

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
  shares (`pages/Shell.tsx`: the sidebar, the navbar, the processing refresh, the shared preview). A view does not
  render the sidebar, the navbar or the preview itself: it opens a document with `usePreview()`.
- **One mutation per action, one policy per change.** Every action goes through its mutation hook
  (`useDocumentMutations`, `useCollectionMutations`), whichever view starts it; what it makes stale is decided once,
  in `app/src/data/invalidation.ts`. A view never refreshes another view's data by hand. Domain logic that is not about presentation, such as statuses, labels and rules, belongs in
  `@yada/core`.
- **Design tokens only.** Every visual value comes from the tokens in `app/src/index.css`, through Tailwind
  utilities. No hardcoded colours or arbitrary measurements in components.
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
