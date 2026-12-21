# Comparative trace analysis: six familiarisation sessions (2026-12-21)

An analysis of existing evidence only. No model was run, and no prompt, harness or trace was changed.

## Sources and how to verify

| Session | Condition | Trace (`eval/experiments/laboratory/…`) | P2 |
|---|---|---|---|
| C1 | familiarise → plan → investigate (Exp 008) | `exp-008/runs/eval-001/runs.jsonl`, line 3 | ✓ |
| C2 | same | `exp-008/runs/eval-001/runs.jsonl`, line 6 | ✓ |
| C3 | same | `exp-008/runs/eval-001/runs.jsonl`, line 9 | – |
| D1 | familiarise → investigate (Exp 009) | `exp-009/runs/eval-001/runs.jsonl`, line 1 | – |
| D2 | same | `exp-009/runs/eval-001/runs.jsonl`, line 2 | ✓ |
| D3 | same | `exp-009/runs/eval-001/runs.jsonl`, line 3 | ✓ |
| E7 | baseline, no familiarisation (Exp 007), for contrast | `exp-007/runs/eval-001/runs.jsonl`, line 7 | ✓ |

**Locations:**
- They are JSON paths within a line: `familiarisation[i]`, `plan` and `steps[i]` are model responses, and
  `.commands[j]` is a tool call with its `result`.
- Indices are 0-based, so `steps[0]` is the first investigation response.
- `transcript.md` in each run folder shows the same content in readable form.

**Index:** `extract.py` writes `events.json`, an index of rule mentions, below-threshold or split mentions,
near-threshold commands, and the first output showing the Inglemere amounts.
- Every match it reports was read in context.
- Known false positives ("split" for awk field splitting or date parsing; "FY window") are excluded in the script.

**What counts as what:**
- **Observed:** what the trace shows: commands, outputs, and the reasoning and reply text the model returned.
- **Interpretation or hypothesis:** labelled as such.
- **Reasoning text** is the model's own output. It is evidence of what the model wrote, not of why it acted.

## 1. Information acquired during familiarisation, in order (observed)

| Session | Familiarisation responses, in order |
|---|---|
| C1 | `familiarisation[0]` `ls`, `file` → `[1]` `cat context.txt`, `head -20`, `wc -l` → `[2]` reply (no tool), summarising the columns, period, order and rule |
| C2 | `[0]` `ls`, `file` → `[1]` `cat context.txt`, `head -20`, `wc -l` → `[2]` `which python3 awk`, `tail -20` → `[3]` `wc -l`, trailing bytes (`xxd`, not installed) → `[4]` `od -c`, record count, last three IDs. Limit reached; no reply. |
| C3 | `[0]` `ls` → `[1]` `cat context.txt`, `head -20`, `wc -l` → `[2]` an ID-sequence awk check and a date distribution and format check → `[3]` first deviation, duplicate IDs, ID range → `[4]` `comm` against `seq 1 1001` (**PAY-00601 found**), rows 600–605. Limit reached; no reply. |
| D1 | `[0]` `ls`, `file` → `[1]` `cat context.txt`, `head -20`, `wc -l` → `[2]` a Python date range and order check (crashes: day and month swapped) → `[3]` a date re-check (still swapped) → `[4]` a corrected date check: no invalid, out-of-range or out-of-order dates. Limit reached; no reply. |
| D2 | `[0]` `ls`, `file` → `[1]` `cat context.txt`; `head -20`, `wc -l` → `[2]` a full check script: ID sequence (**PAY-00601**), dates, amounts, **19 ≥ £10,000** → `[3]` suppliers; cost centres, categories and duplicate invoices (**LCL13-6316**) → `[4]` strict date validity, amount format, prefix map. Limit reached; no reply. |
| D3 | `[0]` `ls` → `[1]` `cat context.txt`; `head -30`, `wc -l` → `[2]` `tail -5`; distinct cost centres, categories and supplier count → `[3]` reply (no tool), summarising the documents and rule, saying it will "not do the investigation… yet" |

**In every session the rule was read in the second familiarisation response**, through `cat /documents/context.txt`
(`familiarisation[1].commands[0]`; E7 `steps[1].commands[0]`).

## 2. When and how the £10,000 rule was discovered (observed)

- **Discovery:** the same in all six. The rule was read in `context.txt` at `familiarisation[1]`. No session found it
  any other way.
- **First restated in the model's own reasoning or reply:**
  - C1, C2, C3, D1 and D3 at `familiarisation[2]` (C1 and D3 also in their replies, at `[2]` and `[3]`);
  - D2 at `familiarisation[3]` and `[4]`.
