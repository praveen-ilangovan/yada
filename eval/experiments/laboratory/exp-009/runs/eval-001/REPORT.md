# Experiment 009, evaluation eval-001: familiarisation without explicit planning (qwen3.8-27b, 2026-12-21)

## Setup

The protocol was written before the runs: `../../PROTOCOL.md`.

**Condition D:** system instructions and the question, then Experiment 008's familiarisation prompt with `bash` (up
to 5 responses), then, with no planning stage, `Now carry out the investigation.`, then the unchanged 20-response
investigation.

**Identical to Experiment 008 by construction:**
- the prompts, the familiarisation limit, the profile, the collection and the question, all imported from
  `exp-008/run.py`;
- the image, tool, system instructions and limits.

**Sessions:**
- D1, D2 and D3, run 14:58 to 15:50 UTC, each with a fresh container and conversation. The model stayed loaded
  throughout and was unloaded at the end. No container was left.
- **Smoke run:** one D session was run first (`../smoke-D/`). It is excluded.

**Harness change** (`laboratory/agent.py`): familiarisation followed directly by the transition prompt when no plan is
asked for. 75 laboratory tests pass.

**Deviations:** none. All three sessions completed. Nothing was rerun or modified.

**Files:**
- `runs.jsonl`: whole conversations, including familiarisation reasoning, tool calls and outputs;
- `summary.json` and `transcript.md`, from Experiment 008's `summarise.py`;
- `artefacts/`, `image.json`, `ollama-version.txt` and `console.log`.

## Results per session

| Session | Outcome | P1 | P2 | P3 | Other findings | Unsupported or false statements |
|---|---|---|---|---|---|---|
| D1 | answered | ✓ | – | ✓ | 19 ≥ £10,000 with no approval evidence; four suppliers paid an identical amount 12 times (true; flagged as "worth verifying"); shared invoice letter-prefixes (true; "minor") | "a likely double payment of £971.26": the duplicated payment is £485.63, and £971.26 is the two payments together. "Strictly in chronological payment order": dates are non-decreasing, and many share a day. |
| D2 | answered | ✓ | **✓** | ✓ | 19 ≥ £10,000 with no approval recorded | none found. P2 is qualified: "If these relate to one contract, this pattern looks consistent with breaking a purchase into sub-£10,000 pieces". "Each invoice prefix maps to exactly one supplier" holds for the five-character code (e.g. ASL02), not for the three letters. |
| D3 | answered | ✓ | **✓** | ✓ | Glenmoor same-day pair (true, unplanted); 19 ≥ £10,000 with no approval evidence; payments on UK bank holidays (observation); category against supplier-name pairings (observation, not flagged) | P2: "each deliberately just under the £10,000 approval threshold… strongly suggests splitting to evade the rule", which asserts intent, although it sits under "Suspicious patterns". Glenmoor is called a "same-day split". "No other duplicate supplier + amount pairs except Larchmont's" is false: four suppliers repeat one amount 12 times, as its own answer notes. "14 payments… on UK bank holidays" with a list: there are 15 on those and the other bank holidays, and it misses PAY-00760 (1 January) and PAY-00145 (27 May). |

**Verified on the host:**
- the minimum amount is £69.98 (D3 is correct);
- exactly five supplier and amount pairs repeat (four suppliers × 12, and Larchmont × 2);
- dates are non-decreasing but not strictly increasing;
- no five-character invoice code is shared between suppliers.

## Familiarisation

| Session | Ended | Information acquired | Premature investigation |
|---|---|---|---|
| D1 | the limit (5) | the files; `context.txt` in full, including the £10,000 rule; the header and first 20 rows; the line count | **yes**. From response 3 it ran discrepancy checks: date range, out-of-year dates and date order. Its reasoning: "Let me examine the data in a bit more detail to figure out what the inconsistencies might be". A date-parsing bug (month and day swapped) was diagnosed and fixed. No anomaly was found during familiarisation. |
| D2 | the limit (5) | the same, then a full check script | **yes, extensive.** In responses 3–5 it checked the ID sequence (finding PAY-00601), duplicate invoices (finding LCL13-6316), the 19 payments ≥ £10,000, suppliers, cost centres, categories, date validity and amount format. P1 and P3 were found before the transition prompt. |
| D3 | the model replied (4) | the files; `context.txt`; the first 30 and last 5 rows; the line count; the distinct cost centres and categories; the supplier count. Its reply summarised the register and the rule. | **none.** Its reasoning: "I'll report my understanding and not do the investigation (searching for discrepancies) yet." Listing the distinct values counts as acquaintance with the data. |

## Checks performed

**Common to all three:** ID sequence and duplicates; date validity, range and order; amount validity; ≥ £10,000;
duplicate invoices; invoice prefixes against suppliers; cost-centre and category values; totals.

**Split and near-threshold checks:**

| | D1 | D2 | D3 |
|---|---|---|---|
| £9,000–£9,999 band | no | **yes**, investigation response 1 | **yes**, response 3 ("near threshold… potential splitting") |
| Same-day grouping (sum ≥ £10,000) | no | no | **yes**, response 5 |
| Multi-day window | no | no | **≤ 7 days**, responses 5–6 |
| P2 found | – | **✓** | **✓** |

