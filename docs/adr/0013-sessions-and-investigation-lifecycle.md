# ADR 0013: Sessions and the investigation lifecycle

**Date:** 2026-12-03
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike, question by question (Q1–Q14) and step by
step (S1–S7); implemented on `design/baseline` for the backend. Title generation (S8) is deferred until Settings exist
(below). Amended 2026-12-04: the transparency principle, and a turn's analysis details (B2–B6), agreed the same way.
The TypeScript core is in place; the Sessions UI is in progress.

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

### Transparency (2026-12-04)

The answer is one outcome of an analysis; the analysis itself is part of what YADA offers. A person should be able to
see what information was made available to the model, which documents were examined and to what extent, what the
analysis did, what evidence the answer cites, what limits, failures or interruptions occurred, and what it consumed,
so that they can judge for themselves how much confidence an answer deserves, even when that makes YADA's results
look less impressive.

- **Substantiated, not more.** Transparency means exposing what the record substantiates. Nothing is estimated,
  inferred or invented to fill a gap; what is not recorded is said not to be.
- **Observed, not inferred.** That content was presented to the model is an observable fact. Whether the model read
  it closely, understood it, considered it or was influenced by it is not, and the wording never implies it
  (presented, not read or used).
- **No proxies for quality.** Coverage, citation validity and resource consumption are separate signals, each
  meaning only what it measures. Comprehensive coverage does not make an answer correct; valid citations do not make
  an analysis comprehensive. None is presented as a measure of the answer's quality.
- **User-facing words.** People read of analysing and analyses (British English); the code, the API's fields, the
  schema and the agent's prompts keep "investigation".

### A turn's analysis in detail (`GET /sessions/{id}/turns/{number}/details`)

Fetched on demand (the conversation stays as it is), and derived on request from the session's log and the content it
names as stored now (`yada.agent.details`): no migration, nothing stored, no new dependency. It reuses the
conversation's derivations (state, reason, activity wording, sources), so the two cannot disagree. A turn still being
analysed is read as far as it is recorded; `404` for an unknown session or turn, `409` for a log this version cannot
read.

