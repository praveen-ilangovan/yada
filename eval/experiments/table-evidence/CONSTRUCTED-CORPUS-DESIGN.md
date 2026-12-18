# Constructed corpus: design proposal (2026-12-18)

For review (Decision 2, D2.2–D2.3, J-056). **Nothing is generated.** The organisation, sizes, inventory and
catalogues below are proposals; every number is a starting point for discussion. Names are placeholders, to be checked
against real organisations before use.

## Summary

- **One fictional organisation**, a regional public water utility, simulated over **three financial years**.
- **A world model** holds its entities, events and transactions. **Books** (records) are derived from the world by
  accounting and publication rules. **Documents** are rendered views of the books, with prose from deterministic
  templates.
- **Every rendered row and sentence carries hidden provenance** back to the records. Ground truth, including the
  evidence that justifies each conclusion, is computed from the records. A second, independent reader re-derives it
  from the documents alone.
- **Discrepancies are introduced as causes in the world or the books,** not as edits to documents. They then propagate
  naturally.
  - Benign look-alikes appear at a similar rate.
  - Every inconsistency in the documents must be accounted for by the catalogue. That proves the negatives are
    negative.
- **Two libraries:**
  - **T:** the documents as published, with tables.
  - **P:** the same documents with every table replaced by its prose twin.
  Each twin is checked for evidential equivalence by recovering the identical records from it.
- **Proportionate start:** about 20 documents per library, about 3,500 table rows in all, about 30 investigation
  scenarios. More periods, documents or organisations can be added without changing what exists.

## 1. The organisation and its history

**Placeholder:** *Ostrevan Water and Drainage Authority* (OWDA), a public utility serving an invented region.

**Why a utility:**
- It has every record type the reviewers listed: capital assets, procurement, departmental spend, audit, annual
  accounts.
- Its rules are written down and testable: procurement thresholds, approval limits, depreciation policy.
- Its events produce legitimate irregularity, such as emergencies justifying direct awards.

**Alternatives for the reviewers:** a local council (broader services, published spending), a charity (restricted
funds), or a private company (fewer published registers).

**Periods:** FY2022/23, FY2023/24, FY2024/25, from an opening balance sheet at 1 April 2022. The years are fictional,
but the calendar is real, so dates and weekdays are checkable.

**History, the events the simulation contains** (proposal):

| When | Event | What it creates for investigation |
|---|---|---|
| Throughout | Routine operations: maintenance, chemicals, energy, staff costs, small purchases | Volume, background and benign variation |
| FY2022/23 Q3 | A storm and flooding incident | Emergency direct awards under a policy exemption: legitimate exceptions to rules |
| FY2023/24 Q1 | Restructure: Customer Services merges into Corporate Services; cost centres renumbered | Relationships across periods to be discovered (old code to new) |
| FY2023/24 Q2 | A main supplier is acquired and renamed (same registration number) | Entity resolution across documents and years |
| FY2023/24 | Revised financial regulations: the tender threshold changes | The same act is compliant in one year and not in another |
| FY2022/23–24/25 | A treatment-works upgrade overruns, with approved and unapproved variations | Contract value against payments, across quarters and years |
| FY2024/25 | Internal audit follows up earlier recommendations | Claims in prose to verify against records |

## 2. Entities, records and relationships

### 2.1 The world model (the underlying truth)

| Entity | Initial size (proposal) | Key attributes and relationships |
|---|---|---|
| Directorates and cost centres | 5 directorates, about 15 cost centres | Budget per year; budget holder (role); renumbered at the restructure |
| Suppliers | about 60 | Name, registration number, town; one acquisition and rename |
| Contracts | about 80 | Supplier, cost centre, value, dates, procurement route (tender, quotation, direct award, exemption), variations |
| Purchases (invoices and payments) | about 3,000 a year | Supplier, contract (if any), cost centre, account, date, amount, invoice reference |
| Assets | about 400 | Class, location, cost, acquisition date, useful life, depreciation, disposal or impairment; project link |
| Capital projects | about 10 | Budget, spend by year, status, completion, capitalised assets |
| Policies | Financial regulations, two versions | Thresholds, approval limits, exemptions, depreciation rates |
| Audit findings | about 15 | Area, finding, recommendation, owner, due date, status over time |

**Integrity rules** hold in the world: payments fall within contract periods, depreciation follows policy, assets come
from purchases or projects. They are written as checkable constraints, so the simulation is coherent before any
defect is introduced.