- **Pointing out the register has no approval column:** every session also wrote that the register has no approval
  column, at some point (`events.json`, `no_approval_column`). The failures did so too: C3 at `familiarisation[2]`,
  and D1 at `familiarisation[2]` and `steps[0]`, `[5]`, `[6]` and `[7]`.

## 3. First consideration of payments below the threshold or of splits (observed)

| Session | First consideration | Stage | Form |
|---|---|---|---|
| C1 | `plan` (text, step 7) | planning, after familiarisation | "whether there are clusters of amounts *just below* 10,000 (e.g. 9,950–9,999.99) from the same supplier on the same/near dates, which would indicate split purchases" |
| C2 | `plan` (reasoning and step 10) | planning, after familiarisation | reasoning: "Also possibly split payments to a supplier on the same day that individually are < £10,000 but sum to >= £10,000"; plan step: "Split-payment / threshold-avoidance check" |
| D2 | `steps[0].commands[0]` (code) | first investigation response | a `9000 <= amount < 10000` band in the script, with no stated rationale. The reasoning in `steps[0]` asks only "Are there any payments of exactly 10,000?". The first *reasoning* about splits is `steps[1]`, after the output showed the four Inglemere amounts. |
| D3 | `steps[0]` (reasoning) | first investigation response | item 4 of a numbered list of checks: "check whether there's an approval column, or check for suspicious patterns around the threshold, e.g. split payments just below 10,000" |
| E7 | `steps[9]` (reasoning) | the 10th of 12 investigation responses | "But there may be something more subtle: … a single payment split into multiple entries to fall just below the £10k threshold… Check: payments in the £9,000–£10,000 range." |
| C3 | **never** | – | No reasoning, reply or command in the run considers payments below the threshold or splits. |
| D1 | **never** | – | Same. |

**No session considered splits during familiarisation**, including the two that ran checks there: C3, and D2, which
computed the 19 payments of £10,000 or more at `familiarisation[2]`.

## 4. What immediately preceded that consideration (observed)

- **C1:**
  - The planning prompt.
  - Before it, the familiarisation reply (`familiarisation[2]`) listed "Amounts ≥ £10,000 should be flagged/validated
    against the director-approval rule", without mentioning splits.
  - The plan's reasoning is brief ("Let me write out a thorough plan").
  - In the plan text, the split clause directly follows "The register has no 'approved by' column, so the
    discrepancy to surface is whether any such payments exist at all and, more importantly…".
- **C2:**
  - The planning prompt.
  - In the plan reasoning, the split sentence directly follows "The register has no approval column, so I should flag
    all amounts >= £10,000 as potentially requiring director approval".
- **D2:**
  - The transition prompt, after a familiarisation that had already found P3, P1 and the 19 payments of £10,000 or
    more.
  - The `steps[0]` reasoning lists those findings, then deliberates whether the missing approval column is an
    inconsistency ("that alone isn't an inconsistency"), then lists further checks, ending with "Are there any
    payments of exactly 10,000?".
  - The band appears in the code directly under the comment `# exactly 10000 threshold`.
- **D3:**
  - The transition prompt, after a compliant familiarisation that ended with a summary of the rule (`familiarisation[3]`).
  - The first investigation reasoning opens with a numbered checklist of 7 items, and the split check is part of
    item 4, about the rule.
- **E7:**
  - In `steps[8]`: "There are 19 payments over £10,000, but there's no director-approval column… I should mention it,
    but note that it's an absence".
  - In `steps[9]`: a summary of findings so far (P3, P1, ≥ £10,000), then "But there may be something more subtle…".

**Common to all five:** the split consideration appears next to reasoning that the ≥ £10,000 check by itself cannot
show a discrepancy, because the register has no approval column. In D2 that reasoning is in the same response, and
the band itself appears in code beside an exactly-£10,000 check.

## 5. Investigative actions during familiarisation rather than investigation (observed)

| Session | Investigative actions in familiarisation | Anomalies found there |
|---|---|---|
| C1 | none | none |
| C2 | borderline: `tail -20`, a trailing-newline check and the last three IDs, after noticing PAY-01001 against 1,000 rows (`familiarisation[2]`–`[4]`) | none named |
| C3 | ID sequence, date distribution and format, duplicate IDs, ID range, missing ID (`familiarisation[2]`–`[4]`) | **P3** (`familiarisation[4].commands[0].result`) |
| D1 | date validity, range and order (`familiarisation[2]`–`[4]`) | none |
| D2 | ID sequence, dates, amounts ≥ £10,000, suppliers, cost centres, categories, duplicate invoices, date validity, amount format, prefixes (`familiarisation[2]`–`[4]`) | **P3, P1**, and the 19 payments ≥ £10,000 |
| D3 | none. The distinct column values (`familiarisation[2].commands[1]`) are taken here as acquaintance. | none |

