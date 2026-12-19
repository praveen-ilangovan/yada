# Deterministic context assembly instead of condensation: offline evaluation

For discussion, 2026-12-19.

**Scope:**
- No production code, prompt or model changed. No model called.
- No investigator run.
- Selection, incremental curation, selection failures and exhaustive investigation are out of scope.

**Labels:** **[O]** observed or measured; **[I]** interpretation; **[D]** an unresolved design decision.

## Method

**Data:** the 31 successful curations recorded in the repository's exported sessions.

| Curator | Curations | Sessions |
|---|---|---|
| gemma4:31b | 11 | single-table run-001; text ctx-workflow W3 and multi-turn; table-raw C-01 and R01 |
| gpt-6-luna | 20 | single-table run-002 |

**For each curation:**
1. **Rebuild the event log** as it stood when the curation was made, with production code used read-only:
   `event_log` over the session's events before the `curated` event.
2. **Take the curator's own selection** (`references`) and the recorded budget. The room for the view is the budget
   plus the presentation it was net of, exactly the room the curated history had.
3. **Measure as the harness measures:** characters ÷ 4, times the session's calibration, recovered from the recorded
   `selected_tokens`.

   **Check:** every selected key resolved, and this measure reproduces every recorded `history_tokens`.
4. **Assemble the proposed view** (`assemble.py`):
   - **Verbatim:** each selected event in its readable form. That is what `read_event` shows in text mode: its key,
     kind, for a tool result its call, then its content, including the `[S#]` keys and the investigator's reasoning
     for model messages.
   - **Priority:** selection is binary, so most recent first. An event that does not fit is skipped, and older ones
     may still be kept ("greedy").
   - **Order:** kept events shown in log order.
   - **Directory:** one line for each selected event not kept, with its key, kind, call, size, the FEU keys it
     shows, and its first line (a result's own header; for other events, their opening words). Under a heading
     saying how to read them.
   - **Space:** reserved by recomputing the directory for each candidate; the whole view must fit the room.
5. **Compare it with the recorded curated history**, presented as the investigator received it:
   - **Size:** tokens, and compliance with the room.
   - **Keys:** `[S#]` keys in the selected content, kept.
   - **Evidence (single-table, 25 curations):** the scenario's required rows (from its ground truth) available in
     the selected tool results, and kept. A row is a payment ID with its amount in one table row or line.
     - **In a condensed history:** anywhere.
     - **In the proposed view:** in a kept tool result only. A mention in reasoning is not evidence.
   - **Association:** a kept row is associated when the `[S#]` key of the FEU holding it appears with it: in the
     same kept result (proposed), or anywhere (current). FEU identity comes from the session's own key assignments
     and the library's units.
   - **The directory:** size; omitted required rows whose FEU key the directory names.
6. **Variants**, for the design questions:
   - stored JSON form instead of readable;
   - strict recency (stop at the first event that does not fit);
   - identical results kept once;
   - `read_event` results resolved to the characters they showed, instead of the pointer the log stores.

**Files:**
- per-curation results: `assembly/results.json`;
- six example pairs (current and proposed): `assembly/examples/`;
- every view is reproducible: `uv run python eval/experiments/curation/assemble.py --views DIR`.

## Findings

### Totals over the 31 curations

| | Current (as recorded) | Proposed |
|---|---|---|
| Fits the room | 31 | 31 |
| Room used, median | **3.4%** | **97%** |
| `[S#]` keys kept, of 1,716 in the selections | **62** (in 5 curations) | **782** (in all 31) |
| Required rows kept, single-table, of 13,999 available | **419**, of which 201 with their key | **4,235**, of which 4,199 with their key |
| Events kept / omitted | – | 420 / 163; all selected kept in 3 curations |
| Directory, when needed | – | median 351 tokens, at most 2,237 (19 lines) |
| Omitted required rows whose FEU the directory names | – | 6,548 of 9,764 (67%) |

### Per curation

Key: tokens are selected / room, then current / proposed. Events are kept / omitted. Keys are selected: current /
proposed. Rows are available: current (with key) / proposed (with key).

| Curation | Selected / room | Current / proposed | Kept / omitted | Directory | `[S#]` keys | Required rows |
|---|---|---|---|---|---|---|
| run-001/r1000/S5#30 | 24,439 / 17,256 | 4,494 / 17,229 | 18 / 4 | 431 | 8: 6 / 6 | 1: 1 (1) / 0 (0) |
| run-001/r1000/S7#25 | 25,175 / 16,860 | 649 / 15,619 | 16 / 2 | 254 | 16: 0 / 15 | 14: 14 (0) / 14 (14) |
| run-001/r1000/S8#26 | 22,754 / 18,060 | 932 / 17,553 | 18 / 1 | 120 | 20: 18 / 19 | 192: 0 (0) / 192 (192) |
| run-001/r1000/S8#56 | 49,750 / 18,346 | 181 / 18,330 | 25 / 13 | 1,199 | 36: 0 / 22 | 368: 0 (0) / 220 (220) |
| run-001/r1000/S8#98 | 78,984 / 20,961 | 129 / 20,604 | 31 / 8 | 741 | 69: 0 / 26 | 731: 0 (0) / 225 (220) |
| run-002/astra/r1000/S10#34 | 54,134 / 20,953 | 634 / 18,933 | 4 / 3 | 257 | 96: 0 / 36 | 1000: 21 (0) / 364 (364) |
| run-002/astra/r1000/S10#55 | 100,958 / 19,258 | 951 / 19,128 | 6 / 9 | 872 | 96: 0 / 28 | 1000: 25 (0) / 282 (282) |
| run-002/astra/r1000/S10#86 | 127,007 / 18,682 | 1,014 / 18,624 | 17 / 13 | 1,276 | 96: 0 / 15 | 1000: 25 (0) / 130 (128) |
| run-002/astra/r1000/S10#133 | 107,374 / 20,953 | 702 / 20,933 | 12 / 13 | 1,040 | 96: 0 / 23 | 1000: 24 (0) / 215 (215) |
| run-002/astra/r1000/S10#178 | 150,152 / 18,774 | 841 / 18,544 | 28 / 15 | 1,620 | 96: 0 / 19 | 1000: 25 (0) / 162 (162) |
| run-002/astra/r1000/S8#18 | 30,355 / 18,731 | 123 / 14,509 | 4 / 1 | 145 | 40: 0 / 20 | 419: 0 (0) / 215 (215) |
| run-002/astra/r1000/S8#31 | 61,465 / 18,631 | 117 / 14,853 | 4 / 3 | 347 | 80: 0 / 20 | 851: 0 (0) / 215 (215) |
| run-002/astra/r200/S8#18 | 23,132 / 18,765 | 6,019 / 13,429 | 1 / 1 | 109 | 22: 0 / 20 | 200: 0 (0) / 200 (200) |
| run-002/sol/r1000/S10#36 | 51,385 / 18,461 | 693 / 18,232 | 17 / 5 | 628 | 47: 0 / 23 | 474: 13 (0) / 226 (226) |
| run-002/sol/r1000/S10#68 | 68,299 / 18,810 | 668 / 18,197 | 4 / 6 | 775 | 64: 0 / 23 | 669: 16 (0) / 238 (238) |
| run-002/sol/r1000/S10#83 | 102,624 / 18,031 | 607 / 17,609 | 5 / 7 | 975 | 96: 0 / 22 | 1000: 6 (0) / 201 (201) |
| run-002/sol/r1000/S10#125 | 124,104 / 18,661 | 930 / 18,610 | 3 / 19 | 2,008 | 96: 0 / 26 | 1000: 24 (0) / 244 (244) |
| run-002/sol/r1000/S10#146 | 153,800 / 18,643 | 1,095 / 18,615 | 7 / 19 | 2,237 | 96: 0 / 22 | 1000: 25 (0) / 212 (212) |
| run-002/sol/r1000/S7#33 | 29,219 / 18,744 | 376 / 17,572 | 8 / 1 | 161 | 27: 0 / 24 | 14: 0 (0) / 11 (11) |
| run-002/sol/r1000/S8#28 | 79,500 / 18,753 | 118 / 18,412 | 3 / 4 | 440 | 96: 0 / 16 | 1000: 0 (0) / 163 (149) |
| run-002/sol/r1000/S9#57 | 23,959 / 18,170 | 187 / 6,620 | 19 / 1 | 215 | 28: 0 / 9 | 266: 0 (0) / 61 (61) |
| run-002/sol/r200/S9#20 | 14,475 / 18,751 | 14,554 / 13,354 | 2 / 0 | 0 | 20: 20 / 20 | 200: 200 (200) / 200 (200) |
| run-002/sol/r200/S9#44 | 24,828 / 20,956 | 107 / 16,711 | 10 / 1 | 82 | 22: 0 / 22 | 200: 0 (0) / 200 (200) |
| run-002/sol/r200/S9#85 | 56,891 / 18,642 | 151 / 18,541 | 9 / 4 | 324 | 22: 0 / 4 | 200: 0 (0) / 30 (15) |
| run-002/sol/r200/S9#115 | 57,620 / 18,672 | 186 / 10,899 | 17 / 4 | 355 | 22: 0 / 5 | 200: 0 (0) / 15 (15) |
| text multi-turn #28 | 28,851 / 20,720 | 605 / 18,201 | 20 / 1 | 136 | 127: 0 / 121 | – |
| text multi-turn #68 | 1,013 / 21,195 | 1,076 / 997 | 2 / 0 | 0 | 5: 5 / 5 | – |
| text multi-turn #93 | 2,264 / 21,198 | 2,327 / 2,208 | 2 / 0 | 0 | 13: 13 / 13 | – |
| text W3 #49 | 32,670 / 20,674 | 671 / 20,432 | 35 / 1 | 135 | 105: 0 / 99 | – |
| table-raw C-01 #96 | 25,468 / 17,745 | 622 / 17,705 | 40 / 3 | 262 | 24: 0 / 24 | – |
| table-raw R01 #47 | 27,621 / 20,554 | 173 / 19,978 | 33 / 1 | 129 | 35: 0 / 35 | – |

### What the comparison shows

1. **[O] Size and budget.** Every proposed view fits its room and uses most of it: a median 97%. The current views
   use a median 3.4%. Every curation, including those whose selection was 8× the room, has a valid deterministic
   view.
2. **[O] Citation keys.** The proposed views keep keys in all 31 curations. The current views keep them in 5: those
   where nothing was condensed (3), or where Gemma kept events in JSON (2).
3. **[O] Evidence.**
   - **Focused questions:** the proposed views keep 14/14 (run-001 S7) and 11/14 (Sol S7) required rows, all with
     their keys. Current: 14 without keys, and 0.
   - **Whole-table questions:** the proposed views keep 13–100% of the available rows, all associated. The current
     views keep 0–25 rows, never associated, except Sol r200 S9 #20, where nothing was condensed.
4. **[O] Association** is kept for 99% of kept rows (4,199 of 4,235). The 36 exceptions are rows shown by
   `read_document` or `read_section`. These show the table block's key (for example `[S3]`, a block) rather than FEU
   keys. A block key is also a valid citation, so these rows are associated at block level; the measure, which
   counts FEU keys only, undercounts them.
5. **[O] The directory** is small: a median 351 tokens, at most 2,237, or 1.9% and 12% of the room. It names the
   FEU of 67% of omitted required rows. The rest sit in results with more than 12 FEU keys, beyond the line's limit
   (`+n more`).

### Where the proposed view is worse, or does not help

1. **[O] Recency drops early, decisive evidence.**
   - **Run-001 S5:** the only tool results holding the evidence row with its key `[S1]` were the first two searches
     (E5, E13). Recency kept later repeated searches instead, so the row survives only in the investigator's
     reasoning, unkeyed. The condensed history kept the row and `[S1]`.
   - **The gap questions (S8):** the rows either side of the missing ID were selected in 6 of 7 curations. The
     proposed view kept them in 2. In the other 4 they sat in an older, large result (E25, 21,704 characters, FEUs
     S11–S20) that recency pushed into the directory. The directory names that event and its FEUs, `[S16]` among
     them.
   - **The current views on the same questions:** never kept the rows, but 5 of 7 stated the conclusion
     ("PAY-00601 is missing") without them.
2. **[O] Large events are skipped whole.**
   - **What happens:** a single event can take most of the room, such as a 20-FEU `list_feus` or `search_collection`
     page (about 40,000 characters). If it does not fit, it is skipped and older small events are kept instead.
   - **How often:** this happened in 26 of 31 curations.
   - **The cost:** Sol r1000 S9 #57 used 6,620 of 18,170 tokens of room, because its one large result (E17, 42,941
     characters) did not fit and everything else was small.
   - **Strict recency** (stop at the first event that does not fit) keeps 250 events instead of 420.
