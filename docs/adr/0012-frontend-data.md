# ADR 0012: Frontend data: TanStack Query and the processing refresh

**Date:** 2026-12-02
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike while planning the Library view; the query
cache, the retrieval hooks and the processing refresh are implemented. Shared mutations and their invalidation
policies, and routing, will be added here when they are implemented.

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
  list of that kind whatever its filters: `['documents', 'list', filters]`, `['collections', 'list', filters]`,
  and `['processing']`.
- **Lists are infinite** over the API's offset pages (ADR 0008): the next page starts where the last ended, the
  loaded pages are shown as one list with each item once (`app/src/data/pages.ts`), and invalidating a list reads
  all its loaded pages again. A list that cannot be read is shown as an error at once (no automatic retries) and,
  for documents, read again every second until it can be, as before.
- **The processing refresh** (`app/src/data/useProcessingRefresh.ts`), mounted once for the whole app
  (`DataProvider`):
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
- **An action's outcome is its own.** An upload, retry or deletion that the API accepted is reported as done even if
  reading the lists again then fails: invalidating never throws, and a list that cannot be read shows its own
  error.

## Consequences

- Documents processing anywhere in the library are followed, whatever is loaded or filtered.
- While something is processing, every document list on screen, with all its loaded pages, is read each second.
  That is fine for one user; a longer interval for lists without processing documents is the remedy if it matters.
- Changes made outside this tab while nothing is processing here (another tab's upload, `yada ingest`, the CLI's
  repairs) are seen when the window regains focus, when a list is shown again, or on reload, not live.
- Uploading, retrying and deleting still call `@yada/core` from `useDocuments`, and invalidate the queries
  themselves; shared mutations with central invalidation policies come next.
