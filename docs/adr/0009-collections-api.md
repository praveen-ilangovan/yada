# ADR 0009: Collections in the HTTP API

**Date:** 2026-12-01
**Status:** accepted. Agreed by Praveen and Mike after a review of the existing collection domain; implemented in the
backend and CLI. The frontend does not use it yet.

## Context

Collections existed in the domain, the service and the CLI, but not in the HTTP API. A review of them found no need
to redesign the domain. It found one missing operation (rename) and some implementation issues:

- the check that a document may join was separate from the write;
- some reads cost one or more queries per document;
- paged reads had no indexes to serve their order.

## Decision

### The domain is unchanged

The existing behaviour stays:

- collections may be empty, and names need not be unique;
- only available documents may join (stored, parsed and embedded);
- adding a document already in the collection does nothing;
- removing a document that isn't in the collection is an error;
- deleting a collection keeps its documents, and is refused while investigation sessions belong to it;
- deleting a document removes it from its collections.

**Name rule** (added the same day, with the web app's CollectionCreator):
- A name, without surrounding whitespace, has **3 to 100 characters**.
- Characters are Unicode code points, as Python's `len` counts them. `@yada/core` counts the same way
  (`collectionNameLength`), so the web app and the API agree. A JavaScript string's `length` counts UTF-16 units,
  so 👍 would be 2.
- Blank and whitespace-only names are refused, and names are never truncated.
- Creating and renaming enforce it in `CollectionService`, so the CLI and HTTP share it; HTTP returns 422.
- The existing libraries were checked before it was introduced: there were no conflicting names (the benchmark's
  `all` has exactly 3 characters).
- Grapheme clusters are not counted as one: a combined emoji or a decomposed accent counts as several code points.

**Rename** is the only new operation. `CollectionService.rename` trims the name and refuses a blank one. The
collection keeps its ID, documents and sessions. It is available from the CLI (`yada collection rename <id>
<name>`) and from HTTP.

### API (`/api/v1`)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/collections?offset&limit` | A page of collections, newest first: `{id, name, created_at, document_count}` |
| POST | `/collections` `{name, document_ids?}` | Create a collection, optionally with documents: `201` |
| GET | `/collections/{id}` | One collection |
| PATCH | `/collections/{id}` `{name}` | Rename it |
| DELETE | `/collections/{id}` | Delete it, keeping its documents: `204` |
| GET | `/collections/{id}/documents?offset&limit` | A page of its documents, the most recently added first, each with its processing status |
| POST | `/collections/{id}/documents` `{document_ids}` | Add several documents at once: `{added: [...]}`, only those not already in it |
| DELETE | `/collections/{id}/documents/{document_id}` | Remove one document from it, keeping the document: `204` |
| GET | `/documents/{id}/collections?offset&limit` | A page of the collections a document is in, newest first, with their counts (added with the Library, 2026-12-02); `404` for an unknown document |

| Error | Status |
|---|---|
| Collection not found; document not in the collection | 404 |
| Blank name; invalid page parameters | 422 |
| A document not available to join (all problems listed, nothing changed); collection in use by sessions | 409 |

- **Pagination:** list endpoints use ADR 0008's shared mechanism.
  - Collections are newest first: `created_at`, then `id`, both descending.
  - A collection's documents are the most recently added first: `added_at`, then `document_id`, both descending.
  - The CLI and the investigation engine keep their own orders: collections oldest first, a collection's documents
    in the order they were added.
- **Shared document responses:** a collection's documents use the same `DocumentOut` and processing status as
  `/documents`, built by `yada.api.documents_view`.
- **Rules stay in the service.** The routes call `CollectionService` and map its exceptions to status codes. They
  validate nothing themselves.

### Implementation

- **Safe between check and write.** Only deleting a document can make it unavailable: nothing else removes its
  blocks or embeddings. A document deleted after the availability check therefore fails the write on its foreign
  key, inside the write's own transaction. That failure is reported as an unavailable document ("no such document").
  A collection deleted meanwhile is reported as not found.
- **A fixed number of queries.**
  - Availability takes three queries for any number of documents.
  - `documents()` and `collections_of()` each take one query.
  - A page of a document's collections is read like a page of collections, limited to its memberships, in one read
    transaction with the check that the document exists.
  - A page of collections reads its rows in index order and counts only the page's own collections.
  - A page of a collection's documents works out processing status as `/documents` does.
- **Indexes:** `ix_collections_created_at_id` and `ix_collection_documents_collection_id_added_at`. Read backwards,
  each gives its page order without sorting.

### Name search

Added with the Library (2026-12-02). The same rule searches every list that has names: collections, documents and a
collection's documents.

- **`?name=`** on `GET /collections`, `GET /documents` (combinable with `?status=`, ADR 0011) and
  `GET /collections/{id}/documents`. Absent or blank, the list is not filtered.
- **The rule:** the name contains the text as one contiguous piece, ignoring case. Case is ignored as Unicode
  defines it (`casefold`: "STRASSE" finds "Straße"), after bringing both to one Unicode form (NFC), so an accent
  stored apart from its letter still matches. Surrounding whitespace is ignored; inner spaces count. For example,
  "quarterly", "FINANCIAL", "financ" and "financial reports" find "Quarterly Financial Reports"; "quaterly" does
  not. No fuzzy matching, no ranking: matches keep the list's own order.
- **A document's name is its file's name**, never the directories of the path it was added from (`document_name`,
  also what the API shows).
- **One implementation** (`yada.names`), in Python, before pagination: a list's candidates are read as (ID, name) in
  its order, within its read transaction, the matches kept, and the page and total taken from them. Every name the
  list holds is read for each search: about 10–13 ms for 5,000 documents, and 18–27 ms combined with a status
  filter. No schema change, index or dependency. A stored, normalised key or a search index would be the next step
  if libraries grow far larger.

### The default collection (amended 2026-12-10)

Every library has exactly one default collection ([product decisions](../product-decisions.md), 2026-12-10). It is
an ordinary, persisted collection with ordinary memberships; nothing in retrieval or sessions treats it specially.

- **Designation, not name:** `collections.is_default`, with a partial unique index (`ux_collections_default`) so at
  most one row is the default. The migration that introduced it creates it (named "All docs"), so a fresh library and
  every migrated one have exactly one. It can be renamed; deleting it is refused (`DefaultCollectionError`, 409, in
  the CLI too). `CollectionOut.is_default` says which it is.
- **Ordering:** every page of collections lists it first, then newest first (`NEWEST_FIRST`, index
  `ix_collections_is_default_created_at_id`); the CLI's list puts it first, marked "(default)".
- **Automatic membership:** a document is added to it when it first becomes ready, by the ingestion itself
  (`IngestionService.ingest` on success, so the worker and `yada ingest` alike), through
  `CollectionRepository.admit_to_default`: in one transaction, the membership and `documents.default_admitted_at`.
  The mark is set once and never cleared, so admission is idempotent and a document taken out of the default
  collection is never added back by a retry, a re-ingestion or a restart. Only ready documents are admitted (a failed
  ingestion admits nothing; a later successful retry does). Its other memberships are untouched.
- **Migration of an existing library:** the default collection is created and holds every document ready then
  (parsed and embedded, the stored-data rule of ADR 0011), each marked as admitted; existing collections, whatever
  their names, keep their memberships and are never made the default.

## Deferred considerations

These existing limitations are recorded, not addressed. They are to be revisited with a concrete product need.

- **A collection with sessions can't be deleted, and sessions can't be deleted either.** After one investigation, a
  collection stays forever.
- **Only ready documents can join.** A document still processing, or one that failed, must finish first. That
  shapes any upload-into-collection flow.
- **Names aren't unique**, so two collections can share a name.
- **"Ready" means embedded under any spec.** After the embedding model setting changes, member documents stay
  members but can't be searched until they are embedded again.
- **No readiness for investigation.** An empty collection, or one with no searchable document, can still be
  investigated; search then reports that there is nothing to search.
- **Single-document removal.** The API removes one document per request. It has no batch removal.
