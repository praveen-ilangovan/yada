## 4. The describe-v4 prompt: instructions that may drive verbosity, leakage and non-identifying content

The prompt (verbatim in §4.1) has an opening instruction, three rules, and two slots:
- `{{CONTEXT}}`: document metadata and the section path;
- `{{TABLE}}`: as validation 011 assembles it, headed "SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is
  marked TARGET)". It holds the whole containing section, with the target between markers.

It was approved as the scope of any knowledge descriptor (journal J-020): "a faithful textual description of what the
content is about and what knowledge it contains, for knowledge discovery, not investigation". Discoverability was the
intended use. Each row below separates what is observed in the eight outputs from what is hypothesised about its cause.

| # | Instruction or input feature | Observed in the outputs | Hypothesis (not tested) |
|---|---|---|---|
| 1 | "You will be given content from a document, with context from around it. Write a faithful description of what the content is about …". The word "content" is never tied to the TARGET; the only pointer to the table is the assembly's marker. The `{{TABLE}}` slot is headed "SECTION CONTENT". | All eight open with "The provided content …" and describe the section: "describes the experimental evaluation of …", "is from Section 5", "describes an ablation study (Section 5.3)". Four use the section's own structure as headings (T1 "Methodology", T2 "Task Definition…", T5 "Section 5.1/5.2/5.3", T6/T7 "Content Overview"). | The model reads "content" as everything under "SECTION CONTENT", not only the marked table. The prompt's wording and the assembly's heading together make the section the object of description. |
| 2 | "… and what knowledge it contains" | Methods, formulas and training settings are described as knowledge: X 16% overall; T2 47%, T1 38%. | "Knowledge it contains" invites summarising every piece of knowledge in what was given, not what identifies the table. |
| 3 | "… and what its terms, units and notation mean" | The context's notation is defined at length: S, E, Tᵢ, Pᵢ, span scores (T2, T3), s_null, ŝᵢⱼ, τ (T4). Only T8's notation definitions (MASK, SAME, RND) are the table's own. | The notation instruction is applied to all notation in the input. |
| 4 | "… so that someone who has not seen it can understand what information it holds" | Background is spelled out: SQuAD's 100k question pairs (T2); why feature-based approaches help (T6, T7). | Writing for a reader without the source encourages self-contained explanation, hence length. |
| 5 | "Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it." | Five descriptors restate the prose's conclusions, mostly attributed to the text ("The text summarizes…", "Summary of Findings Presented"): T1, T2, T5, T7, T8, 9% overall. One derives a trend itself (T6). T5 presents the prose's findings as "The table shows …". | The rule forbids *deriving*; restating the authors' findings is not derivation, and the third rule ("State only what the content and its context support", row 7) licenses it. |
| 6 | "Use the context to understand the content, not to describe the surrounding document." | Broken in seven of eight (all but T8). X+P+N is 51% of all characters. | The rule cannot separate context from content when both arrive in the same slot under one heading (row 1). The model may also not treat the section it was given as "the surrounding document". |
| 7 | "State only what the content and its context support." | Errors follow wrong context, not invention: T3 and T4 take another section's settings because those are in their input. One hedge (T8: units "likely accuracy or F1"). | The rule works against invention but not against misattribution: the model states what its (wrong) context supports. |
| 8 | No instruction on length, on focus, on what distinguishes the table, or on values | Output 558–941 tokens. The embedded descriptor is 1.7–5.2× the raw unit. 6% of characters are table values; four descriptors give none. | Without a focus instruction the model covers everything given. The scope decision (discovery, not investigation) leaves values unaddressed, while most of this question set asks for values. |
| 9 | Not the prompt: the assembly takes YADA's reported section as context | T3, T4 and T6 got the preceding section (62–65% N). T5 got all of Section 5 (2,040 input tokens, 41% N). | Correct context would remove most N content for these four. It depends on PDF reading order, outside the descriptor method. |

**Evidence against a pure prompt explanation.** T7 and T8 were produced by the same prompt with correct or narrow
context. They are 68% and 75% about their tables. Most of the leakage in T3–T6 therefore traces to the input
assembly and the parser's section placement (rows 1 and 9). Verbosity, method summaries and prose findings appear
even with correct context (T1, T2, T7), which points to the instructions (rows 2–5 and 8).
