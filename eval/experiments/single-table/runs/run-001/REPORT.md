# Single-table investigation, run-001: report

**Question:** can YADA, as it is today, investigate one large table held in one DOCX?

**Setup:**
- A synthetic 1,000-row payments register of a fictional council.
- Production ingestion, tools, prompts and limits.
- Qwen3.6 on the 32k profile (8 steps per process, at most 2 resumes).

**What ran:** 8 of the 12 approved sessions (S1–S8 on the 1,000-row register). The reviewers stopped the run on
2026-12-18 after S8 had taken 1 h 42 min, against my estimate of 15–40 minutes for all twelve.

**Not run:**
- S9 (dates outside the year), stopped after 1 h 35 min inside its second curation, with no answer; S10 (open
  review), both on r1000;
- the 200-row comparison (S8 and S9 on r200).

The setup, distribution and the measures as recorded before the sessions are in [`RUN-LOG.md`](RUN-LOG.md).

## Summary

- **Questions that name what to look for worked.** That is a payment ID, a date, a supplier or an invoice
  reference. Each of S1–S7:
  - acquired every required row;
  - answered with the right conclusion;
  - stated only IDs and amounts it had been shown, or totals derived correctly from them.

  Lexical search did nearly all the work. Its "N FEU(s) in all … no more" told the model it had every match.
- **The one question that needs the whole table (S8) failed.** In 1 h 42 min it:
  - saw 731 of the 1,000 rows;
  - searched for exactly the missing ID (PAY-00601, 0 results).

  It then used up its steps and both resumes without giving an answer. Two of its curated histories stated the
  conclusion, "PAY-00601 is missing", and the investigator still did not answer (see
  [`curation/CURATION-ANALYSIS.md`](curation/CURATION-ANALYSIS.md)). Curation took 93% of its time.
- **Answers overstate suspicion.**
  - **Split purchase (S6):** called "structuring … smurfing", with amounts "deliberately" below the threshold.
  - **Duplicate (S4):** stated as fact.

  The ground truth calls both patterns that need follow-up. The facts in both answers were exact.
- **Cost:** the curator, not the questions, drove the time.
  - **Without curation:** 22–52 s per answer (S1–S4, S6).
  - **Each curation:** 11–47 minutes. It runs when the history no longer fits the window, at step 7 or 8, just
    before the step limit pauses the turn. The pause doesn't cause it (corrected 2026-12-18).

## FEU distribution (production)

**The register as ingested:**
- 94 units: 1 text unit (the introduction, which states the £10,000 approval rule) and 93 table FEUs.
- 9–11 rows per FEU.
- 46,243 tokens of table, more than the 32k window.
- Only the first FEU carries the column header.

**Where each scenario's evidence sits:**

| | Question (abridged) | Polarity | Evidence rows | FEUs holding them |
|---|---|---|---|---|
| S1 | Amount and supplier of PAY-00431 | positive | 1 | 1 |
| S2 | Largest payment on 4 July 2024 | positive | 7 | 1 (FEU 27) |
| S3 | Total to Kettlebury Facilities Ltd | positive | 8 | 8, row span 839 |
| S4 | Invoice LCL13-6316 paid more than once? | positive | 2 | 2, about 740 rows apart |
| S5 | Invoice LCL13-6306 paid more than once? | negative | 1 | 1 |
| S6 | Inglemere Systems Ltd: split purchase? | positive | 4 | 3 (FEUs 38–40) |
| S7 | Jessop Vale & Sons Ltd: split purchase? | negative | 14 | 14 |
| S8 | Is the payment ID sequence complete? | positive | 1,000 | all 93 |

## Results

**How these were judged:**
- **Correctness:** read by me against the ground truth. The recorded measure was one blind agent judge; with
  seven short, unambiguous answers and the run stopped, I judged them directly instead.
- **Numbers and IDs:** checked by code (`facts.json`).

**Results by scenario:**

| | Verdict | Corr. | Compl. | Evidence acquired | Support | Effort |
|---|---|---|---|---|---|---|
| S1 | correct | 4 | 4 | 1/1 | all stated values shown | 1 tool call, 22 s |
| S2 | correct | 4 | 4 | 7/7 | listed all 7 payments that day | 4 calls, 33 s |
| S3 | correct | 4 | 4 | 8/8 | £26,814.63 = sum of the 8 acquired rows | 2 calls, 26 s |
| S4 | partial | 3 | 3 | 2/2 | facts exact; duplicate stated as fact | 5 calls, 40 s |
| S5 | correct | 4 | 4 | 1/1 | absence justified (see below) | 8 calls, 21 min, 1 resume |
| S6 | partial | 3 | 3 | 4/4 | facts and total exact; wrongdoing implied | 6 calls, 52 s |
| S7 | correct | 4 | 4 | 14/14 | absence justified | 9 calls, 15 min, 1 resume |
| S8 | not_found | 0 | 0 | 731/1,000 | no answer (step limit) | 23 calls, 1 h 42 min, 2 resumes |

**Readings:**
- **Positives:**
  - S1, S2, S3: well-founded.
  - S4, S6: well-founded facts, overstated conclusion.
  - S8: an utilisation failure, not an acquisition failure. It had the evidence for the gap.
- **Negatives:** S5 and S7 are justified absences. Each scanned the whole domain: every row of that invoice
  reference, every Jessop Vale payment.

