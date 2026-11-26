# Agent tooling review against the benchmark questions (2026-11-25)

**Review only:** no strategies are designed per question and nothing is implemented. Lexical search is out of
scope. The review covers the five questions with verified ground truth (W3, R4, M4, X3, U4); the request mentioned
six, but only these five have ground truth.

It is based on:
- the current agent: six tools, uncommitted;
- `settings.py`;
- `agent/context.py`;
- the run-001 and run-002-w3 traces.

## The agent today

- **Tools:** `search_passages` returns the top 5 matches across the collection; the other five are
  `outline_document`, `find_section`, `navigate`, `read_section` and `read_from`.
- **Fixed budgets** (from settings, not chosen by the model):
  - 8 model calls per run;
  - 5 search results;
  - 6,000 characters per read;
  - a 32K context.
- **Pausing and resuming:** a run pauses at the step limit, and the benchmark runner resumes it up to 3 times.
- **Compaction:** under context pressure, older tool results are replaced by one-line stubs that keep only their
  keys.
- **Records:** the event log and the reference registry record everything shown. The model sees none of this as
  coverage.
- **Findings** exist only in the final answer.

## How much reading the questions involve

The five documents involved total about 5.4 million characters, roughly 1.35 million tokens. The table counts reads
at the current 6,000 characters each.

| Question | Material that must be examined | Reads (approx.) | Whole document |
|---|---|---|---|
| U4 | Russell, Ch. II | 3 | Russell: 44 reads |
| R4 | Russell, Chs. VI-XI | 15 | 44 |
| M4 | Mill, Chs. 1, 4, 5 | 25-30 | Mill: 48 |
| X3 | All of Loper Bright (its citations of No. 78 can only be found by reading, since lexical search is out of scope), plus Federalist 78 | about 47 | Loper Bright: 43; Federalist: 193 |
| W3 | Four episodes spread across War and Peace (Books Three, Six, Ten-Twelve) | 15-25, if located by structure | War and Peace: about 570 |

The 32K context holds about 15 reads at once; anything earlier is compacted to stubs.

- **U4 and R4** fit in one context.
- **M4 and X3** need two to four contexts' worth.
- **Reading W3's whole document** needs about 40 contexts.

Whole-document reading is therefore possible only if what was learnt survives compaction. Today it does not: a stub
keeps keys, not content or conclusions.

## Findings by area

### 1. Discovering and navigating material: adequate, with small gaps

The new tools cover the structure: a complete, paged outline, lookup by heading or position, parent, children and
siblings, and reading across section boundaries.

Gaps:
- **Unknown arguments are silently ignored.** Every R4 and W3 search passed `document`, and the tool dropped it
  without saying so. The tool contract should reject unknown arguments, so the model learns that they have no
  effect.
- **Search cannot be narrowed or paged.** It searches the whole collection only, returns at most 5 results, has no
  "next 5", and does not exclude passages already seen.
- **The document list gives only file names.** It shows no size (pages, sections, characters), so the model cannot
  judge what a document will cost to read before committing to it.
- **The parse is flat in War and Peace.** Its books and chapters are at the same level, so `navigate` from a chapter
  cannot reach its book, and passage labels say "Chapter III" with no book. The pages and outline positions are
  shown, which partly compensates. Fixing the parse is out of scope.

### 2. Reading complete documents and context: possible in principle, not in practice

`read_from` can read a whole document part by part. What stops it:
- **Steps:** 8 model calls per run, with 3 resumes in the runner. U4 and R4 fit; M4 and X3 are marginal; whole
  documents do not fit.
- **Read size is fixed** at 6,000 characters, so the model cannot take bigger bites where it needs to.
- **Compaction discards what was read,** with no record of what was learnt from it (section 3).
- **Throughput** *(estimate, unmeasured)*. Reading all of War and Peace in the main loop resends about 25K tokens
  of context on every step: roughly 140 steps and 3.5 million prompt tokens, which is hours on this Mac.

### 3. Recording and retrieving findings: missing

There is nowhere to put an intermediate finding.
- The model's conclusions live only in its reasoning, and only the last message keeps its reasoning (U4's
  diagnosis).
- Tool results are compacted to keys.
- Finalisation sees whatever context is left.