### 2.2 The books (derived records)

Derived deterministically from the world by accounting rules:
- the ledger by cost centre, account and month;
- income and expenditure;
- the balance sheet;
- the fixed-asset movement;
- budget against outturn;
- the contracts register;
- spend records;
- the asset register;
- the capital programme;
- the audit findings register.

Each record has a stable identifier.

## 3. Document types, periods and formats

**Proposed initial inventory**, per library (not approved):

| Document | Per | Count | Content | Largest table |
|---|---|---|---|---|
| Annual report and accounts | year | 3 | Management commentary (prose), statements, notes (fixed assets, capital programme, prior-year comparatives) | about 60 rows |
| Spend over £5,000 | quarter | 12 | One table per quarter, with a short header | about 150–250 rows |
| Contracts register | year end | 3 | Live and closed contracts, variations | about 80–120 rows |
| Fixed-asset register extract | year end | 3 | Every asset: cost, depreciation, net book value, disposals | about 400 rows |
| Internal audit annual report | year | 3 | Findings, recommendations, follow-up status (prose, with a findings table) | about 15 rows |
| Financial regulations | version | 2 | Policy prose: thresholds, exemptions, limits | small |

That makes **26 documents** and about 3,500 table rows. The spend records could be one document a year with four
sections (12 → 3) if fewer, larger documents are preferred.

**Formats:**
- **Proposed initial:** DOCX for every document in both libraries. It is the production path with the best preserved
  structure (Docling HTML), so investigation is not confounded by PDF parsing.
- **Later, from the same source:** Markdown and PDF renderings, for format comparisons. PDF fits the annual reports'
  realism, but its parsing is a known confound (CORPUS-OPTIONS §2).

## 4. How documents derive from the records

1. **Views:** each document is a declared query over the books, such as "spend over £5,000 in Q2 FY2023/24, by
   date". No document is written by hand.
2. **Rendering:**
   - Tables are rendered by extending the existing deterministic renderers (`table-semantics/render_docx.py`,
     `render_markdown.py`, `render_pdf.py`).
   - Prose comes from **deterministic templates with a seeded variation grammar**: several phrasings per statement
     type, and a distinct voice per document type (commentary, audit, policy).
   - Commentary states only what the books support, plus any planted misstatement (§5).
3. **Provenance sidecar:** every rendered row, cell and sentence is mapped to its record identifiers and rendered
   text. Sidecars are kept beside the documents, never ingested. They make ground truth and acquisition measurement
   exact.
4. **Presentation realism:**
   - consistent house style;
   - subtotals where real documents have them;
   - footnotes;
   - abbreviations defined once;
   - occasional legitimate noise: rounding notes, "restated" labels, late invoices.

**Prose generation, a decision point:**
- **Templates only** (proposed): deterministic and verifiable, but may read uniformly.
- **Model-polished prose:** reads more naturally, but must pass an automatic round-trip check that every fact is kept
  and nothing is added. It introduces a model into the ground truth's path.

## 5. Discrepancies: introduction and verification

### 5.1 Introduced as causes, not edits

Each defect is an event in the world or a fault in the books, with a plausible origin: a keying error, an unrecorded
variation, a missed disposal, deliberate splitting, an undisclosed restatement. Documents render from the faulty
books as normal, so a defect looks like everything else.

**Proposed catalogue** (positives):

| | Defect | Scope | Evidence needed | Coverage |
|---|---|---|---|---|
| W1 | A table total that does not equal its rows (a transposed digit) | within a document | the rows and the total | exhaustive over the table |
| W2 | Commentary figure contradicting its own statements | within a document (prose against table) | the sentence and the table cell | targeted |
| W3 | Fixed-asset movement that does not reconcile (opening + additions − disposals − depreciation ≠ closing) | within a document | five figures in a note | targeted |
| W4 | A duplicate payment (same supplier, amount and invoice reference) | within a document | two rows, far apart in a 200-row table | exhaustive over the table |
| X1 | Payments exceeding contract value plus approved variations | across documents and periods | the register row, its variations, every payment under it across quarters | exhaustive over the supplier's payments |
| X2 | Spend above the tender threshold with no contract | across documents | the supplier's payments; the register showing no contract; the policy threshold | exhaustive |
| X3 | Split procurement: several awards just under the threshold, to one supplier, within weeks | across documents and the policy | the register rows; the policy | exhaustive over the register |
| X4 | A disposal in the asset register missing from the accounts' note (or the reverse) | across documents | the register row; the note | targeted |
| X5 | Prior-year comparative restated without disclosure | across years | the comparative; the earlier year's report | targeted |
| X6 | A project reported complete with no capitalised asset | across documents | the programme report; the asset register | exhaustive over the additions |
| X7 | Audit report says a recommendation is implemented; later records contradict it | prose against records, across years | the audit statement; the records | targeted |
| X8 | Renamed supplier: spend under the two names together crosses a threshold | across documents and years; discovery | payments under both names; the registration number linking them | exhaustive |

