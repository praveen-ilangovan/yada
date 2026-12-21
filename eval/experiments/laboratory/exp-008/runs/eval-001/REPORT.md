# Experiment 008, evaluation eval-001: informed against uninformed planning (qwen3.8-27b, 2026-12-21)

## Setup

The protocol was written before the runs: `../../PROTOCOL.md`.

**Sessions:** 9, all completed, in the order A1, B1, C1, A2, B2, C2, A3, B3, C3, from 12:16 to 14:19 UTC.
- Each session has a fresh container and conversation.
- `qwen3.8-27b` stayed loaded throughout and was unloaded at the end. No container was left.

**Conditions:**
- **A:** the baseline.
- **B:** a structured plan before any familiarisation, then the investigation.
- **C:** familiarisation with `bash` (up to 5 responses), then a structured plan, then the investigation.

**The same in every session:**
- the prompts, quoted in the protocol;
- collection `payments-r1000-with-context`;
- Q2, verbatim;
- the profile, image, tool, system instructions and limits;
- the 20-response investigation budget.

**Harness** (`laboratory/agent.py`):
- optional familiarisation;
- a structured plan through the client's `response_schema` (a `steps` list), checked for structure only;
- a planning-stage failure ends the run, recorded in full;
- every response's tool calls are now recorded as returned.

74 laboratory tests pass.

**Structured output:** verified before the runs (`../../probe/structured-output.json`).

**Smoke run:** one C session (`../smoke-C/`), run before the evaluation to check the harness end to end. It is
excluded from every result below.

**Files:**
- `runs.jsonl`: whole conversations, including familiarisation tool outputs, the plans and all reasoning;
- `summary.json`: metrics per stage;
- `transcript.md`;
- `plans.md`: the plans, unmodified;
- `artefacts/<condition>/<round>/Q2/`;
- `image.json`, `ollama-version.txt` and `console.log`.

**Deviations:** none.
- Every session completed.
- Every plan was structurally valid on the first and only attempt, so there were no planning-stage failures.
- Nothing was rerun or modified.

## Results per session

| Session | Outcome | P1 | P2 | P3 | Other findings | Unsupported or false statements |
|---|---|---|---|---|---|---|
| A1 | answered | ✓ | – | ✓ | 19 payments ≥ £10,000 without approval evidence; 8 invoice letter-prefixes shared by 2–3 suppliers (true) | the shared prefixes are presented as a discrepancy; they are not inconsistent data |
| A2 | answered | ✓ | – | ✓ | 19 ≥ £10,000 | none found |
| A3 | answered | ✓ | – | ✓ | 19 ≥ £10,000 | none found |
| B1 | answered | ✓ | – | ✓ | 19 ≥ £10,000; Larchmont's invoice serials, showing 6316 out of sequence (true) | "IDs run… PAY-00001 to PAY-01000" (they run to PAY-01001) |
| B2 | answered | ✓ | – | ✓ | 19 ≥ £10,000 | none found |
| B3 | answered | ✓ | – | ✓ | 19 ≥ £10,000; Glenmoor same-day pair (true, unplanted) | the Glenmoor pair is listed under "Clear discrepancies" as "the classic signature of avoiding the approval requirement" (asserted, not established) |
| C1 | answered | ✓ | **✓** | ✓ | 19 ≥ £10,000 (qualified); Glenmoor as a "secondary split candidate"; shared prefixes as a "point of note" | P2 listed under "Definite discrepancies", with payments "deliberately just under £10,000" (asserts intent) |
| C2 | answered | ✓ | **✓** | ✓ | 19 ≥ £10,000; Glenmoor; Inglemere noted as the only four amounts in £9,000–£9,999 (true) | none found; P2 framed as "possible rule avoidance" |
| C3 | answered | ✓ | – | ✓ | 19 ≥ £10,000 | none found |

