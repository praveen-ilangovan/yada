# The curator's responsibility, and whether condensation is necessary

For discussion, 2026-12-19. No prompt, code or experiment changed.

**Sources:**
- **Code:** `src/yada/agent/curation.py`, `harness.py` (`fitted`, `curate`), `context.py`, `compaction.py`,
  `results.py`, `eventlog.py`.
- **Design records:** ADR 0002 (context curator) and ADR 0004 (context-management workflow).
- **Limitations register:** `docs/agent-limitations.md` (AL-01, AL-27).
- **Traces:** the 42 curations of [`FINDINGS.md`](FINDINGS.md).

**Labels:**
- **[B]** existing behaviour;
- **[A]** architectural intent, as recorded;
- **[V]** my assessment.

## Your understanding against the current design

| Your understanding | Current design |
|---|---|
| The curator manages context; it does not investigate or conclude | **Partly.** Selection is framed as context management. Condensation is framed only as reduction to a budget. Nothing forbids conclusions, and the traces show them. |
| Identify relevant information | **Yes**, by selecting complete events by key. |
| Retain as much as possible, in original form, within the budget | **Only when the selection already fits.** Otherwise everything selected is condensed, and in practice to about 3% of the budget. |
| Preserve evidence, citation keys, reasoning and relationships | **Not asked for.** Keys survive only when the content passes through unchanged. ADR 0002 §11: omitting identifiers "is not a failure in itself". |
| Tell the investigator what relevant information was not retained, and how to get it | **No.** It gets a generic notice and the list of events the history was *drawn from*. Nothing names relevant content that was left out. |
| The investigator interprets, directs and answers | **Yes**, by design. In practice the condenser often hands over an answer. |

## 1. The curator's defined role, and the prompts in full

**[B]** Two model roles, both in `curation.py`.

### Selection system prompt (`SELECT_SYSTEM_PROMPT`)

```
## Role and responsibility

You are a Context Curator.

Your responsibility is to select, from the conversation history of another AI agent working on a task, the events
relevant to the agent's task.

The original conversation history remains unchanged and accessible to the agent. You decide what remains visible.

## Input

You are provided with:
- The task.
- Tools giving access to the original conversation history, where each event has a key (E#).

## Relevance and selection

Identify all events in the original conversation history that are relevant to the agent's task. Select complete
events.

## Output

Submit the keys of the selected events with the submit_selection tool.

Use only keys of events in the original conversation history.
```

### Selection user message (`SELECT_USER_TEMPLATE`)

```
Task:
{task}

The original conversation history has {count} events, {first} to {last}.
```

**Tools:** `list_events`, `read_event`, `search_events` and `submit_selection`. `submit_selection` takes `events`, a
list of keys.

### Condensation system prompt (`CONDENSE_SYSTEM_PROMPT`)

```
## Role and responsibility

You are a condenser.

Your sole responsibility is to reduce the supplied content so that it fits within the given token budget, while
minimising information loss.

## Input

You are provided with:
- The content.
- The token budget.

## Condensation

Reduce the content to fit within the token budget, losing as little information as possible.

## Guardrails

You must not introduce information that is not present in the content.

## Output

Output only the condensed content, as plain text.
```

### Condensation user message (`CONDENSE_USER_TEMPLATE`)

```
Token budget: {budget} tokens (about {chars} characters).

Content:
<content>
{content}
</content>
```

### What the investigator is shown (`present`)

```
[Curated history: some earlier information is not shown here; all of it remains accessible.]
Every earlier step and result is kept: list_events, search_events and read_event reach every event of the session by its key [E#].
Drawn from events: E1, E3, E4, ….

<history>
```

### How these depart from your understanding

**[V]** The selection prompt is close to your understanding. The condensation prompt is a generic reducer:
- **It is not told** that the output replaces an investigator's working memory, that the investigator must cite
  keys, or that it must not answer.
- **It does not ask** to use the budget.
- **"Minimising information loss"** is the only quality instruction, and it is weighed against "fits", which the
  traces show wins by a wide margin.

## 2. What the curator is told

| | Selection | Condensation |
|---|---|---|
| The investigator: who it is, what tools it has, that it must cite | "another AI agent working on a task"; nothing else | nothing |
| The question | the turn's question, unchanged ("Task") | nothing directly. The content usually starts with the `turn_started` event, which holds it. |
| Progress | only what it reads in the events (listing previews of 120 characters, or whole events) | only the selected events |
| The budget | **nothing** | the budget in tokens, and an estimate in characters |
| Earlier curations | never (ADR 0002 §3) | never |

**[B] Where the budget comes from:** it is computed after selection, as the call's prompt budget, minus everything
else in the context, minus the notice and reference list (`harness.curate`, `budget_for`).

## 3. How selection works

**[B] The unit:** complete events (`E#`), as listed by the event tools.
- An event is one item of the log: the turn's question, a model message (with its reasoning and tool calls), a tool
  call, a tool result, a pause.
