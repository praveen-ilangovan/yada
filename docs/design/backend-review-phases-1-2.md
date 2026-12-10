# Backend review against Phases 1 and 2

> **2026-12-01:** the Phase 1 gaps (API, background worker, saved ingestion status, document listing and deletion,
> SQLite WAL) are addressed by [ADR 0006](../adr/0006-application-architecture.md). Duplicates are deliberately not
> detected, and there is no Default Collection.

Reviewed on 2026-11-30 against `main` at `3a4b711` (v0.1.0). This review records findings only. Architecture and design decisions are still to be discussed.

## Phase 1: ingestion experience

| Need | What exists now | What's missing |
|---|---|---|
| Upload a document | `yada ingest <path>` (`src/yada/cli.py`) runs store → parse → build units and index → embed | Only a command line; there's no server or API |
| Real stages and progress | A progress callback, independent of any display (`src/yada/progress.py`), with these stages: STORE, LOAD_PARSER, EXTRACT_TEXT and ANALYSE_LAYOUT (counted in pages), PARSE, BUILD_UNITS, EMBED (counted in units), PERSIST, REUSE | Progress events aren't saved anywhere |
| Keep ingesting after the UI closes | Each step commits in one transaction and won't run twice; stored embeddings are reused | Everything runs inside the CLI process; there's no background worker, queue or daemon |
| Restore status on reopen | Status can only be inferred from which rows exist (blocks, units, embeddings), as `CollectionService.availability` does | No saved ingestion status or job record |
| Default Collection gets the first document | Collections exist | No default collection exists in code or docs; a collection must hold at least one document |
| Recover from a failure | The CLI prints the document ID and the command to continue with | A parse failure has no retry; ingesting again creates a second document |

## Phase 2: documents and collections

**Collections** (`src/yada/services/collection_service.py`)
- Operations that exist: create, get, list (with document counts), list members, add, remove, delete, and "which collections is this document in".
- A document can belong to many collections.
- Rules already enforced:
  - a collection can't be empty;
  - only parsed and embedded documents can join;
  - a collection that has sessions can't be deleted;
  - names don't have to be unique.
- Missing: renaming, at any layer.

**Documents**
- Exists: create, and get one document.
- Missing:
  - listing documents;
  - deleting a document (the database's foreign keys and the FTS trigger would cascade the deletion, but no repository, service or command does it, and document storage has no delete);
  - a display name (only the original path, `location`, is stored);
  - a content hash, so the same file ingested twice becomes two documents.

## Running a UI alongside ingestion

- SQLite is used without WAL mode, `busy_timeout` or retries on "database is locked".
- Building units and the FTS index is one long transaction.
- An interface reading the database while ingestion writes to it could hit lock errors.

## Already relevant to Phase 4

- PDF blocks record pages and character offsets in the PyMuPDF block text.
- Units record spans of the form `[block_id, start, end, pages]`.
- There are no bounding boxes on blocks, and the code marks the source-location format as provisional.
- Nothing serves the stored original files to a viewer yet.

## Questions for discussion

1. Default Collection vs the rule that a collection can't be empty: create the collection after the first document succeeds, or change the rule?
2. Background ingestion: a separate process, a local server with workers, or something else? This decides how status is saved and restored.
3. Duplicates: should a second copy of the same file be detected?
4. Platform: desktop app or local web app? This affects the backend's shape and the design system's components.
