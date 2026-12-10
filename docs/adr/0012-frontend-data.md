# ADR 0012: Frontend data and navigation: TanStack Query, the processing refresh and TanStack Router

**Date:** 2026-12-02
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike while planning the Library view; the query
cache, the retrieval hooks, the processing refresh, the shared mutations with their invalidation policies, and
routing are implemented.

## Context

The Library will show the same documents and collections in several places at once: status groups, a ready grid,
search results, a collection's documents, a picker's memberships. Each was going to be read by its own hook with its
own state, so a change made in one place (an upload, a document becoming ready, a deletion) would have to be passed
to the others by hand. The app also followed processing by polling one page, and only while a document on that page
was processing: a document processing elsewhere, or behind a filter, was not followed.

## Decision

- **TanStack Query (`@tanstack/react-query`) in `app/` only.** `@yada/core` stays framework-independent: it reads
  the API; the app's hooks put what it reads in the cache. No other global state library.
- **One cache of queries, not a store of entities.** A document shown by two lists is in two queries. They are kept
  consistent by invalidation: whatever changes something invalidates every query that may show it, and those on
  screen are read again.
- **Central query keys** (`app/src/data/queryKeys.ts`). A key starts with what it reads, so a prefix reaches every
  list of that kind whatever its filters: `['documents', 'list', filters]`, `['documents', id, 'collections']`,
  `['collections', 'list', filters]`, `['collections', id]`, `['collections', id, 'documents', filters]`, and
  `['processing']`.
- **Lists are infinite** over the API's offset pages (ADR 0008): the next page starts where the last ended, the
  loaded pages are shown as one list with each item once (`app/src/data/pages.ts`), and invalidating a list reads
  all its loaded pages again. A list that cannot be read is shown as an error at once (no automatic retries) and,
  for documents, read again every second until it can be, as before. The next page is loaded as the list's end
  comes near the viewport (`app/src/hooks/useLoadMore.ts`, an IntersectionObserver), never while the list is being
  read; it is offered again once the list has been read, so a list scrolled to its end meanwhile still loads more.
  The Library reads its documents as three lists, one per group: processing (queued or running), failed and ready;
  a document moves between them as its status changes, through the processing refresh.
- **The processing refresh** (`app/src/data/useProcessingRefresh.ts`), mounted once for the whole app (by the root
  route's `Shell`, so it outlasts navigation):
  - it asks whether anything is processing anywhere: `GET /documents?status=queued&status=running&limit=1`;
  - while the answer is yes it asks every second, and stops when it is no;
  - every answer invalidates every document list, so whatever is shown (any page, any filter) is at most a second
    behind. The answer that says nothing is processing any more is the final refresh. The first answer refreshes
    too: the lists may have been read just before a document finished, and this answer just after;
  - it starts when the app opens and when the window regains focus, and restarts when something may have started
    processing: upload and retry invalidate `['processing']`.

  It does not work out which documents changed. A document's status changes only while it has an active job, so the
  final refresh comes after every change. `watchDocuments` (one page, polled while that page had a processing
  document) is retired.
- **One mutation per action** (`useDocumentMutations`, `useCollectionMutations`): upload, retry, delete; create,
  rename, add to and remove from a collection. Each is a plain `useMutation` that calls `@yada/core` and, once the
  API has accepted the action, runs its invalidation policy. Pages pass them to components as callbacks; whichever
  view starts an action, the same mutation and policy run.
- **Invalidation policies, in one place** (`app/src/data/invalidation.ts`): one function per kind of change, saying
  exactly which queries it makes stale.

  | Change | Invalidates |
  |---|---|
  | Upload, retry | every document list; `['processing']` (restarting the refresh) |
  | A processing answer | every document list, a collection's included |
  | Delete a document | every document list; everything about collections (counts, members); every document's memberships (their counts); its own are dropped |
  | Create a collection | the lists of collections |
  | Rename a collection | the lists of collections; that collection; every document's memberships (they show its name) |
  | Add to or remove from a collection | the lists of collections (counts); that collection and its documents; every document's memberships (the document's, and the others', which show the count) |

  No view refreshes another by hand: a deleted document updates the collections' counts through its policy.
  Queries whose varying ID comes first (every collection's documents, every document's memberships) are reached by
  the filters in `queryKeys.ts` (`queryFilters`), as no key prefix covers them.
- **An action's outcome is its own.** An action the API accepted is reported as done even if reading the lists
  again then fails: invalidating never throws, and a list that cannot be read shows its own error. An action the API
  refuses invalidates nothing.

### Navigation

- **TanStack Router (`@tanstack/react-router`), code-based and type-safe, in SPA mode** (no server rendering, no
  TanStack Start). The routes are defined in `app/src/router.ts`; the router's type is registered, so links and
  navigation to a route that does not exist do not type-check. No custom history handling.
- **A root route renders the shell every view shares** (`app/src/pages/Shell.tsx`): the application's sidebar
  (shadcn/ui's Sidebar: New session, the Library, Recents, Settings; collapsible to a rail of icons, sliding over the
  view on a narrow screen), and beside it the navbar, then the view (the route's outlet). It also runs the processing refresh (one for the whole app, whatever the view) and hosts the
  shared document preview (`PreviewHost`; views open it with `usePreview().open(document)`), so both outlast
  navigation.
- *Amended 2026-12-09:* the shell is now three panels with a contextual navbar, and a collection is opened in its
  right panel from the Library or All Collections; the collection route (`/collections/$collectionId`) and its
  `useCollection` hook were removed, and the sidebar has no Settings entry (see `docs/design/README.md` and
  `docs/design/frontend-guidelines.md`). The bullets below are as decided on 2026-12-02.
- **Views are the root's children:** the Library at `/`, All Collections at `/collections` (every collection,
  where the Library previews two rows), and a collection at `/collections/$collectionId` (its name, rename, and its
  documents, searchable, each of which can be taken out of it; an unknown ID says the collection was not found). Further routes come with the views that need them; a path that is not a view
  keeps the shell and shows the not-found view, with the way back to the Library.
- **A view's search is in its URL** (`?q=`, typed by each route's `validateSearch`): the Library searches its
  documents, All Collections its collections, a collection its documents, by name, as the API matches it (ADR 0009's name search). Typing replaces
  the URL rather than adding to the history. A search is part of each list's query key, so it starts from the first
  page and scrolls like any list; until a new search is read, the last results stay on screen (`keepPreviousData`).
- **The query cache is outside the router** (`DataProvider` around `RouterProvider`): what has been read is kept
  across every navigation, so returning to a view shows it at once while it is read again.
- **The router restores scroll positions** on Back and Forward (`scrollRestoration`).

## Consequences

- Documents processing anywhere in the library are followed, whatever is loaded or filtered.
- While something is processing, every document list on screen, with all its loaded pages, is read each second.
  That is fine for one user; a longer interval for lists without processing documents is the remedy if it matters.
- Changes made outside this tab while nothing is processing here (another tab's upload, `yada ingest`, the CLI's
  repairs) are seen when the window regains focus, when a list is shown again, or on reload, not live.
- Manage collections (a ready document's popover) uses the membership mutations and a document's memberships
  (`useDocumentCollections`, every page read before a tick is shown). The collection view uses rename, a collection
  (`useCollection`) and its documents (`useCollectionDocuments`); Remove from collection is the same mutation as the
  popover's removal.