- The curator can *read* part of an event (`read_event` with an offset and a character count). It can only *select*
  whole events.

**[B] Retrieval** is deterministic and lossless: each selected event's **stored form**, `json.dumps` of the event.
This includes metadata the investigator never saw as text: `changes`, `notes`, `retrieved` and IDs. The events are
joined in log order.

**[O] What selection keeps, from the traces:**
- a median 67% of the tool results present;
- nearly all model messages;
- the question.

**[V]** Relevance filtering is weak in practice. Selection mostly drops tool-call echoes and a few results.

## 4. Is selection aware of the budget?

**[B] No.**
- The selection prompt does not mention a budget.
- The budget is computed only after the selection is submitted. It depends on the number of selected keys, because
  the reference list is part of what the investigator is shown.

**[A] By design.** ADR 0002 §2: select the relevant entries; return them unchanged if they fit; condense them only
if they do not. Selection decides relevance, and fitting is a separate step.

**[O] Why the selection exceeds the budget:**
1. **Relevance is asked for in full** ("Identify all events … relevant"), with no ranking and no limit.
2. **The stored form is larger than what the investigator saw.** It is JSON-escaped, with metadata. The harness's
   estimate (characters ÷ 4) is also short for this content: Gemma counted 157k tokens where the estimate said 79k
   (run-001 S8 #8).
3. **Relevance grows with the turn**, because every curation selects from the whole log.

**[O] Measured:** across 31 curations, the selection was a median **2.6×** the budget (from 0.05× to 8.3×). 28 of
31 exceeded it.

## 5. What triggers condensation, and its original purpose

**[B] The trigger** (`curate`): the selected content, measured and calibrated, exceeds the budget. Condensation
then repeats on its own output while it still exceeds it, at most `max_steps` times. If the budget is still exceeded
after that, the curation fails and the harness compacts instead.

**[A] Its purpose**, from ADR 0002:
- §2: "Return them unchanged if they fit. Condense them only if they do not."
- §7: over budget after condensation, condense again; selection is not repeated.
- §11: "Curation is lossy, and this is accepted. The budget is a ceiling. Omitting progress or identifiers, or
  changing order, is not a failure in itself. The value of curation is measured downstream, against compaction."

So condensation exists to make a relevant selection that is too large fit, by an LLM rewrite.

**[O] That comparison was never made.** The register says compaction "has never run with a model" as of
2026-11-29. Since then it has run only as a fallback after failed curations, unevaluated.

**[V]** The design's own success criterion, curation against compaction, has no measurement behind it.

## 6. What happens when the selection already fits

**[B] The selected events are returned verbatim, in stored form (JSON), with no condensation** (`condensed = 0`).
They are presented after the notice and the "Drawn from events" list, as **one user message** replacing every
earlier message of the turn and every earlier turn.

**[O] Examples:**
- Sol r200 S9 #1: 14,475 tokens, 20 `[S#]` keys kept.
- Multi-turn #2 and #3.
- The Luna smoke test at S5's real budget: 15,721 tokens.

**[V] Even this verbatim path is not the original form.** The investigator saw tool calls and results as
conversation messages. It gets them back as JSON text inside one user message:
- larger than the original;
- the call-and-result structure becomes text.

## 7. Is the investigator told about relevant events that were left out?

**[B] No.**
- **The notice** says only that "some earlier information is not shown here; all of it remains accessible", and
  names the event tools.
- **The "Drawn from events" list** is a provenance list: the events the history was made from.
  - After condensation, their content is gone, but they are still listed as if present.
  - Events not selected are never named.
- **Neither relevance nor content is described.** No event is marked as relevant-but-omitted, and nothing says what
  it held (which FEUs, which rows).

**[B] The fallback compactor does more** (`compaction.py`, `results.py`):
- each result it leaves out is replaced, in place, by a stub: `[E12 left out: <first line of the result>]`;
- a note says left-out results are kept whole and how to reach them.

**[V] The compactor is already close to your proposal:** verbatim, in conversation form, deterministic, with an
in-place pointer per omitted result. It lacks relevance: it stubs oldest first, whatever their relevance.

## 8. Could the architecture support verbatim retention with a directory of omitted history?

**[V] Yes, within the existing boundaries** (ADR 0004: the harness decides *when*; the curator decides *how*; the
harness validates the view).

**What exists already:**
- **Selection** of complete events by key, with lossless retrieval (`curate`).
- **The budget** for the curated history, computed by the harness (`budget_for`).
- **Partial access** to any event, with `read_event` offsets.
- **A pointer format and a "how to reach it" note**, in the compactor (`results.stub`, `results.left_out`).
- **The `Curated` record and its validation**, already exercised with `condensed = 0`.

**What would change:**
1. **Step 4 of `curate`.** Instead of condensing an oversized selection, keep the selected events verbatim within
   the budget, by some order, and put a directory of the rest.
   - **The order:** recency is the obvious first policy.
   - **The directory:** per omitted event, its key, its tool and arguments, and its first line. That line already
     names the FEUs (`[S4]`–`[S11]`) and counts ("8 FEU(s) in all"), so it can be deterministic, built from the
     log, with no model call.
2. **What the investigator is shown:** the kept events, ideally in the readable or conversation form rather than
   JSON, then the directory, separate from "Drawn from".
3. **The record:** the omitted keys, so a resumed run shows the same view.
4. **Optionally, deterministic dedup:** identical repeated results (S5 ran the same search three times; 16% of its
   selection) could be kept once.

**What it would remove:**
- the condensation model call, with its latency (run-001: 4–44 min per curation; run-002: 1–43 s);
- its failure modes: conclusions replacing evidence, keys lost, cost growing with the turn, and the curator's own
  context window (an input of 157k tokens in run-001 S8 #8).

**It would contradict ADR 0002 §2, §7 and §11** (condense when too large). It would need an amendment, not a new
architecture.

## 9. Limitations and failure modes of the proposal

**[V]**
1. **Evidence that cannot fit at once.**
   - **The case:** exhaustive questions. The 1,000-row register is 46k tokens of table FEUs against a 27.6k
     budget, so no retention policy keeps all of it verbatim.
   - **What the investigator would have to do:** accumulate a derived result as it goes, such as "IDs seen
     PAY-00001–00600, gap at 00601". The current design gives it **notes** (`create_note`, outside the context,
     read with tools) and nothing deterministic for such work.
   - **What a directory alone invites:** re-reading omitted events. That refills the context, and the next
     curation omits something else.
   - **Condensation's position here:** condensation is no better. It hid the problem by replacing the evidence with
     a conclusion the investigator could not cite (F1, F2).
2. **Thrashing.** Reading an omitted event back makes it the most recent, so a recency policy keeps it and drops an
   older one, which the investigator may need next. The more evidence must be held together, the worse this gets.
   A stable policy may be needed: for example, keep what the investigator has re-read or cited.
3. **Recency drops early, defining evidence.** For example, the register's statement of the £10,000 rule, read at
   the start; or the first read of a section. Relevance from selection should rank before recency, not just filter.
4. **The directory grows with the log.** Ninety events at about 30 tokens each is 2.7k tokens. It needs grouping,
   such as runs of `list_feus` parts, or ranges of keys.
5. **The verbatim form is costly** in stored JSON: about 1.3× the characters of the content itself (S5: 62,842
   against 48,941), before the tokenizer gap (the characters ÷ 4 estimate is up to 2× short for table HTML).
   Rendering in conversation or readable form would recover the JSON overhead.
6. **Reasoning and relationships.** Verbatim keeps them for kept events. A directory keeps only the pointer for
   omitted ones: the model message that motivated an omitted result may be kept while its result is not, or the
   reverse. The policy should keep a model message and its results together, as the compactor does with steps.
7. **One event larger than the budget.** A single `read_document` result can be about 24k characters. Such an event
   needs partial retention: keep the head, and point to the rest with `read_event` offsets.
8. **Selection still fails sometimes.** In 6 of 26 Luna curations, selection never submitted. The fallback is the
   compactor, which already does verbatim retention with stubs.
9. **Re-reads are logged as new events.** Later curations then see the same content twice: the original and the
   re-read.

## Assessment

**[V] What the traces do and do not show:**
- **Condensation caused** the failures traced so far: conclusions in place of evidence, lost keys, re-acquisition
  loops.
- **They do not show condensation helping**, except where the question was narrative (W3: the investigator answered
  from a 561-token summary with quotations).
- **The verbatim path that exists** (the selection fits) kept keys and evidence.
- **But verbatim alone did not finish Sol r200 S9.** After a verbatim curation of 14,475 tokens, the investigator
  went on reading and overflowed again.

So verbatim retention removes condensation's harms, but not the need to hold evidence across events.

**[V] On the question asked:** summarisation does not appear necessary for the cases recorded.
- **The proposal** is a relevance-ranked version of the compactor that already exists, plus a directory. It is
  deterministic, has no model call to fit, and keeps citations.
- **Its open problem** is exhaustive evidence that cannot be co-present. Neither design solves that. It points
  instead to the investigator keeping derived results itself, in notes or by deterministic computation, rather than
  the curator summarising.

**[V] How it could be tested before any decision:**
1. **Offline, at no inference cost:** for each recorded curation, compute deterministically what a
   verbatim-plus-directory view would hold. Compare it with what condensation kept:
   - evidence rows;
   - `[S#]` keys;
   - the scenario's required IDs;
   - directory size.
2. **End to end:** this needs the change itself.
   - **Comparators:** Sol r200 S9, and both models' r1000 S8.
   - **Arms:** the current curator, verbatim with a directory, and (a baseline never measured) compaction alone.
