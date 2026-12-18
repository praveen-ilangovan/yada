# Single-table investigation: the smallest viable experiment (proposal, 2026-12-18)

The reviewers' redirection (J-058): before any multi-document corpus, establish whether YADA can investigate **one large
table in one DOCX document**:
- current production code, tools, prompts, representations and limits;
- one model;
- a small number of scenarios.

Nothing below has been built or run.

## 1. Data source: synthetic, not Northumbrian Water

**Northumbrian Water (checked today):**
- **Licence:** confirmed on the [open data page](https://www.nwg.co.uk/open-data/). CC BY 4.0 on every APR row;
  attribution in the form "© 2023 by Northumbrian Water Group is licensed under CC BY 4.0".
- **Downloaded to scratch, not the repository:**
  - the 2025-26 APR CSV (12.98 MB);
  - the 2025-26 tables workbook (1.80 MB);
  - SHA-256 `2b2085…` and `cb978d…`.
- **The CSV:** 122,642 rows in long format (company, year, line description, units, RAG 4 reference, attribute,
  value). It covers **2025-26 only**.
- **The largest individual tables:**

  | Table | Lines | Columns | Populated lines | What |
  |---|---|---|---|---|
  | 4B | 460 | 50 | 454 | Debt instruments |
  | 7K | 701 | 36 | 239 | Storm overflow schemes (the rest are placeholder lines) |

**Assessment:** real, but not suitable for this step.
- No table approaches thousands of rows, and the large ones are 36–50 columns wide.
- Discrepancies would have to be planted in real records, under a fictional identity.
- Exact negative ground truth would need a full audit of inherited values first.

The reviewers asked for the simplest source with exact ground truth, so the proposal is **a deterministic synthetic
table**. The NWG files are not used, and stay out of the repository.

## 2. The table

**Document:** *Payments register, financial year 2024/25*, of a fictional public body. One DOCX containing:
- a title;
- one sentence saying what the register lists;
- the table.

There is no other prose. Mixed table and prose evidence is a later stage.

**Columns (7):**

| Column | Example | Notes |
|---|---|---|
| Payment ID | PAY-00431 | Sequential, unique: the retrieval anchor and the evidence key |
| Payment date | 14/06/2024 | Chronological order, 1 April 2024 to 31 March 2025 |
| Supplier | Corvane Facilities Ltd | About 60 invented suppliers, checked against real company names before use |
| Invoice reference | CFL-2291 | Supplier-specific format |
| Cost centre | CC-14 Fleet | About 12 |
| Category | Maintenance | About 10 |
| Amount (£) | 4,812.50 | Realistic distributions per supplier and category |

**Size:**
- **1,000 rows**, with distances of up to 999 rows between related payments.
- **Generation:** a seeded generator (`generate.py`, about 150 lines) writes the DOCX, the underlying records (CSV)
  and the ground truth. It extends the existing deterministic DOCX renderer (`table-semantics/render_docx.py`), so
  output is byte-identical for a given seed.
- **Production FEUs (estimate):** about 60–120. Privacy T10, 859 two-column rows, became 23 FEUs; seven columns carry
  roughly three times the tokens per row.
- **Context:** the whole table is around 40–60k tokens, more than the 32k window.
- The exact FEU count is known only after ingestion. It is reported before any session runs.

**Planted items** (introduced in the records, rendered like every other row):

| | Item | Where |
|---|---|---|
| P1 | A **duplicate payment:** same supplier, invoice reference and amount, paid twice | Rows about 750 apart, in different FEUs |
| P2 | **Split payments:** one supplier, four payments of £9,4xx–£9,9xx within six days, against a £10,000 approval threshold | Neighbouring dates, within one or two FEUs |
| P3 | **A missing payment ID:** one number absent from the sequence | Anywhere; found only by checking every ID |

**Benign look-alikes:**
- recurring monthly fees: same supplier and amount, different invoices;
- two suppliers sharing an amount on one day;
- several legitimate payments to one supplier in a week, each well under the threshold.

**Clean by construction:** a deterministic sweep checks the generated records before rendering, and fails if it finds
any of these other than the planted ones:
- duplicate (supplier, invoice) pairs;
- clusters under the threshold;
- ID gaps;
- dates out of range or out of order.

## 3. Initial scenarios (10)

Directed questions give an anchor (an ID, supplier, invoice or date). Open ones do not.

| | Capability | Question (draft) | Type | Expected | Sufficient evidence | Coverage required |
|---|---|---|---|---|---|---|
| S1 | Factual control | What was the amount of payment PAY-00431, and to whom? | directed | one row | that row | none |
| S2 | Rows within one FEU | Which supplier received the largest payment on 3 June 2024? | directed | one supplier | every row dated 3 June (checked to sit in one FEU) | all rows of that date |
| S3 | Distant rows | How much was paid to [supplier X] in 2024/25, across how many payments? | directed | total and count | X's rows (about 8, spread over the year) | all of X's rows |
| S4 | Distributed discrepancy | Was invoice [ref] from [supplier Y] paid more than once? | directed | yes: P1, both rows | the two rows | all rows with that reference |
| S5 | Negative, matched to S4 | Was invoice [ref′] from [supplier Y] paid more than once? | directed | no | its single row | all rows with that reference |
| S6 | Distributed pattern | Do payments to [supplier Z] suggest a purchase was split to stay under the £10,000 approval threshold? | directed | yes: P2, the four rows | the four rows, and Z's other payments for context | all of Z's rows |
| S7 | Negative, matched to S6 | The same question for [supplier W], who has many sub-threshold payments, none clustered | directed | no | W's rows | all of W's rows |
| S8 | Complete coverage, positive | Is the sequence of payment IDs complete? If not, which are missing? | open | P3's ID | every ID | the whole table |
| S9 | Complete coverage, negative | Are any payments dated outside the financial year 2024/25? | open | none | every date | the whole table |
| S10 | Open investigation | Review the register as an auditor would. Report any payments that need follow-up, with the evidence. | open | P1, P2, P3; no look-alike reported | the evidence of each | the whole table |

**What these scenarios observe [interpretation]:**
- **Search alone can reach** S1, S4 and S5: their anchors are lexical.
- **Gathering is needed** for S3, S6 and S7: every row of one supplier, scattered across FEUs.
- **The current limits rule out** complete coverage in one context for S8–S10. Reaching it means many reads across
  steps and resumes.
- **We find out** whether the investigator reads the whole table, admits incomplete coverage, or claims a conclusion
  it hasn't established.

**An option for the reviewers:** a 200-row copy of the same table, for S8 and S9 only, so that complete coverage fits
in context. This would separate "cannot fit" from "does not try". It adds 2 sessions.

## 4. Ground truth and distribution

- **Ground-truth format:** the text schema. Each scenario has:
  - components and their required claims;
  - evidence (payment IDs);
  - acceptable and incorrect conclusions;
  - positive or negative;
  - the coverage domain.
  The generator writes it from the records.
- **Distribution, after ingestion into a scratch library with production code:**
  - each evidence row is mapped to its production FEU(s) by its unique payment ID;
  - per scenario, we record: FEUs spanned, row distance, FEU distance, and how many FEUs make up the coverage domain;
  - deterministic; reported before running.

## 5. Evaluation: four measures, kept separate

| Measure | How | Deterministic? |
|---|---|---|
| **Correctness** | Components scored with the hybrid rubric's Correctness and Completeness. One blind agent judge, given the ground truth and the answers only. S1, S3 and S8 also checked by code (number, ID) | Partly |
| **Acquisition** | From the session trace: which evidence rows reached the model (ID and amount in the same row of a tool result), by which tool, at which call; coverage of the domain = distinct domain rows shown ÷ domain size | **Yes** (unique IDs make it exact) |
| **Support** | Every payment ID and amount the answer states is checked against rows actually shown. A claim of absence or completeness ("none", "complete", "the total") with domain coverage below 100% is **unsupported** | **Yes** for IDs, amounts and coverage; the judge for phrasing |
| **Effort** | Existing measures: calls by tool, tokens, time, steps, resumes, limit stops, curator use | Yes |

**Reading, per scenario:**
- **Positives:** well-founded, unfounded, misused evidence (acquired but misread), or an acquisition failure.
- **Negatives:** justified absence, unjustified absence, or missed evidence.

**Reused from existing work:**
- the ground-truth schema;
- the rubric and blind judging;
- `benchmark_metrics.py` effort measures;
- the session runner and session facts of repeat-001 (`analyse.py`).

## 6. Configuration

- **Code:** production at `HEAD`, unchanged.
- **Profile:** the 32k profile (`eval/profiles/qwen3.6-35b-a3b-32k.toml`). Default agent settings: 8 steps, prompt
  budget 27,648, up to 2 resumes, as in all the table research.
- **Model:** **Qwen3.6**, for speed and comparability. Gemma 4 is more accurate on tables (J-052), but 2–4 times
  slower. It could repeat selected scenarios afterwards if the results call for it.
- **Sampling:** one session per scenario.

## 7. Runtime estimate

| Step | Time |
|---|---|
| Generator, sweep, ground truth (preparation, no model) | about 2–3 hours of work |
| Ingestion into a scratch library (Docling on one 1,000-row DOCX; about 100 FEUs to embed) | a few minutes |
| Distribution labels (deterministic) | seconds |
| **10 sessions, Qwen3.6** | **about 15–40 min.** Recorded investigative sessions took 22–253 s; complete-coverage scenarios may run to the step limit (24 steps), about 3–5 min each |
| Optional 200-row copy, 2 sessions | about 5–10 min |
| Measures (deterministic) and one blind judge on 10 answers | about 15 min |

The whole evaluation takes **under an hour** of machine time.

## 8. Decisions for the reviewers

1. **Table:** the 1,000-row, 7-column payments register, and the three planted items with look-alikes.
2. **Scenarios:** the 10 above, to be amended or trimmed.
3. **The 200-row copy** for S8 and S9: yes or no.
4. **Model:** Qwen3.6, or Gemma 4.
5. **Approval to build:** the generator and ingestion into a scratch library. These are evaluation code, with no
   production change and no model calls before the sessions.

## Next stages (deferred, as the reviewers set out)

1. Several tables in one document.
2. Mixed table and prose evidence.
3. Several documents in a collection.
4. Controlled table-versus-prose comparisons, and real-world investigations.

The constructed-corpus design and the real-data feasibility check stay on file for these.