**Other checks:**
- **D1:** weekend days; same supplier and amount repeats; supplier-name similarity.
- **D3:** weekend days and UK bank holidays; category against supplier-name pairings.

**Path to P2:** in both D2 and D3, the £9,000–£9,999 band check returned exactly the four Inglemere payments. D3 then
confirmed with a 7-day pair window. Neither had a plan, so every check was unplanned.

## Responses, tokens and time by stage

Each cell gives responses · input/output tokens · seconds.

| Session | Outcome | Familiarisation | Planning | Investigation | Combined | Inv. tool calls | Nonzero exits | Cut output |
|---|---|---|---|---|---|---|---|---|
| D1 | answered | 5 · 15,156/1,553 · 156.2 s | – | 8 · 150,050/7,123 · 746.5 s | 13 · 165,206/8,676 · 902.7 s | 7 | 1 | 1 |
| D2 | answered | 5 · 13,487/2,765 · 240.7 s | – | 3 · 43,516/6,193 · 569.4 s | 8 · 57,003/8,958 · 810.1 s | 4 | 0 | 0 |
| D3 | answered | 4 · 6,965/1,840 · 159.8 s | – | 10 · 155,854/14,030 · 1263.9 s | 14 · 162,819/15,870 · 1423.7 s | 17 | 2 | 0 |

- Output tokens include reasoning.
- No session reached the 20-response investigation limit.
- Total input tokens over the three runs: 385,028.

## Comparison with Experiment 008 (A, B, C)

| Condition | Stages | P1 | P2 | P3 | Premature investigation in familiarisation | Total input tokens (3 runs) | Combined time per run |
|---|---|---|---|---|---|---|---|
| A | investigation | 3/3 | 0/3 | 3/3 | – | 135,918 | 749 s, 294 s, 579 s |
| B | plan → investigation | 3/3 | 0/3 | 3/3 | – | 224,267 | 1,403 s, 884 s, 696 s |
| C | familiarisation → plan → investigation | 3/3 | **2/3** | 3/3 | 1 clear (C3), 1 borderline (C2) | 431,681 | 862 s, 1,272 s, 643 s |
| **D** | familiarisation → investigation | 3/3 | **2/3** | 3/3 | 2 clear (D1, D2) | 385,028 | 903 s, 810 s, 1,424 s |

**D against C, observed:**
- **P2:** found at the same rate, 2 of 3. Neither condition found it in every run.
- **How P2 was reached:**
  - In C, P2 followed the plan. C1 and C2 had proposed a near-threshold split check, and C3, which had not, missed it.
  - In D, with no plan, D2 and D3 ran the same kind of check unprompted: a £9,000–£9,999 band, and in D3 a 7-day
    window. D1 did not.
- **What the four successful runs share:** a near-threshold check over amounts, on a scale wider than a single day.
  - The band alone was enough in C1, D2 and D3.
  - In C2, it completed the planned near-date check.
- **Familiarisation compliance was lower in D:**
  - **D:** two clear cases. D2 found P1 and P3 during familiarisation.
  - **C:** one clear case and one borderline.

  The prompt is the same in both conditions, so this difference does not come from the instructions.
- **Unsupported claims:** in both conditions.
  - **Intent asserted for P2:** C1 and D3 ("deliberately").
  - **Glenmoor called a split:** D3. In Experiment 008, B3 presented it as a clear discrepancy, and C1 and C2 only
    as candidates.
  - **Factual slips:** D1 (£971.26, "strictly"); D3 (supplier and amount pairs, the bank-holiday count).

**Against the hypothesis** (that explicit planning after familiarisation improves performance beyond familiarisation
alone):
- **Not supported by this evidence:** D, familiarisation without a plan, found P2 as often as C, familiarisation with
  a plan.
- **What the evidence suggests:** the improvement over A and B is associated with familiarisation, not with the
  plan.
- **But this is not a demonstration** that planning adds nothing, for the reasons below.

**Limits:**
- **Exploratory evidence only:** three runs per condition, and 2 of 3 against 2 of 3 cannot distinguish rates.
- **C has one more model response than D:** the planning call, and its output stays in the conversation.
- **Separate sittings:** the conditions were run in separate experimental runs. A, B and C ran in Experiment 008
  (12:16–14:19 UTC); D ran in Experiment 009 (14:58–15:50 UTC), on the same machine and model. Differences in machine
  state, time and caching may contribute. The conditions were not interleaved.
- **Familiarisation compliance varied** in both C and D. In several runs the "familiarisation" stage was partly
  investigation (D1, D2, C3), so the stages are less distinct than the design intends.

## Correction to Experiment 008's evaluation

C3's answer states "all amounts have 2 decimals and are positive (min £1.12)". The minimum amount is £69.98
(PAY-00541). Experiment 008's report recorded no unsupported statements for C3; this false statement should have
been recorded. It was found while verifying D3's figures. Experiment 008's evidence is unchanged. Its conclusions on
P1, P2 and P3 are unaffected.

## Future engineering considerations (recorded, not blockers)

1. **Familiarisation compliance is low:** 3 of 6 familiarisation stages across C and D investigated. Comparing
   familiarisation conditions would need a way to tell acquaintance from investigation that does not intervene in the
   run, for example classifying it afterwards, as here.
2. **Interleaving all four conditions in one sitting** would remove the separate-sittings confound in any follow-up.
