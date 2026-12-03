# ADR 0013: Sessions and the investigation lifecycle

**Date:** 2026-12-03
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike, question by question (Q1–Q14) and step by
step (S1–S7); implemented on `design/baseline` for the backend. Title generation (S8) is deferred until Settings exist
(below). The TypeScript core and the Sessions UI are next.

## Context

A session is a conversational investigation of one collection (product decision of 2026-11-27): each question is a
turn the agent investigates, and everything a turn does is appended to the session's event log, which is the record.
The CLI has run sessions synchronously since v0.1. The web application needs to list sessions, name them, ask and
resume through the background worker (ADR 0006), follow a running investigation, stop it, and read its conversation,
without changing how the agent records or resumes a turn.

## Decision

### What a session is

- **Identity.** Every session has a number, given in creation order and never reused (`session_numbers` keeps the
  last one given), and a title: `Session N` at first (`sequential`), a person's title (`manual`), or a generated one
  (`generated`, only ever replacing `Session N`; see S8 below). Titles follow the rule for names: 3 to 100
  characters once trimmed; they may repeat.
- **Activity.** `last_active_at` is set when a session is created and when a question or a resume of it is
  accepted, never when it runs, is read or renamed; sessions are listed most recently active first. Empty sessions
  are valid, and are never cleaned up.
- **Eligibility.** Only a collection with documents can be investigated: creating a session, asking and resuming
  are refused (409) otherwise, and `GET /collections?eligible=true` lists those that can be.
- **Deletion** removes the session, its log and its jobs, never its collection or documents. It is refused (409)
  while a question or resume of it is queued or running, or a run holds its lease; one statement decides.

### Two records, kept apart

- **The event log** (`session_events`) records what the investigation did: turns, answers, keys, activity. It is the
  only record of the conversation, and it is never rewritten.
- **The jobs** (`jobs`, ADR 0006) record execution: whether a question or resume was queued, ran, succeeded, failed
  or was cancelled, and why. A job's status never says how its turn ended: a turn that paused at a limit, or was
  stopped, was investigated, and its job `succeeded`.
- **Nothing else is stored.** A session's state in the app is derived from the two: its latest job (the
  `investigation` on every session the API returns) and its log (the conversation).

### Asking and resuming (`ask` and `resume` on (`session`, ID))

- **Accepted in one transaction** (`Investigations` in `yada.executor`) that locks the session's row by writing it
  first, then requires: the session exists; it is not already being investigated (no job of it queued or running,
  and no run holding its lease); its collection has documents; its log is readable; the request fits its turns; and
  the model configuration has no known error (checked without contacting anything). Then the session is active and
  the job is queued. Requests for one session therefore run one after the other, and a session never has two active
  jobs.
- **Ask**: a non-blank question, while no turn is unfinished. **Resume**: continues the unfinished turn (paused or
  interrupted) from its log; with none, asks again the latest question whose turn never began; with neither, there
  is nothing to resume (409).
- **The worker** runs them with `SessionService.ask` and `resume`, as the CLI does, under the session's lease, with
  activity already recorded.
- **A question whose turn never began** (its job failed, or was stopped, before `TurnStarted`) is kept by its job
  alone: it is shown as `unstarted_question`, never written into the log, and resuming asks it again as a new job.
  Whether a turn began is read from the log, never stored.
- **Failures and interruption.** A job that fails, or whose worker is stopped, is marked failed; one left running by
  a killed worker is failed when the next worker starts. Nothing is resumed automatically: the person resumes. The
  worker's lock (one worker), the one-active-job rule, the lease checked with every event written, and turn state read
  from the log together keep a turn from being run twice.

### Following an investigation

- `GET /sessions/{id}/conversation` returns the turns and a `cursor`: how many events of the log they came from.
- `GET /sessions/{id}/progress?cursor=N` returns what the log recorded from `N` on, as updates (`started`,
  `activity`, `paused`, `finished`), each at the position of the event that recorded it, in the conversation's words;
  the latest investigation, read before the log; and the cursor to ask from next. A cursor outside the log is refused
  (422).
- **Nothing is missed or repeated.** Positions are consecutive and only appended, by one lease holder at a time; a
  reader asking from a cursor gets each update once. Once the investigation is no longer queued or running, all its
  updates are in, and the client reads the conversation once more for the answer.
- **Cheap while it runs.** With nothing new, only the log's length is read. With new events, the cursor's turn is
  read, with only the earlier turns' events that assign keys (activity names what they name). While a job is active
  the log is known to be readable; otherwise it is read whole and validated, as the conversation is. No cache,
  snapshot or index was added.