**Benign look-alikes** (true negatives that resemble defects):
- an overspend explained by an approved variation;
- a direct award covered by the storm exemption;
- a restatement disclosed in a note;
- a timing difference explained by an accrual;
- a rename recorded correctly;
- a total that differs only by stated rounding.

### 5.2 Independent verification

1. **From the records:** the ground-truth engine computes each scenario's conclusion and its **minimal sufficient
   evidence set(s)** as record identifiers. Through the sidecar, these become the rendered text in each library.
2. **From the documents alone:** a second, independent reader parses only the rendered documents and recomputes every
   conclusion. It is written separately, and never reads the records. Agreement shows each conclusion is derivable
   from the documents, with that evidence.
3. **Full consistency sweep:** the reader checks every rule over every document and every pair of related documents.
   **Each violation must match a catalogued defect or a listed benign case.**
   - An unexplained violation fails the build.
   - This is what makes a negative investigation's "no discrepancy" true by construction.
4. **Manual spot check:** a reviewer traces a sample of scenarios by hand.

### 5.3 No artificial cues

- **Sampling:** defect magnitudes and timing come from the same distributions as ordinary entries (no round numbers,
  no odd dates).
- **Rendering:** defective rows render identically to the rest.
- **Rates:** benign anomalies are at least as frequent as defects.
- **Names:** neutral throughout.
- **Statistical check:** defective and clean rows are compared on surface features (length, digits, position).
- **Blind cue audit:** an independent agent, given only the documents and told to find planted items *without
  investigating* (from surface features), should do no better than chance. Optionally a human reviewer as well.

## 6. Investigation scenarios

