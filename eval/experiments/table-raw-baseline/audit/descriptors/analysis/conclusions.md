## 5. What the audit supports, for the decision on one more refinement

Raw table content is the baseline. A representation is worth adding only where it makes tables more discoverable
than raw content does.

### 5.1 Established by this audit (observed)

- **The descriptors do not consistently describe their table.** Their content is 44% about the table and 56% framing,
  section method, prose findings, or another section.
- **Two separable causes produce that.**
  - **Input assembly and the PDF parser's section placement.** Three tables were given the wrong section and one the
    whole chapter (T3–T6, 41–65% neighbouring content).
  - **The prompt's broad scope.** Even with correct context, descriptors summarise method, notation and the authors'
    findings (T1, T2, T7: 28–58% X+P).
- **Descriptors carry few values.** 6% of characters, and none at all in four descriptors. Raw tables are mostly
  values, and most of these questions ask for them.
- **Descriptors are longer than the raw tables.** Their embedding inputs are 1.7–5.2 times the raw units'.
- **The best descriptors here (T7, T8) did not outrank the raw tables** under semantic search. They were 68–75% about
  their table, with correct context.
- **The only discoverability gain over raw content observed anywhere in these runs is lexical.** Split descriptors
  ranked the gold table first in `any` mode for 5 questions where Raw did not, by spelling out terms the table
  abbreviates.

### 5.2 Not established (hypotheses a refinement would test)

- **Whether a descriptor confined to the target table, with correct context, would rank at least as high as raw
  content semantically.** T7 and T8 suggest it might approach Raw but not exceed it; that is two tables.
- **Whether its lexical advantage would remain** if method and prose findings were removed. The added terms come
  partly from the context: "Named Entity Recognition", "feature-based approach".
- **Whether the pattern holds outside this PDF.** In Markdown and DOCX, YADA's section placement differs. DOCX
  captions are separate blocks, and Markdown tables sit in their author's section.

### 5.3 What a single refinement would have to change, if one is made

This is listed for the decision, not proposed. Each item maps to an observed cause, and none is a change made here.
1. **Scope the description to the marked table**, with the section as interpretation only. This addresses prompt
   rows 1, 2 and 6, and the 16% X and 9% P.
2. **Exclude the authors' findings and methods** that do not identify the table (row 5).
3. **Correct context.** The section that discusses the table, not the one YADA's reading order assigns. This is a
   parser and assembly matter (row 9), outside the descriptor prompt, and it affects any representation that uses
   section context.
4. **Decide whether identifying values or row and column labels belong in a discovery descriptor.** The approved
   scope leaves this open, and these questions mostly ask for values.

A refinement that changed 1–4 would be a different descriptor method from the approved baseline. Its results would
not speak for validation 011's.

### 5.4 Mike's reading (for the reviewers to accept or reject)

- **The semantic case for a descriptor over raw content is weak.** The audit shows why the descriptors failed
  (mostly fixable inputs and scope). But even the well-formed ones did not beat raw content, and the questions that
  matter most for tables, lookups and comparisons, favour the raw values.
- **The lexical gain is real but small** (5 questions), and might be achievable more cheaply. Those terms could come
  from the caption or column headers rather than a generated description. That is untested.
- **Two paths are open:**
  - **Park.** Park descriptor research and proceed with raw table representation, recording the lexical
    complementarity and the section-placement problem as open items.
  - **One cross-document refinement.** If the reviewers want it, scope it to items 1–3 above and judge it only on
    whether it beats Raw, with Raw always present.
