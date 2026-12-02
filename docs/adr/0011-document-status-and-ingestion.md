# ADR 0011: Document status and ingestion

**Date:** 2026-12-02
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike while planning the Library view; the status
definition (below) is implemented. The ingestion contract (idempotent requests, clean-slate retry) will be added
here when it is implemented.

## Context

A document's processing status (`queued`, `running`, `ready`, `failed`) is shown everywhere a document is listed,
and the Library will filter documents by it. It was derived in Python, from the latest ingestion job and the stored
data, after a page of documents had been read. Filtering needs the same rule inside SQL, and two derivations of one
rule, one in SQL and one in Python, could drift apart.

The rule cannot rely on an invariant that is not enforced. In particular, nothing prevents a document from having
more than one active job (two retries at the same moment queue two), so "the latest job is active" and "some job is
active" are not the same thing.

## Decision

- **The status is defined once, as one SQL expression** (`processing_status` in `yada.processing_status`):
  - the document's **latest** ingestion job decides while it is active (`queued` or `running`);
  - otherwise the stored data decides: **`ready`** when the document has blocks (parsed) and embeddings under any
    spec (embedded), **`failed`** when it has not.
  - The latest job is the most recently submitted, by `created_at` and then `id`, as `JobQueue.latest` orders
    them. No other job is considered, whatever the combination of jobs, so the rule holds for historical or
    unexpected job histories too.
- **The expression is used for every status**: a single document, a page of documents, and a collection's
  documents (`ProcessingStatuses.of`, one query for a page). Filtering by status will use the same expression in a
  `WHERE` clause. Python no longer derives a status.
- **The details are not part of the rule.** The API adds them to a status it is given: a running ingestion's
  latest progress event, and a failure's reason (the recorded failure, else the job's error, else "the ingestion
  did not finish").
- **Status is a read model, outside the services.** It reads job state and stored data, which ADR 0006 keeps apart
  (services and the worker never read jobs), so it lives in its own module, read by the API.
- **Performance.** Each lookup is served by an existing index (`ix_jobs_resource`, and the indexes that start with
  `document_id` on `blocks` and `unit_embeddings`); the latest-job lookup sorts only one document's few jobs. No
  index or schema change is needed. Measured at 5,000 documents (200,000 blocks and embeddings), a page of 50 or
  200 takes as long as before (about 3 ms and 7 ms), and all 5,000 statuses are evaluated in about 5 ms.

## Consequences

- One rule, so a filtered list and the statuses it shows cannot disagree in how they are worked out.
- The API's responses are unchanged: before this change, the API's output and the previous derivation were compared
  over every job history of up to three jobs, against every data state, with no difference.
- Readiness for collection membership (`CollectionService`) is checked separately: it concerns the stored data only
  and reports why each document is unavailable; it does not decide a status.
