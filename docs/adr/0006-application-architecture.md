# ADR 0006: Application architecture — API, background jobs and document events

**Date:** 2026-12-01
**Status:** accepted. Agreed by Praveen, Donna and Mike after two rounds of review; implemented on `design/baseline`
for the first vertical slice (upload and ingestion of documents through the web app).

## Context

Until now YADA has been a command-line tool. The web application needs an API over the existing services, and
some operations (ingesting a document, and later an agentic investigation) take minutes: they must keep running
when the browser closes, and the browser must be able to find out where they are when it comes back.

YADA is a local-first, single-user application, and macOS is the only target platform for now. The design
favours simplicity over speculative extensibility, reuses what exists, and introduces no abstraction without a
concrete need.

## Decision

### Layers

```
app/ (React)  →  packages/core (@yada/core, no React)  →  HTTP /api/v1  →  src/yada/api (FastAPI, thin routers)
                                                                            →  services  →  repositories  →  SQLite + storage
yada worker  →  job queue (SQLite)  →  executor  →  the same services
yada CLI     →  the same services, synchronously
```

- **Services** own the domain: its logic, its state and its events. They do not know whether the CLI, the API or
  the worker called them.
- **The CLI** runs everything synchronously and needs neither the API nor the worker. Its behaviour is unchanged.
- **The API** does short operations in the request and submits long ones as jobs. Routers validate input, call
  services and map `YadaException`s to HTTP responses; they hold no domain logic.

### Background execution

- **Job contract:** operation, resource type, resource ID and operation-specific input (only what the resource
  does not already identify). Ingestion is `ingest` on (`document`, document ID) with no input. Investigation,
  when it comes to the API, will be on (`session`, session ID).
- **Queue:** the `jobs` table in YADA's database, with one class (`JobQueue`) that submits, claims and finishes
  jobs. A job is `queued`, `running`, `succeeded` or `failed`; a failed job records its error.
- **Worker** (`yada worker`): one process, one job at a time. It takes an OS file lock (`<data_dir>/worker.lock`)
  so a second worker refuses to start; the lock dies with the process. It claims the oldest queued job, marks it
  running, hands it to the executor and records success or failure. It knows no domain.
- **Executor:** maps an operation name to the service call that performs it. The only place where jobs meet the
  domain.
- **Interruption:** a job still `running` when the worker starts was interrupted (only one worker can exist), and
  is marked failed. There are no leases, heartbeats, automatic retries or attempt limits. The user retries a failed
  job explicitly, which submits a new job; the job infrastructure imposes no idempotency on services.
- **Operations run in the background:** document ingestion (this milestone) and agentic investigation (later). All
  other operations (collections, listing documents, document content, citations) stay synchronous.

### Events

- Ingestion records its events in `document_events`, following the pattern of `session_events`: an append-only
  log per document, ordered by position, each event a typed object stored as JSON. It is a separate table with its
  own small repository; there is no generic event framework.
- Every event is persisted, with no throttling or filtering at capture. How events are presented is a separate
  concern.
- The stored document data (blocks, units, embeddings) stays authoritative for which processing stages are
  complete. Events describe execution: progress and outcomes. Job state describes background execution only; the
  worker never reads events and services never read jobs. A document's processing status, which combines job state
  and stored data, is a read model defined once, outside the services (ADR 0011).

### API (`/api/v1`, resource-oriented)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/documents` | Upload (multipart) and create a document, then queue its ingestion: `201 Created` |
| GET | `/documents` | A page of the documents with their processing status (`?offset=&limit=`, ADR 0008) |
| GET | `/documents/{id}` | One document and its processing status |
| GET | `/documents/{id}/file` | The original file, unchanged, inline, with byte ranges (ADR 0010) |
| DELETE | `/documents/{id}` | Delete a document |
| POST | `/documents/{id}/ingestion` | Request ingestion, idempotently: a failed document restarts from the beginning (`202 Accepted`); queued or running (`202`) and ready (`200 OK`) are left as they are (ADR 0011) |
| | `/collections…` | Collections and their documents (ADR 0009) |

- Storing the upload and creating the document are synchronous; creating the document and submitting its job are
  one database transaction. Every upload is a new document: no duplicate detection.
- Supported types: PDF, DOCX and Markdown. No application-level size limit.
- Document metadata follows the existing conventions (`source_type` `file`). A browser gives no path, so an
  uploaded document's `location` is its file name.
- Job endpoints are not public. Metadata updates (PUT) are future scope.
- A document cannot be deleted while its ingestion is running; a queued ingestion is cancelled with its document.
  Deleting a document removes it from its collections, which may be left empty. Sessions and their investigation
  histories are kept; their citations of the deleted document no longer resolve. Telling the user which
  collections and investigations are affected, and confirming, are future UI concerns.

### Frontend

- `packages/core` (`@yada/core`): framework-independent TypeScript only — the API client (openapi-fetch), the
  types generated from the API's OpenAPI schema (openapi-typescript), and shared domain types and logic. It must
  not depend on React. Consumed from source as `workspace:*`.
- `app/`: React components, hooks, presentation and interaction. Components use hooks, never the API client. The
  hooks read through TanStack Query (ADR 0012).
- While any ingestion is queued or running, the app asks about once a second whether it still is, and refreshes the
  document lists each time; it stops after one last refresh (ADR 0012). No SSE or WebSockets.

### Development

- One root pnpm workspace and lockfile (`app`, `packages/*`); `app/` stays where it is.
- `make app` starts the API (127.0.0.1:8174), the worker and the web app (localhost:5174). Stopping it, or the
  API or web app exiting, stops all three. A worker that exits unexpectedly leaves the API and web app running, and
  ingestion waits until `make app` is restarted: no automatic restarts, no supervision, and (for this milestone)
  no indication in the app. Each port is fixed and fails if occupied.
- SQLite runs in WAL mode with a busy timeout, so the API reads while the worker writes.

### Collections

Documents exist independently of collections. An upload joins no collection, and there is no Default Collection.
A collection may be empty, however it got there: created without documents, its last document removed, or its last
document deleted. Whether a collection is ready to be investigated is a separate concern.

## Consequences

- One path for ingestion: `IngestionService` runs the steps for the CLI and the worker alike, and records the
  events both ways.
- A worker that is not running leaves jobs queued; nothing is lost, and they run when it starts.
- A crash mid-ingestion leaves a failed job and the steps that completed; a retry clears them and starts again from
  the beginning (ADR 0011).
- Adding investigation to the API is a new operation in the executor and a new event-producing service call; the
  queue and worker do not change.