- **Timing.** `started_at` and `last_activity_at` are when the turn's first and last events were recorded;
  `elapsed_seconds` is the wall-clock time between them, **including any time the turn waited between runs** (paused,
  or interrupted, until resumed). Working time is not derived: a resumed run records nothing when it begins (its
  first event is the reply to its first model call), and an interrupted run nothing when it stops; gaps cannot tell
  idle time from work (a single model call or curation took up to 8.8 minutes on the benchmark library). Events are
  recorded at the time of the append that wrote them (the lease check's clock).
- **Pauses.** Each `TurnPaused`, when, and why (the reasons the conversation gives). An interruption resumed since is
  not recorded: only a turn interrupted now says so (its state).
- **Models.** Every model that served the turn, attributed by identity and role: `analysing` (each response's
  recorded provider, name and revision; `count`: its responses) and `curating` (the curator, recorded by name alone;
  `count`: its curations, each of which may make several model calls that are not counted). Tokens are as each
  provider reported them, summed over the calls that reported them (`null` when none did). A turn can be resumed
  with another model (the worker and the CLI use the model configured when they started); this stays allowed and is
  shown, never hidden behind a single model. A response that could not be used records neither its model nor its
  tokens: it is counted apart (`unusable_responses`).
- **Activity.** The conversation's steps, each with when it was recorded and what can be counted of it: the passages
  (FEUs) a search or listing returned for the first time in the turn, and of how many documents (`retrieved`); a
  curation's sizes (entries drawn on and available, condensations, estimated tokens, seconds). Added to them: each
  pause, each curation that failed (the context was shortened instead), and each change of the analysing model.
- **Documents presented.** The documents whose content was presented to the model during the turn, across all its
  runs (resumes included), and not earlier turns': the turn's own record of what was shown (`InvestigationMemory`,
  replayed as a run replays it). It is not the documents examined in any wider sense: a collection-wide search that
  returned nothing from a document says nothing about it, so documents with nothing presented are not listed, and the
  collection's membership at the time is not recorded (only its name and size).
- **How much was presented.** Measured in **content blocks** (every block but section headings) against the document
  as stored now (`CoverageService`), per document and per top-level section: **presented in full** (all of its
  content, at least once), **presented in part** (some of it: a search hit, a preview, a read cut short; when a tool
  cannot tell, in part), **not presented**, and **unavailable** (content YADA cannot retrieve from the format, never
  presented). Full and part stay apart, never combined into one percentage; unavailable blocks are outside any
  denominator. Blocks are counted, not words: a caption weighs as much as a long paragraph. Coverage is an
  observation of what was presented, not a measure of the analysis's quality.
- **Earlier context.** Earlier turns are given to the model whole while they fit its context, but what each call's
  context held is not recorded, so content earlier turns carried into this turn's history is **not counted** as
  presented in this turn. Content shown again by the event tools, or by a curated history (in part when condensed),
  is, as the turn's own record counts it.
- **Sources.** The conversation's, each with whether any of it was presented during this turn: an answer can cite a
  passage presented in an earlier turn. A source names where its content is (document, pages, section, blocks), for
  the document viewer to show; its text is not read or excerpted (excerpts were dropped on 2026-12-04: the viewer
  shows the passage itself, in place). The documents cited are the sources' documents; validation and warnings are
  the conversation's.
- **What cannot be read now** (a deleted document, a document processed again since its blocks were shown) is marked
  so where it is used: a source unavailable, a document unmeasured, a name or heading unknown. The rest of the
  details are returned. Nothing in the details is read from a document's stored source, so a missing source file
  changes none of them; the viewer says so when it cannot show one.
- **Not shown**, as in the conversation: the model's reasoning, its notes, raw tool arguments and results, model error
  text, and each call's budget.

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
| GET | `/sessions/{id}/turns/{number}/details` | One turn's analysis in detail, derived on request |
| POST | `/sessions/{id}/turns` | Ask a question (`202`) |
| POST | `/sessions/{id}/resume` | Resume (`202`) |
| POST | `/sessions/{id}/stop` | Stop (`202`) |

Errors: `404` for an unknown session (or turn); `409` for a conflict with its state (busy, unfinished turn, nothing to
resume or stop, collection without documents, a log this version cannot read); `422` for invalid input (a blank
question, a title outside the rule, a cursor outside the log); `503` when the model configuration has a known error
(nothing is queued).

### Deferred: title generation (S8)

Generating a title from the first question is agreed (Q13): synchronous and best-effort, inside the worker's first
analysis job and before it, only while the title is still `Session N`, with a bounded timeout, a conditional write
(a person's title always wins) and the analysis continuing whatever happens. It is **deferred until Settings exist**:
which model generates titles, and how changed settings reach the worker, are decided there. Until then sessions keep
`Session N` unless renamed. Sessions from before generation keep their sequential titles (Q14).

### Deferred: resume events (backlog)

A resumed run records nothing when it begins, so a turn's runs, and the interruptions it was resumed from, cannot be
told apart in its log (the details give elapsed time, not working time, and only a current interruption). Recording
an explicit event when a run resumes (a meaningful step of the analysis's lifecycle) would make both observable. It is
**on the backlog**, not in this scope: older logs would not have it, and the details would say so.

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
- **Missing document storage** no longer affects a conversation or its progress (2026-12-04): sections are named from
  their stored headings ([ADR 0014](0014-structural-metadata-is-stored.md)). A turn's details mark the cited text that
  cannot be read; a heading not known is `null`.
- **Analysis details** say only what the log substantiates: elapsed time includes waits between runs; past
  interruptions, and what each call's context held, are not recorded; coverage counts blocks, not words; a curator's
  own model calls are not counted; an unusable response's model and tokens are unknown. Each is stated with the
  figure it qualifies (above).

## Consequences

- The CLI and the worker share one path (`SessionService`), and the agent's recording and resuming are unchanged:
  stopping is one more reason a turn pauses.
- The API's session state is a read of the latest job and the log; there is nothing to keep in step.
- Adding title generation (S8) needs no change to the lifecycle: it is a step of the first job.
