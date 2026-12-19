# Curation experiment journal

The record of the curation workstream, in order. Each entry states what was done, what was found and what stays
open. The project-wide journal (`docs/research/knowledge-description/JOURNAL.md`) points here.

---

## C-001 · 2026-12-19 · Analysis and offline assembly (no inference)

- **`FINDINGS.md`:** across 42 recorded curations, condensation kept a median of about 520 tokens (3% of the room),
  dropped `[S#]` keys and often stated the conclusion. This drove re-acquisition and repeated curation.
- **`CURATOR-RESPONSIBILITY.md`:** the curator's role, inputs, selection and condensation, as implemented.
- **`assembly/REPORT.md`:** offline, deterministic assembly fitted all 31 successful curations. Median room use 97%
  against 3.4%; 782 keys kept against 62; 4,235 required rows against 419.
  - **Weaknesses:** recency drops early evidence; large events are skipped whole.
- **Implementation:** `src/yada/agent/assembly.py`, `YADA_CURATION_METHOD=assembly`, experimental; condensation stays
  the default (b526ad9).
- **Recorded separately:** RQ-C1, curator retrieval efficiency (`RESEARCH-QUESTIONS.md`).

## C-002 · 2026-12-19 · End-to-end: assembly does worse than condensation on whole-table questions

**Report:** `runs/e2e-001/REPORT.md`.

**What ran:**
- **Models:** Sol investigator, Luna curator.
- **Scenarios:** r200 S9, r1000 S8 and r1000 S7, 3 repetitions each.
- **Conditions:** A (condensation) and B (assembly): 18 sessions, $5.90.

**Results:**
- **Verdicts** (blind judge): A 9/9 correct; B 5/9 correct, 4 not_found at the step limit.
- **Uncurated sessions:** 9 of 18 never curated (all S7s and three S9s); they are identical across conditions, all
  correct.
- **Curated sessions:**

  | | A (4) | B (5) |
  |---|---|---|
  | Correct | 4 | 1 |
  | Curations | 8 | 62 |
  | Input tokens after the first curation | 523k | 2,256k |
  | Cost | $0.91 | $3.89 |

- **Directory:** B read events listed in its directory 166 times, all successfully. But the events were table pages
  too large to stay in view (11–12k tokens against about 18k of room).
- **The loop:** each read caused a curation that listed them again. A part already re-read was still listed as "not
  shown above".
- **Condensation:** A's condensations stated the conclusion in 20–63 tokens, and the investigator answered at once.

**Attribution:**
- **The 4 failures:** assembly, on events larger than the room left after recent events.
- **Selection failures** (B 4, A 0): unchanged selection, on longer logs.
- **The underlying exhaustive-question limit:** existing and out of scope. No note was written in any session.

**Hypothesis:** not supported for whole-table questions (negative result, accepted by the reviewers on 2026-12-19;
assembly stays experimental, condensation the default). Not tested for focused questions that curate (S7 never
curated).

**Open, for the reviewers:** none of the following were tried, as instructed:
- whether listing a partly read event differently, or not listing it, breaks the loop;
- whether assembly helps where events are smaller than the room;
- whether a working memory (notes) is the missing piece.