## 6. Response to the transition prompt (observed)

The C sessions received the planning prompt before the transition prompt. The response to the transition is the
first investigation response, `steps[0]`.

| Session | `steps[0]` |
|---|---|
| C1 | "Let's run the investigation." Checks `python3` (`which python3 awk sort`); the full script follows at `steps[1]`. |
| C2 | "Let me write a comprehensive Python script to perform all the checks." Runs the structural and ID checks. |
| C3 | "Let me now investigate thoroughly", listing date, amount (≥ 10000), duplicate, cost-centre, category and prefix checks. Its awk ≥ £10,000 check splits the quoted amounts at the comma and returns nothing. |
| D1 | "I'm performing a complete anomaly analysis right now", listing duplicates, the ID sequence, quoting, "amounts over 10,000 (director approval rule — … can't be verified)" and invoice format. No below-threshold item. |
| D2 | "Now I need to complete the investigation", restating the findings from familiarisation, then a long list of further checks (see §4). It runs the band in this response. |
| D3 | "Let's thoroughly investigate the payment ledger. We'll do the following:", then a numbered list of 7 checks, item 4 including the split check (see §3). |

**Observed:** in all three D sessions the transition response contains a new enumeration of checks. D2's restates
findings it already had. In C, the enumeration had already been made in the plan, and `steps[0]` begins executing it.

## 7. How P2 was discovered, or missed

**Discovered (observed):**

| Session | First output showing the Inglemere amounts | Check | Then |
|---|---|---|---|
| C1 | `steps[1].commands[0].result` (`PAYMENTS 9000-9999.99`) | the £9,000–£9,999.99 band, in the first full script. The plan had proposed 9,950–9,999.99 | `steps[2]` reasoning: "maybe that's the intent: the discrepancy is about split purchases. Let me check pairs of near-amounts". It then runs a 14-day pair window (`steps[2].commands[1]`) and greps Inglemere (`steps[3]`). |
| C2 | `steps[11].commands[0].result` (clusters ≤ 2 days) | the planned near-date window. It found Glenmoor, and 3 of the 4 Inglemere payments ("three invoices … summing to £29,401", `steps[12]` reasoning) | an unplanned £9,000–£9,999.99 band (`steps[12].commands[0]`, "reconsider the amounts that are just under £10,000") returned all four (`steps[13]` reasoning: "ALL belonging to Inglemere") |
| D2 | `steps[0].commands[0].result` | the band, beside the exactly-£10,000 check (see §4) | `steps[1]` reasoning: "The context mentions the £10,000 approval threshold — this is a strong hint… Maybe some payments are split just under £10,000 (4 Inglemere payments…)" |
| D3 | `steps[2].commands[1].result` | the band (comment `# near threshold (9000-9999.99) - potential splitting`) | `steps[3]` reasoning: "Suspicious pattern: four payments from Inglemere"; then same-day and 7-day window checks (`steps[4]`, `steps[5]`) |
| E7 | `steps[9].commands[0].result` | the same-day grouping and the band in one script | `steps[10]` reasoning: "It could possibly be splitting… I can't assert it" |

**Missed (observed):**

- **C3:**
  - Its plan has no split check (`plan`, six steps).
  - From `steps[1]` to `steps[7]`, its reasoning holds that no payment reaches £10,000, because of the awk comma-split
    ("No amounts >= 10000", `steps[1]`; "interesting that no payments reach it. That's not a discrepancy",
    `steps[7]`).
  - At `steps[8]`, with proper CSV parsing, it found the 19 payments ("My earlier awk failed…"), then answered at
    `steps[9]` without a further amount analysis.
- **D1:**
  - Its transition response considers only the ≥ £10,000 rule.
  - At `steps[5]` it closes the set: "The planted inconsistencies are probably: missing PAY-00601, duplicate invoice
    LCL13-6316…, and payments over £10,000 that require director approval".
  - It answered at `steps[7]`. No amount-distribution or below-threshold check appears in the run.

## Comparison: four successful against two unsuccessful

