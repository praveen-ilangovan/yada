# ADR 0008: Pagination of list endpoints

**Date:** 2026-12-01
**Status:** accepted. Agreed by Praveen and Mike, and implemented for documents (`GET /api/v1/documents`).

## Context

`GET /api/v1/documents` returned every document as a bare array. It worked out each document's status with two
queries per document, and sorted the whole table on every request. More list endpoints are coming: collections, the
documents in a collection, and investigation sessions. They should all share one pagination contract.

## Decision

### Contract

Every list endpoint is paginated by offset and limit:

```
GET /api/v1/documents?offset=0&limit=50

{ "items": [...], "total": 123, "offset": 0, "limit": 50 }
```

- `offset` defaults to 0 and must be 0 or more.
- `limit` defaults to 50 and must be from 1 to 200.
- Values out of range, or not integers, are refused with **422**. They are never silently adjusted.
- `total` is the number of matching items before pagination. Search, filtering and sorting apply before
  pagination, and to the total: `GET /documents?status=…` is the first filter (ADR 0011).
- An offset at or beyond the total returns no items, with the correct total. It is not an error.
- Every list has an explicit, deterministic order that ends in a unique tie-breaker. Documents are newest first:
  `created_at` descending, then `id` descending.

### One mechanism, each repository its own query

- **`yada.pagination`:** `PageRequest`, which validates the request and holds the defaults and limits
  (`DEFAULT_LIMIT`, `MAX_LIMIT`), and `Page[T]`, which holds the items, total, offset and limit.
- **`yada.database.read_transaction`:** reads a page and its total from one snapshot of the database.
  - Python's SQLite driver starts no transaction for reads, so without it a write between the two reads could show
    in one and not the other. It begins one explicitly.
  - On PostgreSQL it uses REPEATABLE READ.
- **`yada.api.pagination`:**
  - the `PageQuery` dependency, which supplies the query parameters, their validation and the 422 response;
  - `Paginated[T]`, the response's shape. Each endpoint subclasses it for a named schema, such as `DocumentPage`.
- **No generic repository.** Each repository writes its own query: it filters, counts the matching rows and reads the
  page, ordered, all within `read_transaction`. `CollectionRepository.page` is the pattern. The document list is
  read by the processing-status read model instead (`ProcessingStatuses.page`, ADR 0011), as it filters by status.
- **Complete lists stay available.** Unpaginated operations remain for callers that need everything, such as
  `DocumentService.list_documents`. The CLI and the investigation engine read collections in full, and HTTP
  pagination does not affect them.
- **Status per page only.** Processing status is read with the page's documents, and its details (latest jobs and
  events) in a fixed number of queries whatever the page size (ADR 0011).
- **Index.** `ix_documents_created_at_id` on (`created_at`, `id`). Read backwards, it gives the list's order, so a
  page is read without sorting the table.

### Frontend

- `@yada/core` has `PaginationParams`, `PaginatedResponse<T>`, the same defaults and limits, and
  `offsetOfLastPage`.
- `listDocuments(client, { offset, limit })` returns a page.
- `watchDocuments` polls one page, and only while a document on that page is queued or running. Once stopped, it
  reports nothing more, so a late response for another page can't replace the current one.
- `useDocuments` holds the current page and exposes `goTo(offset)`.
  - After an upload, retry or delete, it reads the same page again.
  - If a page is left empty beyond the end (its last document deleted), it moves to the last page.
  - There are no pagination controls yet; they belong to the Library's design.

## Consequences

- **Items can shift between pages.** A document added or deleted while someone moves between pages shifts the
  items after it: one may appear on two pages, or on none. This is accepted for a local, single-user application.
  Cursor pagination would avoid it, at a cost this application doesn't need.
- **Polling covers the shown page only.** A document processing on another page doesn't keep the polling going.
  It is polled once that page is shown, or after a mutation.
- **The response changed shape.** `GET /documents` now returns a page object instead of an array, and the app was
  updated with it. The API has no other clients.
- **The pattern for future lists:** use the `PageQuery` dependency, return a `Paginated[...]` subclass, and write a
  repository method that counts and reads the page in a `read_transaction`.
