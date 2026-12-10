# ADR 0006: Application architecture — API, background jobs and document events

**Date:** 2026-12-01
**Status:** accepted. Agreed by Praveen, Donna and Mike after two rounds of review; implemented on `design/baseline`
for the first vertical slice (upload and ingestion of documents through the web app). **Amended 2026-12-03** for
investigation through the API (ADR 0013): separate `ask` and `resume` operations on sessions, stopping a job on
request (`cancelled`, `stop_requested_at`), and claiming only jobs still queued.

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
  does not already identify). Ingestion is `ingest` on (`document`, document ID) with no input. Investigation is two
  operations on (`session`, session ID): `ask`, with the question and the turn it is to become, and `resume`, with the
  turn it continues (ADR 0013).
- **Queue:** the `jobs` table in YADA's database, with one class (`JobQueue`) that submits, claims and finishes
  jobs. A job is `queued`, `running`, `succeeded` or `failed`, or `cancelled` (stopped on request before it ran, and
  kept); a failed job records its error. A job asked to stop records when (`stop_requested_at`): a queued one is
  cancelled, a running one stops where its operation can (for an investigation, before its next model or tool call).
- **Worker** (`yada worker`): one process, one job at a time. It takes an OS file lock (`<data_dir>/worker.lock`)
  so a second worker refuses to start; the lock dies with the process. It claims the oldest queued job, marks it
  running (only if it is still queued: one cancelled meanwhile is skipped), hands it to the executor and records
  success or failure. It knows no domain.
- **Executor:** maps an operation name to the service call that performs it. The only place where jobs meet the
  domain.
- **Interruption:** a job still `running` when the worker starts was interrupted (only one worker can exist), and
  is marked failed. Jobs have no leases, heartbeats, automatic retries or attempt limits (a session's lease is the
  session service's own, as for the CLI). The user retries a failed job explicitly, which submits a new job; the job
  infrastructure imposes no idempotency on services.
- **Operations run in the background:** document ingestion and agentic investigation (asking and resuming). All
  other operations (collections, sessions, listing documents, document content, citations, conversations) stay
  synchronous.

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
| | `/sessions…` | Sessions, asking, resuming, stopping, following and reading an investigation (ADR 0013) |

- Storing the upload and creating the document are synchronous; creating the document and submitting its job are
  one database transaction. Every upload is a new document: no duplicate detection.
- Supported types: PDF, DOCX and Markdown. No application-level size limit.
- Document metadata follows the existing conventions (`source_type` `file`). A browser gives no path, so an
  uploaded document's `location` is its file name.
- Job endpoints are not public: a session shows its latest job as its `investigation`. Metadata updates (PUT) are
  future scope.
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
  document lists each time; it stops after one last refresh (ADR 0012). A running investigation is followed the same
  way, from a cursor in its log (ADR 0013). No SSE or WebSockets.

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
- Adding investigation to the API was two operations in the executor over the existing session service; the queue
  and worker changed only to cancel a job, record a stop request, and claim only jobs still queued (ADR 0013).
  Services still never read jobs: the API and the executor combine a session's latest job with its log.