- Polling, about once a second while the investigation is active, as for ingestion (ADR 0012). No SSE or
  WebSockets.

### Stopping (`POST /sessions/{id}/stop`)

- **A queued job is cancelled** (`cancelled`, kept, never run): a question keeps its question to resume.
- **A running job is asked to stop** (`stop_requested_at`). The agent checks before each model call, again once
  that call's context is prepared (after any curation), and before each tool call; what it started (a model call, a
  tool call, curation) is finished and recorded first, and a final answer already given finishes the turn. Then the
  turn pauses as `stopped`, and resume continues it from the log like any pause: completed tool calls are not made
  again.
- Asking again while a run is stopping changes nothing; with nothing queued or running, it is refused (409). "Stopping"
  is a running job with `stop_requested_at` set; nothing more is stored. A resume is a new job, with no stop request.
- The worker claims only jobs still queued, so a job cancelled while it is being claimed never runs.

### Reading a conversation

- Each turn's question, state (`finished`, `paused` with why, `interrupted`), answer, citations as the answer gives
  them, the sources they resolve to (the evidence's ID, a block's or an FEU's, with its document, pages and section,
  for the app to group by document), validation and activity. Activity is told in words from the events: queries and the names of documents and sections, never the
  model's reasoning, raw arguments or tool results, and no extra model calls.
- A source whose document was deleted is kept, marked unavailable. A log this version cannot read (recorded before
  keys had entities) is refused as a whole (409) and kept as it is: there are no legacy decoders.

### API (`/api/v1/sessions`)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/sessions` | Create a session of a collection with documents (`201`) |
| GET | `/sessions` | A page of sessions, most recently active first, each with its latest investigation |
| GET | `/sessions/{id}` | One session |
| PATCH | `/sessions/{id}` | Rename it (not activity) |
| DELETE | `/sessions/{id}` | Delete it and its history (`204`; `409` while it is being investigated) |
| GET | `/sessions/{id}/conversation` | Its conversation, and the cursor to follow it from |
| GET | `/sessions/{id}/progress?cursor=N` | What its log recorded from the cursor on |
| POST | `/sessions/{id}/turns` | Ask a question (`202`) |
| POST | `/sessions/{id}/resume` | Resume (`202`) |
| POST | `/sessions/{id}/stop` | Stop (`202`) |

Errors: `404` for an unknown session; `409` for a conflict with its state (busy, unfinished turn, nothing to resume
or stop, collection without documents, a log this version cannot read); `422` for invalid input (a blank question, a
title outside the rule, a cursor outside the log); `503` when the model configuration has a known error (nothing is
queued).

### Deferred: title generation (S8)

Generating a title from the first question is agreed (Q13): synchronous and best-effort, inside the worker's first
analysis job and before it, only while the title is still `Session N`, with a bounded timeout, a conditional write
(a person's title always wins) and the analysis continuing whatever happens. It is **deferred until Settings exist**:
which model generates titles, and how changed settings reach the worker, are decided there. Until then sessions keep
`Session N` unless renamed. Sessions from before generation keep their sequential titles (Q14).

## Limitations (accepted)

- **The CLI is not coordinated with jobs.** It runs a session directly under its lease: requests are refused (409)
  while a CLI run holds it, but the CLI does not see queued jobs, so a CLI run while a job is queued can make that job
  fail (an unfinished turn). The API cannot stop a CLI run (Ctrl-C does).
- **Settings are read per process.** The API checks the model configuration it was started with; the worker runs
  with its own. How changed settings reach the worker is decided with Settings.
- **A hung worker** keeps its lock and its job: the session stays busy until the process is stopped. Nothing runs
  twice, and nothing recovers by itself.
- **Stopping waits for work in progress**: at most one model call (up to the provider's timeout) or one tool call.
- **Historical sessions** recorded before keys had entities cannot be read (409); they are kept, never rewritten.
- **Missing document storage** fails a conversation (500) instead of marking its sources unavailable: recorded in
  [known issues](../known-issues.md). Following progress is not affected.

## Consequences

- The CLI and the worker share one path (`SessionService`), and the agent's recording and resuming are unchanged:
  stopping is one more reason a turn pauses.
- The API's session state is a read of the latest job and the log; there is nothing to keep in step.
- Adding title generation (S8) needs no change to the lifecycle: it is a step of the first job.