So the longer the investigation, the less of it the final answer can draw on. This is the gap the plan named:
distinguishing content presented to the model from evidence retained for final reasoning.

### 4. Tracking what has been examined: missing for the model

YADA already knows every block shown (the registry) and every read cursor. The model is told none of it:
- which documents and sections it has read, and how far;
- which passages it saw only as a search snippet and which it read in context;
- what remains unread.

Without this, exhaustive examination cannot be steered or finished, and nothing tells the model that its evidence
covers only part of the material.

### 5. Knowing whether an investigation is complete: missing

Completion is the model's unprompted judgement. Nothing records:
- the parts of the question still to be answered;
- which parts have evidence;
- which have been searched for without success.

Finalisation is not checked against any of these. In run-002-w3 the agent stopped after 4 of 8 steps with two of
its four parts supported only by misattributed passages.

## Missing capabilities

### Essential: without these, a thorough or exhaustive investigation is not possible

1. **Working notes (an evidence ledger).**
   - The model records findings as it goes. Each finding is a statement with the `S#` passages that support it,
     plus an optional status (established, tentative, contradicted).
   - Notes are kept in the event log, so they survive compaction, pausing and resuming.
   - They are always shown in the working context (compactly) and given to finalisation.
   - YADA validates the cited keys when a note is recorded, as it does for final citations.
2. **Open questions.**
   - The model records the parts of the question it still has to answer, marks each as resolved by notes or as
     "searched, not found", and sees the list each step.
   - This is the basis for knowing when to stop. It is general, not question-specific: the model writes the items.
3. **Coverage shown to the model.**
   - From the registry and cursors: per document, which sections or pages have been read in context, how much is
     read and how much remains (for example "D2: Chs. I-VII read (41%); VIII-XV unread"), and where reading
     stopped.
   - It distinguishes read in context from seen in a search snippet.
   - It is available as a tool, and as a short summary in the working context.
4. **A completion check before finalising.**
   - When the model drafts, the harness shows its open questions and coverage and asks it to confirm or continue.
   - This is not automatic judgement: only a moment where the incompleteness is visible.
   - A step budget remains the hard stop.
5. **Budgets that allow exhaustive reading.**
   - Step and read-size limits set to match the material, rather than fixed at 8 steps and 6,000 characters.
   - The model chooses the read size within a cap.
   - A total budget (tokens or time) is the guard against runaway runs.
6. **Strict tool arguments.**
   - Unknown or invalid arguments are rejected with an error, not ignored. This is small, but the model is
     reasoning from false assumptions today.

### Optional: improve efficiency or quality, but do not block thoroughness

- **Scoped and paged search:** within a document or section; more results, or the next page; excluding passages
  already seen. This would reduce reading, but structure and exhaustive reading can substitute for it.
- **Document sizes in the document list** (pages, sections, characters), for planning.
- **Delegated scanning** for whole-document reads.
  - YADA reads a document chunk by chunk, each in a fresh small context, with a model call that extracts relevant
    notes for a stated purpose; the main investigation receives the notes and the coverage.
  - This is the practical route to reading the whole corpus on local hardware: each chunk is processed once,
    rather than resent with the whole context. It belongs with the investigation-strategy work, and depends on
    items 1 and 3.
- **Book or part context in passage labels** where the parse has it (it does not, for War and Peace).
- **Readable tables and figures.** None of the five questions needs them.

## Recommendations

1. **Implement essential items 1-4 together**, as one evidence-and-coverage layer in the harness, plus 5-6.
   - Most of the data already exists (event log, registry, cursors). What is missing is giving it to the model and
     carrying findings through compaction to finalisation.
   - This matches steps 2 and 3 of the 2026-11-25 plan.
2. **Benchmark the three new local models after that layer exists, not before.**
   - With today's tools, a stronger model may reason better, but it still cannot retain evidence or see coverage
     across a long investigation.
   - The comparison would mostly measure context limits, not the models.
   - A quick run on today's tools is still useful as a second baseline, to separate the model effect from the
     tooling effect.
3. **Treat delegated scanning as the first optional item.** It is what makes "read the whole corpus" practical,
   and it should be designed with the investigation strategies rather than added as a tool on its own.
4. **Keep the tools general.** Every item above applies to any question and document. None encodes a question's
   answer path.