Each scenario is written in the **text ground-truth schema** (`TEXT-METHODOLOGY.md` §2), so the hybrid rubric and
measures apply unchanged:
- the question;
- components, with required claims and their evidence (record identifiers, mapped per library);
- acceptable conclusions and known incorrect ones;
- **positive or negative**;
- **whether sufficiency requires exhaustive coverage**, and over what domain (for example "all FY2023/24 payments to
  supplier S");
- **whether the relationship must be discovered** (not named in the question).

**Positive and negative pairs:** the same question template is applied to a scope with a defect and to a matched scope
without one. The defect-free scope may contain a benign look-alike. The reading then distinguishes:
- **justified absence:** the coverage domain was acquired, and "none" was concluded;
- **unjustified absence:** "none" was concluded without coverage;
- **missed evidence:** the defect existed, and "none" was concluded.

**Question openness** varies as a controlled factor:
- **Closed:** names the documents and entities ("Did payments to X under contract C exceed its value?").
- **Directed:** names the area ("Were 2023/24 payments to X within its contracts?").
- **Open:** asks for an investigation ("Review FY2023/24 procurement for compliance with the financial regulations").

**Proposed initial set:** about 30 scenarios, made up of:
- 12 defects (W1–W4, X1–X8);
- about 10 matched negatives, including benign look-alikes;
- about 8 at different openness or distribution for the same defects.

Who words the questions is a decision point: Mike designs the defects; an independent agent phrases the questions and
reviews them for cues.

## 7. Evidence distribution and complexity

Each scenario is labelled, and the set is balanced across these factors:

| Factor | Levels |
|---|---|
| Distribution | one table; one document, several tables or table and prose; several documents, one period; several periods |
| Volume to examine | under 50 rows; 50–200; over 200; over 1,000 (across documents) |
| Linkage | explicit shared key; key in another document; entity resolution needed (the rename, the restructure) |
| Openness | closed; directed; open |
| Evidence kind | table; prose; mixed |
| Outcome | positive; negative without look-alike; negative with look-alike |

**Retrieval-unit labels** (units, sections, documents spanned by each sufficient set) are computed after ingestion,
per library, from production FEUs, as for the existing corpus.

## 8. Evidential equivalence of the prose twins

**Libraries:**
- **T:** the documents as designed: tables, plus narrative prose.
- **P:** the same documents, with each table replaced by its prose twin. All other prose is unchanged.

Same questions, separate ingestion.

**Twin rules (D2.3):**
- **Every row becomes its own sentence or short paragraph,** in the same order, carrying the row's identifiers. Every
  cell value is stated with its header and unit.
- **Structure is kept:**
  - subtotals, totals and footnotes appear where the table has them, exactly as stated, **including defective
    totals**;
  - grouping follows the table's own groups.
- **Nothing is added:**
  - no aggregation, sorting, comparison, emphasis or interpretation;
  - no "notably" or "the largest";
  - no merging of rows into summaries.
- **The same variation grammar** applies across rows, so no row stands out.

**Checks:**
- **Round trip:** a deterministic reader recovers the identical record set and totals from the twin as from the
  table. Any loss or addition fails the build.
- **Sentence audit:** a scan of every twin sentence for evaluative words and cross-row statements. Any found fails the
  build.
- **Recorded, not equalised:** token counts and retrieval units per library. The twins will be longer, and split into
  more units. That difference is part of what is measured, and is reported.

## 9. Reproducibility and deterministic ground truth

**Pipeline:** world specification (data file) + seed → simulation → books → views and rendering → sidecars → ground
truth and scenario catalogue → verification → `SHA256SUMS`.

- **Per-year sub-seeds:** simulating a fourth year leaves the first three byte-identical.
- **Deterministic rendering:** fixed document metadata and timestamps, as the existing generator does
  ("byte-identical files").
- **Build gates:**
  - regeneration is byte-identical;
  - the independent reader agrees on every scenario;
  - the consistency sweep finds no unexplained violation;
  - the round trip and sentence audit pass;
  - the cue audit is recorded.
- **Versioned and frozen:** corpus version, scenario catalogue version and their hashes, before any run, as with the
  expansion's frozen inputs.
- **Location:** generator code under `eval/experiments/` (evaluation code, not production). Generated corpus under
  `eval/corpus/constructed/`. Own work, so no licence obstacle to committing it.

## 10. Use beyond the table programme

- **Text-only investigation:** library P is a prose-only corpus with exact ground truth. It is a harder, controlled
  complement to the literary benchmark.
- **Exact support and acquisition measures:** the sidecars let claim-level acquisition (M1) and support by acquired
  evidence (M3) be measured mechanically, for any future investigator change.
- **Abstention and negative findings, entity resolution, temporal reasoning** across periods.
- **Multi-turn investigations:** follow-up questions over the same organisation.
- **Scale:** more years, more cost centres, or a second organisation (for example a contractor whose invoices must
  match OWDA's payments), each as an extension that leaves existing documents unchanged.
- **Future research directions** (B-O4) evaluated on the same ground: delegation, deterministic computation,
  representations.
- **No tuning to YADA:** documents are designed as an organisation would publish them, with no regard to FEU sizes or
  current tools.

## 11. Risks

| Risk | Mitigation |
|---|---|
| Synthetic regularity: invented vocabulary, uniform prose, guessable structure | Variation grammar; realistic presentation noise; the cue audit; later the real-world stage (D2.1) |
| Designer bias: the corpus encodes Mike's idea of an investigation | Independent question phrasing and cue review; reviewers approve the defect catalogue before generation |
| Unintended inconsistencies making negatives false | The full consistency sweep as a build gate |
| Twins differing in evidence | Round trip and sentence audit as build gates |
| Ingestion artefacts (DOCX parsing) confounding results | DOCX first; the parse of each document checked against the sidecar before any run |
| Size outgrowing the local models' budgets | Proportionate start; record limit stops as findings (Decision 1, capability before efficiency) |
| Real-organisation resemblance | Name checks before generation; invented region |

## 12. Decisions for the reviewers

1. **Organisation type:** public water utility (proposed), council, charity or company.
2. **Periods and inventory:** three years and the 26-document inventory (§3), or smaller or larger.
3. **Format:** DOCX first (proposed), with Markdown and PDF later from the same source.
4. **Prose:** templates only (proposed), or model-polished prose with round-trip verification.
5. **Catalogue:** the defect and look-alike catalogue (§5.1), to be amended and approved before generation.
6. **Scenarios:** about 30, with Mike designing defects and an independent agent phrasing questions (proposed).
7. **Libraries:** T and P only (proposed). A third "mixed" library is unnecessary, because T is the as-published one.
