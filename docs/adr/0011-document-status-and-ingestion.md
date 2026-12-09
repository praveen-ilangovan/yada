# ADR 0011: Document status and ingestion

**Date:** 2026-12-02
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike while planning the Library view; the status
definition and the ingestion contract (below) are implemented.

## Context

A document's processing status (`queued`, `running`, `ready`, `failed`) is shown everywhere a document is listed,
and the Library will filter documents by it. It was derived in Python, from the latest ingestion job and the stored
data, after a page of documents had been read. Filtering needs the same rule inside SQL, and two derivations of one
rule, one in SQL and one in Python, could drift apart.

The rule cannot rely on an invariant that is not enforced. In particular, nothing prevents a document from having
more than one active job (two retries at the same moment queue two), so "the latest job is active" and "some job is
active" are not the same thing.

## Decision

### Status

- **The status is defined once, as one SQL expression** (`processing_status` in `yada.processing_status`):
  - the document's **latest** ingestion job decides while it is active (`queued` or `running`);
  - otherwise the stored data decides: **`ready`** when the document has blocks (parsed) and embeddings under any
    spec (embedded), **`failed`** when it has not.
  - The latest job is the most recently submitted, by `created_at` and then `id`, as `JobQueue.latest` orders
    them. No other job is considered, whatever the combination of jobs, so the rule holds for historical or
    unexpected job histories too.
- **The expression is used for every status**: a single document, a page of documents, and a collection's
  documents (`ProcessingStatuses.of`, one query for a page). Python no longer derives a status.
- **Filtering uses it too.** `GET /documents?status=…` (repeatable: `?status=queued&status=running`) lists only the
  documents with one of the given statuses, newest first as always, and `total` counts them. The list is read by
  the read model (`ProcessingStatuses.page`): one read transaction selects each document with its status and
  filters on the same expression, so a filtered page never shows a status its filter excluded.
- **The details are not part of the rule.** The API adds them to a status it is given: a running ingestion's
  latest progress event, and a failure's reason (the recorded failure, else the job's error, else "the ingestion
  did not finish").
- **Status is a read model, outside the services.** It reads job state and stored data, which ADR 0006 keeps apart
  (services and the worker never read jobs), so it lives in its own module, read by the API.
- **Performance.** Each lookup is served by an existing index (`ix_jobs_resource`, and the indexes that start with
  `document_id` on `blocks` and `unit_embeddings`); the latest-job lookup sorts only one document's few jobs. No
  index or schema change is needed. Measured at 5,000 documents (200,000 blocks and embeddings), an unfiltered page
  of 50 or 200 takes as long as before (about 3 ms and 7 ms). A filtered page evaluates every document's status,
  for its count and to find its page: about 25–30 ms at 5,000 documents, growing with the library. That is fine for
  YADA today; if it ever matters, the filter for active statuses can start from the jobs instead.

### Requesting ingestion

- **Idempotent, by document ID** (`POST /documents/{id}/ingestion`, `IngestionRequests` in `yada.executor`):

  | Status | Request |
  |---|---|
  | `queued`, `running` | nothing is done (`202 Accepted`) |
  | `ready` | nothing is done (`200 OK`) |
  | `failed` | a clean-slate restart (`202 Accepted`) |

  It never answers `409` for ingestion. Reprocessing a ready document is a separate operation, to be designed if
  needed.
- **A restart starts from the beginning.** Everything earlier runs stored is deleted (blocks, units and their
  config, embeddings; the lexical index follows the units), and a new job is queued; the worker then runs every
  step. Nothing partial is reused. The document, its ID, its source file and its collection memberships are kept
  (a failed document has none: only ready documents join collections, and a ready document never becomes failed).
- **The event log is kept whole.** A restart appends `IngestionRestarted`, so the events after it belong to the new
  attempt: an earlier attempt's progress or failure is never shown for the new one (e.g. a new run interrupted
  before it records anything shows the job's own error).
- **Never two active jobs.** The decision, the deletions, the event and the job are one transaction, which first
  writes the document's row: on SQLite this takes the single writer lock, on PostgreSQL a row lock, so requests for
  the same document run one after the other and each sees what the one before committed. A document with any
  active job is never restarted, even one whose active job is older than its latest (a history from before this
  rule). An upload creates its document and its one job together, as before. No schema change or extra
  infrastructure is needed.

### Joining the default collection (amended 2026-12-10)

An ingestion that succeeds adds its document to the library's default collection the first time it does (ADR 0009,
"The default collection"), just before `IngestionSucceeded` is recorded, so a document shown as ready is already in
it. A failed ingestion adds nothing.

## Consequences

- One rule, so a filtered list and the statuses it shows cannot disagree in how they are worked out.
- Defining the status once left the API's responses unchanged: they were compared with the previous derivation over
  every job history of up to three jobs, against every data state, with no difference.
- The CLI's `yada units` and `yada embed` still act on a document directly, not through jobs; they are developer
  tools outside this contract.
- Readiness for collection membership (`CollectionService`) is checked separately: it concerns the stored data only
  and reports why each document is unavailable; it does not decide a status.