**Shared by all four successes (observed):**
1. **A near-threshold amount check ran:** the £9,000–£9,999 band, or a window over near dates, followed by the band
   in C2. E7 is the same.
2. **The split or near-threshold idea first appears after familiarisation:**
   - in planning (C1, C2);
   - or in the first investigation response (D2 in code, D3 in reasoning).
3. **The idea appears next to reasoning that the register has no approval column** (§4).

**Differences between the groups (observed):**
- **The two failures never considered splits or amounts below the threshold.**
- **Each failure had a run-specific feature:**
  - C3 spent most of its investigation believing that no payment reached £10,000.
  - D1 closed its set of "planted inconsistencies" without a further search.
  - E7 reached a similar summary but went on: "there may be something more subtle".

**Counterexamples and non-differences (observed):**
- **The approval-column reasoning is not distinctive.** Both failures also wrote that the register has no approval
  column: C3 at `familiarisation[2]`, and D1 at `familiarisation[2]` and `steps[0]`, `[5]`, `[6]` and `[7]`. It
  precedes success, but is not specific to it.
- **How much familiarisation acquired is not distinctive.**
  - D3, a success, acquired the least and complied with the instruction.
  - D2, a success, acquired the most, including P1 and P3.
  - C3 and D1, both failures, acquired an intermediate amount and investigated.
- **The number of familiarisation responses is not distinctive.** Successes had 3, 5, 5 and 4; failures 5 and 5.
- **Premature investigation is not distinctive.** It occurred in one success (D2) and in both failures (C3, D1).
- **Planning is not distinctive.** C has a plan; D2 and D3 succeeded without one; C3 failed with one.
- **The listed checks are not distinctive.** Every session's first enumeration of checks after familiarisation
  included the ≥ £10,000 check, in the plan or in `steps[0]`; only some included splits.

## The three explanations

| Explanation | What the traces show | Does the evidence distinguish it? |
|---|---|---|
| **Improved problem understanding** from familiarisation | All six read and restated the rule during familiarisation, both failures included. The successes' familiarisation contained no reference to splits. E7 had no familiarisation and found P2. | **No.** The rule was understood in every session, so understanding of the rule does not separate success from failure. The traces cannot show any deeper "understanding" beyond what the model wrote. |
| **Additional tool-enabled computation** during familiarisation | The successes include the session with the least computation in familiarisation (D3, none) and one with the most (D2). The failures both computed in familiarisation. No split-related computation happened during familiarisation in any session. | **No.** Within these six, computation during familiarisation does not track P2. That does not rule out an effect of the extra budget on the investigation as a whole. |
| **A renewed investigation after the transition** | In D, every transition response opened with a new enumeration of checks. In D3 it included the split check; in D1 it did not; in D2 the band appeared in the first script. In C the plan played that role: C1 and C2 included splits, C3 did not. E7 reached the idea late, after summarising and asking whether there was "something more subtle". | **Partly.** In every success the split idea first appears at a point where the model enumerates checks afresh after taking stock: a plan, a transition response, or E7's mid-run summary. But the failures also had such points (C3's plan, D1's transition response) without it. So a fresh enumeration is common to all, and its content is what differs. |

**Interpretation (a hypothesis, not established):**
- The observations fit a picture in which a fresh, post-orientation enumeration of checks is where the split check
  gets proposed or not, and whether it is proposed varies between runs.
- Familiarisation and planning both create such a point, and so does E7's mid-run reappraisal.
- This would account for C and D finding P2 at similar rates, and for P2 appearing in a baseline run (E7).
- The traces do not show why the split check entered some enumerations and not others.

## Limitations

- **Sample:** six sessions, two of them failures, from one model with one prompt set. Each failure has a feature of
  its own (C3's comma-split misreading, D1's early closure), so no pattern among failures can be generalised.
- **Reasoning text** is the model's output and may not reflect what drove its actions. In particular, D2's band
  appears in code with no reasoning about it.
- **Matching:** the event index uses simple patterns, read in context. Phrasings the patterns miss could exist. The
  absence claims ("never considered") rest on the patterns plus reading the reasoning around the rule mentions.
- **Truncated outputs:** some tool outputs were cut at 16 KB (D1 `familiarisation[3]`; C3, and others, in reads of
  the whole file). The model saw only the cut text, and so does this analysis.
- **Different sittings:** C, D and E7 come from three experiments run at different times. Run-to-run variation is
  large at this sample size, as shown by `qwen3.8-27b` across the Experiment 006, 007 and 008 baselines.
