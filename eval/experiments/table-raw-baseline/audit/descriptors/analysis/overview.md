# Descriptor audit: the eight BERT table descriptors (describe-v4, validation-011 method)

Status: **inspection only, for joint review.** Nothing was generated, embedded, searched or changed. The report is
assembled by `build.py` from the preserved artefacts. Every descriptor, input and raw unit appears in full in §6.

## 1. Scope, sources and the main observations

**What is audited.** The eight descriptors embedded in the Descriptor conditions of the raw-table baseline:
- T1, T2, T3, T6 and T8 are validation 011's own;
- T4, T5 and T7 were generated for the Descriptor condition by validation 011's assembler, prompt, model and options
  (`../../descriptor/`).

**Sources, read only:**
- the input records (`record.json`: the prompt as sent, the image, the descriptor, token counts);
- the Raw condition's units (`runs/bert/run-001`);
- the split and single descriptor units (`runs/bert/descriptor-001`, `descriptor-single-001`);
- the retrieval rankings (`descriptor-single-001/comparison.json`);
- Experiment 02's reference transcriptions;
- the approved prompt (`table-descriptor-a1/prompts/describe-v4.md`).

**How the content was classified.** Each non-empty line of each descriptor was labelled with one category
(`labels.json`). The categories are:
- S, subject and purpose;
- D, dimensions, entities and measurements;
- V, values from the table;
- C, context needed to interpret it;
- X, context that does not identify it;
- P, findings from the prose;
- N, a neighbouring table or section;
- M, framing.

Mixed lines carry their dominant label and are noted. The labelling is mine. It is one reader's judgement, checkable
line by line in §6.

**Observed (evidence in §2–§3, §6):**

1. **Less than half of the descriptor text is about the table.**
   - Across the eight, 44% of characters describe the table itself (S+D+V+C).
   - 26% is about a neighbouring table or section (N), 16% about the section's methods and settings (X), and 9% is
     the authors' findings from the prose (P).
2. **Three descriptors are mostly about another section** (T3, T4, T6: 62–65% N).
   - YADA's PDF parser places these tables under the preceding section heading, and validation 011 uses the table's
     section as context.
   - So T3 (SQuAD 2.0) is described with SQuAD 1.1's method, T4 (SWAG) as "applying the BERT model to the SQuAD v2.0
     reading comprehension task", and T6 (model size) as the Section 5.3 named-entity-recognition study.
   - T5, whose block sits directly under "5 Ablation Studies", received the whole of Section 5 (7,799 characters,
     2,040 input tokens). Its descriptor gives more space to Sections 5.2 and 5.3 than to Table 5.
3. **Values are rare.**
   - 6% of characters are values read from the table.
   - Four descriptors contain no value from their table (T1 apart from two training-set sizes, T3, T5, T8).
   - Most of the 24 questions with a gold table ask for values (lookup 8, comparison 7, derived 3).
4. **The prompt's rules are broken in the output.**
   - Five descriptors restate the prose's conclusions (P > 0), often under headings like "Summary of Findings".
   - One (T6) derives a trend from the table ("accuracy scores generally increase").
   - Seven of the eight describe the surrounding section's method, settings or other sections (all but T8), against
     "Use the context to understand the content, not to describe the surrounding document". T8 too frames the
     surrounding text and restates its conclusions.
5. **Factual errors appear where the context is wrong.**
   - T3 and T4 attribute another section's training settings to their table.
   - T6 miscounts its rows (five for six), and T1 says "nine specific tasks" for eight.
6. **Descriptors are longer than the raw tables they replace.** The whole descriptor's embedding input is 1.7–5.2
   times the raw unit’s (545–924 tokens against 130–466).
7. **The two descriptors that are mostly about their table (T7 68%, T8 75%) are still not ranked above Raw.**
   - T7: Raw 1 and 1; Single 2 and 3.
   - T8: Raw 1, 2, 1, 3; Single 3, 2, 3, 3.
   - No descriptor, split or single, ranked first under semantic search where Raw did not.