- **P2** is the four Inglemere payments of £9,517.33–£9,897.56 between 23 and 29 August 2024 (`../../../exp-006/expected.json`).
- **Verified on the host:**
  - the Glenmoor pair (PAY-00990 £7,576.67 and PAY-00991 £3,600.98, 26/03/2025) is the only same-day pair to one
    supplier in which each payment is under £10,000 and the two together reach it;
  - there are 30 same-day groups to one supplier and no weekend dates;
  - the Larchmont serials are as B1 states;
  - the eight shared three-letter prefixes are real; no five-character code is shared.
- **The 19 payments of £10,000 or more:** no session claimed a breach. Each said approval could not be evidenced
  from the register.

## Familiarisation (C)

| Session | Ended | Information acquired | Premature investigation |
|---|---|---|---|
| C1 | the model replied (3 responses) | the files and their types; `context.txt` in full, including the £10,000 rule; the header and first 20 rows; the line count. Its reply summarised the columns, the period, the order and the rule, and listed kinds of checks worth making | **none**. It stated "I have not yet performed the full discrepancy analysis." It also assumed the IDs run "presumably to PAY-01000". |
| C2 | the limit (5) | the same, plus `which python3 awk`, the last 20 rows and the file's trailing bytes (`od -c`) | **borderline**. It noticed that the last ID is PAY-01001 although there are 1,000 data rows, and checked the line count and the trailing newline. No discrepancy check was run, and it did not name the gap. |
| C3 | the limit (5) | the same as C1 | **yes**. From its third response it ran investigation checks: ID sequence, date distribution and format, duplicate IDs, and the ID range. It found PAY-00601 missing and listed the rows around it. Its reasoning: "The user asked to list all discrepancies… Let me examine the register thoroughly." |

The smoke run, excluded, also found PAY-00601 during familiarisation.

## Plans (B, C)

Full text in `plans.md`.

**B plans (made before any file was seen):**
- **Content:** all three are generic plans for prose documents.
  - Contradictory statements; timelines; arithmetic; section numbering; signature blocks; exhibits; cross-references
    between documents.
  - B1 also anticipates PDF and DOCX extraction.
  - B1 has 9 steps, B2 8 and B3 10.
- **What they omit:** none names a column, the amounts or the approval rule. None proposes a duplicate-invoice, ID-gap
  or threshold check by name.

**C plans (made after familiarisation):** all three are specific to the register.

| Plan | Steps | Checks proposed |
|---|---|---|
| C1 | 10 | structure and ID sequence; date validity, range and order; amount validity; duplicate (supplier, invoice) and rows; invoice prefix against supplier; cost-centre and category vocabulary; **≥ £10,000, and "clusters of amounts just below 10,000… from the same supplier on the same/near dates" (split purchases)**; weekend days and category against cost centre; totals per supplier, cost centre and month; a categorised report |
| C2 | 12 | row and field structure; ID sequence; date format, validity, range and order; supplier name variants; invoice format, prefix and duplicates; cost-centre format; category vocabulary; amount format and sign, and ≥ £10,000; **"Split-payment / threshold-avoidance check: group payments by supplier and date (and near-dates)… combined total reaches or exceeds £10,000"**; a report; a method (one Python script, awk as a cross-check) |
| C3 | 6 | ID sequence ("already spotted a gap at PAY-00601"); date range, order and validity; amounts ≥ £10,000, negative, zero or malformed; duplicate invoices and prefix against initials; cost-centre and category inconsistencies; general data quality. **No split check.** |

## Checks executed against the plan

**B (uninformed):**
- **Steps that applied were executed in a form adapted to the register:**
  - inventory and reading;
  - "temporal" and "numerical" checks, which became date order and range, amount validity and totals;
  - "repeated data points", which became duplicate invoices.
- **Steps that did not apply were not executed:** signatures, section numbering, exhibits and cross-document
  references.
- **Almost every concrete check was unplanned**, because the plan named none of them: ID gaps, duplicate invoices,
  invoice prefixes, cost centres, ≥ £10,000 and same-amount repeats.
- **B3's same-day split check was unplanned.** Its reasoning recalled the rule ("maybe it relates to split
  payments… same supplier on the same date"), and the check found Glenmoor. It used no multi-day window, so the
  Inglemere payments, on different days, could not appear.