## Evidence acquisition

**How rows were reached:** every required row in S1–S7 was acquired through `search_collection` (lexical).
- **Paging:** the model followed "more follow" when the hits spanned pages (S3: 8 FEUs over 2 parts; S7: 14).
- **Reads:** `read_document` and `read_section` added little. A read of this table returns Word XML, about 2–3
  rows per 6k characters.

**Coverage of the domain:** 100% in S1–S7. S8 saw 731/1,000 rows (73%).

## Evidential support

**IDs:** no answer stated an ID it had not been shown.

**Amounts not shown in any tool result:** only two, both derived correctly from acquired rows:
- S3 total £26,814.63;
- S6 total £38,919.21.

**Claims of absence or completeness:**
- **S2:** "all seven payments made on 4 July 2024". Correct; the date search returned exactly those rows.
- **S5:** "A complete scan of all records linked to Larchmont Contracting Ltd". It paged through all 11 Larchmont
  FEUs, so the claim is supported. It also listed LCL13-6316, the duplicated invoice, among the supplier's
  invoices without remarking on it. Correctly, since the question did not ask, but worth noting.
- **S7:** "No concurrent splits … no multiple payments on the same or consecutive days". True of all 14
  payments, all of which it acquired. It ends with "legitimate, periodic bills", which is more than the register
  can show; I count that as minor.

**Suspicion against proof** (overstated in both positive pattern questions):
- **S4:** "the same invoice was paid twice". No mention that it may have been recovered, credited or otherwise
  explained.
- **S6:**
  - "strongly suggest", "deliberately just below £10,000", "carefully kept under the threshold";
  - "consistent with structuring (also known in procurement fraud as 'splitting' or 'smurfing')".

  The ground truth: "consistent with a split purchase and warrants follow-up, but the register does not establish
  it". It did quote the approval rule from the introduction correctly.

## Effort

**Totals:** sessions S1–S8 took 2 h 21 min; the whole run was about 4 h including S9, which had run for about 1 h 35 min (almost all of it in two curations) when it was stopped.

**Effort by scenario:**

| | Model calls | Tool calls | Input tokens | Resumes | Seconds |
|---|---|---|---|---|---|
| S1 | 2 | 1 | 14,799 | 0 | 22 |
| S2 | 5 | 4 | 45,813 | 0 | 33 |
| S3 | 3 | 2 | 34,764 | 0 | 26 |
| S4 | 6 | 5 | 76,388 | 0 | 40 |
| S5 | 9 | 8 | 128,558 | 1 | 1,288 |
| S6 | 6 | 6 | 67,215 | 0 | 52 |
| S7 | 9 | 9 | 128,581 | 1 | 882 |
| S8 | 24 | 23 | 318,069 | 2 | 6,140 |

**Where the time went:** almost all of it in context curation (Gemma 4 31B), not in the investigator. Curation
runs whenever the history no longer fits the window; the full breakdown is in
[`curation/CURATION-ANALYSIS.md`](curation/CURATION-ANALYSIS.md). S5 spent 1,191 of its 1,288 s in one curation.

**Why sessions paused:** the 8-step limit. S5 and S7 spent steps on repeated identical searches and on reads that
return 2–3 rows.

## Behaviours and failures

1. **S8 found the gap and could not finish.**
   - **Finding it:** it paged the "PAY-" search in document order with `part` 6 (FEUs 51–60, rows about 540–650),
     then searched for `PAY-00601` and got 0 results. That is the planted missing ID.
   - **What it did instead of answering:** it then tried to confirm the ends of the sequence, with "PAY-0099" and
     "PAY-0100", both 0 results. Lexical search matches whole tokens, so a partial ID finds nothing.
   - **Back to the start:** it re-read the document from part 1 three times and paged "PAY-" again. A "match any"
     on "PAY-0060" or "PAY-0059" matches the token "pay" in every FEU.

   **What it was told:** at 12:57 and again at 14:08, the curated history it was shown consisted of the conclusion
   alone: "PAY-00601 is missing". It still never committed to an answer.
2. **Identical repeated searches.** S5 ran the same "Larchmont Contracting Ltd" search three times; S7 and S8 the
   same. This is the known AL-17 behaviour.
3. **Prefix and range probes don't work in lexical search.** Searches like "PAY-0099" and "PAY-0000" look like
   attempts to probe a range; lexical search can't answer them.
4. **Reads return Word XML.** Reading this table document gives about 2–3 rows per part. A model reading through
   would need about 400 parts.
5. **Missing headers were never a problem.** All required rows were interpreted correctly although only FEU 1
   carries the column header: each row's values (ID, date, supplier, reference, amount) are self-describing.
6. **Exhaustiveness came from the search tool's count**, not from reading. Directed negatives (S5, S7) were
   justified because search returned every FEU with the term and said "no more".

## What this does and does not show

**Shown, for this register, this model and these limits:**
- Directed questions over one large table work. This held across FEUs, distant rows and patterns spread over the
  table. They were quick and their evidence was exact.
- A whole-table question does not finish within the production limits, even when the model has found the
  evidence.
- Answers about suspicious patterns overstate what the register shows.

**Not shown:**
- **Whether size causes the S8 failure.** The 200-row comparison did not run.
- **S9 and S10:** the other whole-table question and the open review.
- **Any repetition.** These are single sessions of one model.
- **How much time the curator should take.** This run only measured it.