3. **[O] `read_event` results carry no content in the log.**
   - **What the log stores:** "(characters x–y of [E19], not repeated)". When the event read is omitted, the
     content is lost from the view, although the investigator saw it.
   - **Sol r200 S9 #115:** the 17 kept events were mostly such pointers, so 15 of 200 rows were kept.
   - **Resolving pointers to the characters shown** (production `EventLog.part`) raises that to 125 rows (117
     associated), and to 4,412 rows in all (4,364 associated).
4. **[O] Investigator reasoning is kept only if selection chose it.**
   - **Gemma** selected most model messages: all in 6 of its 11 curations, and 8 of 9 in W3. The exceptions are run-001 S8 #98 (2 of
     22), C-01 (16 of 23) and multi-turn #68 and #93, which selected earlier turns' question and answer only.
   - **Luna** selected 0–5 model messages per curation, often none of 20 or more, and no tool-call events.
   - **What follows:** in run-002 the proposed views hold raw results and almost no reasoning.
   - **What the condensation provided instead:** in Sol r1000 S10 #146 it carried the open review's findings so
     far, with IDs and amounts (the duplicate invoice, the near-threshold cluster, payments over £10,000). The
     proposed view does not. Those findings were never written to a selected event.
5. **[O] When everything fits, the views are equivalent** (Sol r200 S9 #20; multi-turn #68 and #93). The proposed
   view is smaller, because readable text replaces JSON: 13,354 tokens against 14,554.

### How the design questions came out

- **Calls and their results.**
  - **[O]** A kept result's readable form names its call, so the result and the call that produced it stay
    associated without the `tool_started` event.
  - **[O]** 144 of 215 kept results have no kept requesting model message. In 140 of those, selection never chose
    the message. In 4, recency dropped a selected message.
- **Duplicated content.** **[O]** 6 identical results in 5 curations. Keeping them once lets 3 more events in.
- **Readable or JSON form.** **[O]** JSON keeps fewer events: 367 against 420. It is lower in 16 curations.
- **The directory's opening words.** **[O]** A model message's line begins with its reasoning. For example (S5):
  "begins: Reasoning: I found one instance of invoice LCL13-6306 … It was payment PAY-00030 on 09/04/2024 for £146.…".
  These are the investigator's own words, truncated, not a summary. They can still act as a partial replacement for
  the evidence.

## Representative examples

All in `assembly/examples/`, as `<case>.current.txt` and `<case>.proposed.txt`.

| Case | What it shows |
|---|---|
| `run-002_sol_r200_S9#20` | **All selected events fit.** Current and proposed are the same events. Current is JSON (14,554 tokens); proposed is readable (13,354 tokens), with no directory. |
| `run-001_r1000_S7#25` | **Moderately over the room (1.5×).** Current: 649 tokens of prose listing all 14 Jessop payments, with no keys, and a conclusion. Proposed: 15,619 tokens, the searches verbatim, the 14 rows with their keys (`[S8]` …), 2 directory lines. |
| `run-001_r1000_S8#56` | **Far over the room (2.7×).** Current: the 33-token conclusion. Proposed: 25 events verbatim and 13 directory lines, including `E25 · search_collection … part 6 … FEUs S11, …, S20`, the event that holds the gap. |
| `run-002_sol_r1000_S10#146` | **8.3× over the room.** Current: 967 tokens of findings with IDs. Proposed: 7 events kept (the question, the document's structure, three short reads, the last search) and 19 directory lines (2,237 tokens). |
| `run-001_r1000_S5#30` | **A regression.** Proposed omits the two searches holding the evidence (E5, E13; listed in the directory with `FEUs S1`). The condensed view had kept them. |
| `ctx-workflow-w3 W3#49` | **Text.** Current: a 561-token narrative with quotations. Proposed: 35 events verbatim (99 of 105 keys) and 1 directory line. |

**An excerpt of a proposed directory** (run-001 S8 #56):

```
Directory of relevant events not shown above (13). Each is kept whole: read_event with its key returns it (offset and chars read part of it); list_events and search_events find any other event.
- E13 · tool_finished · read_document {"mode": "text", "part": 1, "start": "D1"} · 6,257 characters · FEUs S1, S2 · read_document [D1] register.docx from the beginning, part 1; more follow
- E25 · tool_finished · search_collection {"limit": 10, "method": "lexical", "query": "PAY-", "order": "document", "part": 6, "scope": "D1"} · 21,704 characters · FEUs S11, S12, S13, S14, S15, S16, S17, S18, S19, S20 · search_collection "PAY-" (lexical, match all, document) in [D1] register.docx: 93 FEU(s) in all; part 6: 10 ret…
- E32 · model_responded · 1,502 characters · FEUs S3, S4, S10 · begins: Reasoning: The lexical search for "PAY-00601" returned 0 results. This confirms PAY-00601 is missing from the register.
…
```

## Unresolved design decisions

Not resolved here; each is a choice to make before implementation.

1. **[D] Retention order when selection is binary.**
   - **Greedy recency** keeps more and uses the room, but breaks contiguity.
   - **Strict recency** keeps a contiguous recent block, but leaves room unused behind a large event.
   - **Either drops early decisive evidence** (S5, S8).

   Whether anything other than recency is allowed without relevance scores is the open question. Candidates: keep
   the question and the first result of each distinct call; keep what the investigator later re-read or cited.
2. **[D] Oversized events.** An event larger than the remaining room is skipped whole. The alternative, keeping its
   head and pointing to the rest with `read_event` offsets, breaks "verbatim" into "verbatim in part".
3. **[D] `read_event` results.** Keep the log's pointer (verbatim to the log), or resolve it to the characters the
   investigator saw (verbatim to the conversation)? Resolving is deterministic and kept 4% more rows overall, and
   8× more in Sol r200 S9 #115.
4. **[D] Calls and results.** Keep a model message and its results as one unit, as the compactor does with steps?
   Only possible when selection chose both. Luna rarely chose model messages.
5. **[D] Duplicated results.** Keep identical results once, and point to the copy in the directory? It is
   deterministic, and the benefit is small here.
6. **[D] Form.** Readable text (what `read_event` shows), stored JSON (what the current verbatim path gives), or the
   original conversation messages? Readable is smaller than JSON and keeps keys and calls; it drops recorded
   metadata the investigator never saw as text.
7. **[D] The directory's content.**
   - **The first line:** a model message's opening words carry its reasoning, sometimes a conclusion.
   - **The FEU-key limit:** 12 per line, named 67% of omitted rows.
   - **Size:** grouping lines is not needed at these sizes, but would be with longer logs.
8. **[D] The header.** "Verbatim, in original order", and the directory's reading instructions, are new
   presentation text. They should be reviewed as wording, as prompts are.

## What this does not establish

1. **Investigator behaviour.**
   - **Whether keyed, verbatim views stop re-acquisition** (H1 and H2 of [`../FINDINGS.md`](../FINDINGS.md)) needs
     an end-to-end run.
   - **The directory's usefulness** is measured as whether it names the right event and FEU, not whether an
     investigator uses it.
2. **Evidence measures cover single-table scenarios only.** For the 6 text and table-raw curations, only keys and
   size are measured.
3. **The selections are those of the recorded runs.** Luna's preference for results over reasoning is a property of
   that selection and is not changed here.
4. **Exhaustive questions.** S8, S9 and S10 need more evidence than any room holds. The proposed views keep 13–36%
   of the rows of the 1,000-row register. Neither approach solves this, by design of this experiment.
5. **One room per curation.** The room is the recorded one. A different context budget or investigator would change
   every view.

## Assessment for discussion

**[I] What this supports.** As a foundation, deterministic assembly is better than condensation on every measure
of retention:
- size used;
- keys;
- evidence;
- association.

It also needs no model call and always fits.

**[I] Its weaknesses are specific and visible:**
- recency drops early decisive results;
- large events are skipped whole;
- `read_event` pointers carry no content;
- reasoning depends on selection.

Each is a decision about retention, not a loss of information: what is omitted is named in the directory and
retrievable whole.

**[I] Condensation's advantages here** are the inverse: it can carry a conclusion or accumulated findings in a few
hundred tokens. That helped in S10 and kept S5's single row. But it does so unkeyed, and in the traces that led to
re-acquisition.

**[I] What decides the comparison** is what investigators do with each view. That needs an end-to-end run, after
decisions 1–4.