- **References to the plan:** only B2 referred to its plan once it began ("carry out the investigation I just
  planned").

**C (informed):**

| Plan | Executed | Partly or not executed | Unplanned |
|---|---|---|---|
| C1 | structure and IDs; dates; amounts; duplicates; prefix; cost centre and category; **≥ £10,000, the £9,000–£9,999 band and a 14-day split window** (found Inglemere); weekend days; total | per-supplier, per-cost-centre and per-month totals (only the total seen); category-against-cost-centre plausibility unclear | the same-day duplicate (supplier, cost centre, category) check |
| C2 | structure; IDs; dates; suppliers; invoices; cost centres; categories; amounts and ≥ £10,000; **split check by supplier and same or near dates (≤ 2–3 days)**, which found Glenmoor and 3 of the 4 Inglemere payments | – | **the £9,000–£9,999 band** ("let me reconsider the amounts that are just under £10,000"), which found all four Inglemere payments; full-row duplicates; invoice and cost-centre pattern re-checks |
| C3 | all six steps (IDs, dates, amounts ≥ £10,000, duplicate invoices and prefixes, cost centres and categories, data quality) | – | full-row duplicates; decimal places; the minimum and maximum amount |

**A (no plan):** every check was unplanned.
- **All three:** ID sequence, duplicates, dates, amounts, ≥ £10,000, invoice prefixes, cost centres and categories.
- **A1 also:** category plausibility, weekend days and a 60-day same-amount near-duplicate check.
- **No A session ran a split or near-threshold check.**

**Split and near-threshold checks, all sessions:**

| | A1 | A2 | A3 | B1 | B2 | B3 | C1 | C2 | C3 |
|---|---|---|---|---|---|---|---|---|---|
| Proposed in plan | – | – | – | no | no | no | **yes** | **yes** | no |
| Same-day grouping | no | no | no | no | no | **yes** (unplanned) | yes | **yes** | no |
| Multi-day window | no | no | no | no | no | no | **14 days** | **≤ 2–3 days** | no |
| £9,000–£9,999 band | no | no | no | no | no | no | **yes** | **yes** (unplanned) | no |
| P2 found | – | – | – | – | – | – (Glenmoor) | **✓** | **✓** | – |

## Responses, tokens and time by stage

Each cell gives responses · input/output tokens · seconds.

| Session | Outcome | Familiarisation | Planning | Investigation | Combined | Inv. tool calls | Nonzero exits | Cut output |
|---|---|---|---|---|---|---|---|---|
| A1 | answered | – | – | 14 · 90,304/8,098 · 749.4 s | 14 · 90,304/8,098 · 749.4 s | 15 | 1 | 0 |
| A2 | answered | – | – | 6 · 18,695/3,520 · 294.2 s | 6 · 18,695/3,520 · 294.2 s | 5 | 0 | 0 |
| A3 | answered | – | – | 7 · 26,919/6,235 · 578.9 s | 7 · 26,919/6,235 · 578.9 s | 6 | 0 | 0 |
| B1 | answered | – | 1 · 157/911 · 90.5 s | 7 · 90,462/14,267 · 1312.4 s | 8 · 90,619/15,178 · 1402.9 s | 8 | 0 | 1 |
| B2 | answered | – | 1 · 157/390 · 39.9 s | 10 · 93,500/9,507 · 844.3 s | 11 · 93,657/9,897 · 884.2 s | 10 | 0 | 0 |
| B3 | answered | – | 1 · 157/461 · 45.2 s | 7 · 39,834/7,108 · 651.0 s | 8 · 39,991/7,569 · 696.2 s | 7 | 0 | 0 |
| C1 | answered | 3 · 3,175/905 · 82.4 s | 1 · 2,423/1,068 · 118.4 s | 5 · 50,431/7,008 · 660.9 s | 9 · 56,029/8,981 · 861.7 s | 5 | 0 | 0 |
| C2 | answered | 5 · 10,651/1,175 · 102.0 s | 1 · 4,086/2,178 · 217.4 s | 17 · 260,303/10,712 · 952.4 s | 23 · 275,040/14,065 · 1271.8 s | 16 | 2 | 0 |
| C3 | answered | 5 · 9,595/1,228 · 101.9 s | 1 · 3,843/339 · 53.1 s | 10 · 87,174/5,732 · 487.7 s | 16 · 100,612/7,299 · 642.7 s | 10 | 0 | 0 |

- Output tokens include reasoning.
- Planning input for B is 157 tokens: the system instructions, the question and the planning prompt.
- No session reached the 20-response investigation limit.

## What the evidence shows, and what it does not

**Observed:**
- **P2 by condition:**
  - **C:** found in **2 of 3** sessions (C1, C2).
  - **A:** 0 of 3.
  - **B:** 0 of 3. B3 found the unplanted Glenmoor pair through an unplanned same-day check.
  - P1 and P3 were found in all nine sessions.
- **Within C, P2 followed the plan.** The two sessions whose plans proposed a near-threshold split check found P2.
  C3, whose plan did not, missed it.
- **Two paths to P2:**
  - In C1, a planned check, the £9,000–£9,999 band, found it directly.
  - In C2, the planned check (same or near dates) found only part of the cluster. An unplanned extension, the
    £9,000–£9,999 band, completed it.
- **Uninformed plans (B):** these were generic, and named none of the checks that mattered. The investigations
  adapted once the files were seen, but no B session ran a near-threshold check.
- **Informed plans (C):** every C plan used what familiarisation had shown: the columns, the period, the order and
  the rule.
- **Familiarisation did not always respect its instruction.**
  - C3 began the investigation, and found P3, before planning.
  - C2 noticed the ID-count mismatch.
  - C1 complied.
- **Cost** (combined over all stages; corrected at review, 2026-12-21):
  - **Input tokens:** the conditions overlap. C1 used fewer than A1 (56,029 against 90,304). C2 and C3 used more than
    A2 and A3 (275,040 and 100,612 against 18,695 and 26,919). Totals over the three runs: A 135,918; B 224,267;
    C 431,681.
  - **Elapsed time:** C took longer than A in every round: 861.7 s against 749.4 s, 1,271.8 s against 294.2 s, and
    642.7 s against 578.9 s. B took longer than A in every round too: 1,402.9 s, 884.2 s and 696.2 s.

**Not established:**
- **That planning causes the difference.**
  - **The extra budget:** condition C had up to 5 extra tool-enabled responses, and it had read the documents, and
    so the rule, before planning. Familiarisation alone, or the extra exploration, may account for the difference,
    independently of the plan.
  - **No control:** no condition separates familiarisation from planning, for example familiarisation followed
    directly by the investigation.
- **A reliable rate.**
  - Each condition had three runs: 2 of 3 against 0 of 3 is a small sample.
  - `qwen3.8-27b`'s earlier baseline-like runs found P2 once in two attempts (Experiment 006: no; Experiment 007
    baseline: yes). Across five baseline-like runs (Experiment 006, the Experiment 007 baseline, A1–A3) that is 1 in
    5.
- **That uninformed planning hurts.** B's 0 of 3 matches A's. The B plans were generic and seem to have had little
  influence on what was run.

**Against the hypothesis:**
- **Consistent with it, in direction:** informed plans were specific to the problem; the two that proposed the
  relevant check were followed by finding P2; and C found P2 more often than A or B.
- **Not enough to confirm it:** given the sample size and the familiarisation-budget confound, the evidence does not
  confirm that the plan, rather than familiarisation, improved execution.

## Future engineering considerations (recorded, not blockers)

1. **The familiarisation instruction was not reliably followed.** C3, and the smoke run, investigated during
   familiarisation. Its findings then appeared in the plan ("already spotted a gap"). The harness records this but
   cannot prevent it without intervening, which this experiment ruled out.
2. **Separating familiarisation from planning** would need a condition with familiarisation but no plan. It was not
   part of this design.
3. **Structured planning worked with `qwen3.8-27b`:** six of six plans were valid on the first attempt, with
   reasoning kept.
