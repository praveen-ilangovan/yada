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

## 2. Measurements across the eight descriptors

### 2.1 Token counts

Raw: the raw unit's embedding input (Ollama). Descriptor input: the describe-v4 prompt as sent, text and image, as the descriptor model counted it. Output: the descriptor model's generated tokens. Embedded: the whole descriptor's embedding input (Ollama); Split: its two units' embedding inputs.

| Table | Raw (chars) | Raw tokens | Descriptor input (chars of text) | Input tokens | Output tokens | Descriptor (chars) | Embedded tokens | Split units' tokens |
|---|---|---|---|---|---|---|---|---|
| T1 GLUE test results | 954 | 466 | 3069 | 1127 | 814 | 3286 | 794 | 433 + 362 |
| T2 SQuAD 1.1 results | 569 | 290 | 3085 | 1044 | 941 | 3462 | 924 | 428 + 497 |
| T3 SQuAD 2.0 results | 368 | 187 | 3085 | 984 | 572 | 2145 | 559 | 159 + 400 |
| T4 SWAG Dev and Test accuracies | 284 | 130 | 2244 | 749 | 695 | 2709 | 678 | 421 + 258 |
| T5 Ablation over the pre-training tasks | 556 | 246 | 7799 | 2040 | 769 | 3243 | 755 | 451 + 305 |
| T6 Ablation over BERT model size | 427 | 261 | 3043 | 866 | 558 | 2498 | 545 | 364 + 182 |
| T7 CoNLL-2003 Named Entity Recognition results | 588 | 226 | 3043 | 926 | 628 | 2682 | 612 | 254 + 359 |
| T8 Ablation over different masking strategies | 296 | 194 | 2774 | 773 | 656 | 2947 | 631 | 323 + 309 |

### 2.2 What the descriptors contain (share of characters, by line label)

Each non-empty line of each descriptor carries one label (`labels.json`, with the scheme and mixed lines). Shares are of the labelled characters.

| Table | Subject and purpose (S) | Dimensions, entities, measurements (D) | Values from the table (V) | Context needed to interpret (C) | Context not identifying the table (X) | Findings from the prose (P) | Neighbouring table or section (N) | Framing and headings (M) | About the table (S+D+V+C) |
|---|---|---|---|---|---|---|---|---|---|
| T1 | 20% | 8% | 0% | 10% | 38% | 20% | 0% | 5% | **38%** |
| T2 | 11% | 10% | 18% | 0% | 47% | 10% | 0% | 5% | **39%** |
| T3 | 14% | 17% | 0% | 4% | 0% | 0% | 62% | 2% | **36%** |
| T4 | 14% | 8% | 5% | 9% | 0% | 0% | 62% | 3% | **36%** |
| T5 | 4% | 3% | 0% | 20% | 14% | 12% | 41% | 4% | **28%** |
| T6 | 7% | 11% | 14% | 0% | 0% | 0% | 65% | 3% | **32%** |
| T7 | 18% | 20% | 10% | 21% | 14% | 14% | 0% | 5% | **68%** |
| T8 | 14% | 30% | 0% | 30% | 0% | 12% | 0% | 13% | **75%** |
| All | 13% | 13% | 6% | 12% | 16% | 9% | 26% | 5% | **44%** |

### 2.3 Errors, omissions, redundancy and unsupported statements

| Table | Errors | Omissions | Redundancy | Unsupported |
|---|---|---|---|---|
| T1 | Says the table covers 'nine specific tasks'; it has eight task columns (WNLI is excluded, as the caption and the description itself say) and lists eight. | No result values: no row of the table is given (only two training-set sizes, 392k and 2.5k), and the Average column's values are absent. | – | – |
| T2 | – | The two leaderboard systems (#1 nlnet, #2 QANet) and the published systems' values are not given. | – | – |
| T3 | Presents SQuAD v1.1's training settings (3 epochs, 5e-5, batch 32) and span formulation as this table's; the SQuAD 2.0 model used 2 epochs and batch 48 (Section 4.3, not in the input). | No values at all: neither BERT's 83.1 test F1 nor any other system's scores.<br>SQuAD 2.0's defining feature (unanswerable questions) is absent: its section is not in the input. | – | – |
| T4 | Frames the content as 'applying the BERT model to the SQuAD v2.0 reading comprehension task'; the table is SWAG.<br>Attributes SQuAD 2.0's training settings (2 epochs, batch 48) and its '+5.1 F1' claim to the content; SWAG used 3 epochs, 2e-5, batch 16 (Section 4.4, not in the input). | SWAG is named only through the caption; what SWAG is (sentence-pair completion, commonsense inference) is absent: its section is not in the input. | – | – |
| T5 | – | No values from the table. | – | 'The table shows that removing NSP significantly reduces performance on QNLI, MNLI, and SQuAD' restates the prose's claim as a reading of the table. |
| T6 | 'The table lists five configurations'; it has six.<br>Frames the content as the Section 5.3 feature-based study (NER); Table 6 is about model size (Section 5.2, not in the input). | Its own explanatory text (Section 5.2: model size, 'strict accuracy improvement', parameter counts) is absent from the input, so absent from the description.<br>Only two values (perplexity 5.84 and 3.23). | – | 'accuracy scores generally increase across all listed tasks': a trend derived from the table, which the prompt forbids; nothing in its input states it. |
| T7 | – | Test F1 values of the feature-based rows are not given (the table has none: '-'); not an omission of the description. | – | – |
| T8 | – | No values from the table (e.g. 84.2, 95.4, 94.9). | MASK, SAME and RND are defined twice (lines 9-11 and 20-22). | Hedges the unit of the scores ('likely accuracy or F1 score, though units are not explicitly defined in the snippet'). |

### 2.4 Retrieval of each table (gold-table rank)

For questions with several gold tables (R12, R13) the rank is that of the best of them, so it repeats under each of its tables.

| Table | Question | Need | Raw sem. | Split sem. | Single sem. | Raw lex. any | Split lex. any | Single lex. any |
|---|---|---|---|---|---|---|---|---|
| T1 | R01: number of training examples in MNLI | lookup | 2 | 46 | 39 | 1 | 1 | 1 |
| T1 | R06: difference in average GLUE score between BERT base and BERT large | derived | 2 | 2 | 2 | 1 | 1 | 1 |
| T1 | R13: how accurately does BERT classify the sentiment of sentences | conceptual | 5 | 17 | 16 | 33 | 6 | 11 |
| T1 | N06: BERT-Large's GLUE score is given as 80.5 in one place and 82.1 in another. Why? | conceptual | 1 | 2 | 2 | 1 | 2 | 4 |
| T1 | N07: What metric is reported for STS-B in the GLUE results? | notation | 1 | 4 | 4 | 1 | 1 | 2 |
| T2 | R04: SQuAD v1.1 dev and test EM and F1 scores | lookup | 2 | 7 | 5 | 2 | 1 | 1 |
| T2 | R12: comparing question answering systems with human performance | comparison | 3 | 2 | 2 | 5 | 1 | 1 |
| T2 | N09: What was the best test F1 among the published systems on SQuAD 1.1? | comparison | 2 | 7 | 5 | 2 | 2 | 2 |
| T2 | N10: How much did TriviaQA fine-tuning add to single BERT-Large's SQuAD 1.1 dev F1? | derived | 1 | 3 | 5 | 1 | 1 | 1 |
| T3 | R03: BERT large test F1 on SQuAD 2.0 | lookup | 1 | 1 | 4 | 1 | 4 | 3 |
| T3 | R11: did BERT beat the best leaderboard system on SQuAD 2.0 | comparison | 1 | 1 | 4 | 2 | 3 | 3 |
| T3 | R12: comparing question answering systems with human performance | comparison | 3 | 2 | 2 | 5 | 1 | 1 |
| T4 | N01: What accuracy did BERT-Large achieve on the SWAG test set? | lookup | 1 | 2 | 2 | 1 | 1 | 1 |
| T4 | N02: How well did human experts do on SWAG, and how was that measured? | notation | 1 | 1 | 2 | 1 | 1 | 1 |
| T5 | R13: how accurately does BERT classify the sentiment of sentences | conceptual | 5 | 17 | 16 | 33 | 6 | 11 |
| T5 | N05: Which task's accuracy dropped most when next sentence prediction was removed? | derived | 2 | 21 | 33 | 6 | 9 | 9 |
| T6 | R02: language model perplexity of the 24-layer BERT | lookup | 1 | 1 | 25 | 1 | 1 | 1 |
| T6 | R05: which BERT model size gave the best MRPC accuracy | comparison | 1 | 4 | 13 | 3 | 4 | 5 |
| T6 | R09: effect of the number of transformer layers and attention heads on accuracy | conceptual | 2 | 5 | 21 | 2 | 4 | 4 |
| T6 | R13: how accurately does BERT classify the sentiment of sentences | conceptual | 5 | 17 | 16 | 33 | 6 | 11 |
| T6 | N08: With 6 layers, which hidden size and number of attention heads gave the better MNLI accuracy? | comparison | 1 | 9 | 16 | 1 | 1 | 1 |
| T7 | N03: Which feature-based layer combination came closest to fine-tuning on CoNLL-2003 NER? | comparison | 1 | 7 | 2 | 3 | 1 | 2 |
| T7 | N04: What dev F1 did the embeddings-only feature-based approach get on NER? | lookup | 1 | 6 | 3 | 3 | 1 | 1 |
| T8 | R07: which masking strategy works best for feature-based NER | comparison | 1 | 2 | 3 | 2 | 2 | 2 |
| T8 | R08: how the masking strategy in pre-training affects fine-tuning and feature-based results | conceptual | 2 | 2 | 2 | 3 | 1 | 1 |
| T8 | R10: masking rates MASK SAME RND fine-tune feature-based | lookup | 1 | 2 | 3 | 1 | 1 | 1 |
| T8 | N11: What fine-tuned MNLI accuracy did BERT get when masking used only random tokens? | lookup | 3 | 3 | 3 | 11 | 4 | 2 |

## 3. Tables 6 and 7: same input context, opposite retrieval behaviour

### 3.1 What each received (observed)

- **Both tables are blocks of the same section in YADA's parse:** "5.3 Feature-based Approach with BERT". The parser
  places Table 6 (model size) there because, in reading order, the 5.3 heading comes before it on the page.
- **Their two prompts are the same text** (3,043 characters each). The section paragraphs are identical, and so is
  their NER-and-feature-based content. They differ only in which table is marked TARGET and which is a placeholder
  ("[Table: contents not included]"), plus the image.
- **Table 6's own discussion, Section 5.2 "Effect of Model Size", is not in its input.** That is where the paper
  explains Table 6: "larger models lead to a strict accuracy improvement", parameter counts, LM perplexity.
  Section 5.2 appears only in Table 5's input, because Table 5's block sits directly under "5 Ablation Studies", whose
  span holds 5.1–5.3. Table 5's descriptor accordingly has a paragraph on model size (§6.5, line 13).

### 3.2 What each descriptor says (observed, §6.6 and §6.7)

| | T6 (model size) | T7 (NER) |
|---|---|---|
| Opening subject | "an ablation study (Section 5.3) … comparing … the fine-tuning approach and the feature-based approach" | the same opening, which here is the table's real subject |
| Share about the table (S+D+V+C) | 32% | 68% |
| Share about another table or section (N) | 65%: the NER method (lines 0–9) and Table 7's results (line 24) | 0% |
| Values | 2 (perplexity 5.84 and 3.23) | 3 (96.6, 92.8, 96.1) |
| Errors | "five configurations" (six); a derived trend ("accuracy scores generally increase") | none found |
| Ends with | "Results Summary": Table 7's 0.3 F1 finding | "Summary Text": the same finding, which belongs to it |

So the same paragraphs make T7's descriptor coherent and T6's mostly about something else.

### 3.3 How that matches their retrieval (observed ranks; the explanation is a hypothesis)

| Question (gold) | Raw | Split | Single |
|---|---|---|---|
| R02 perplexity of the 24-layer BERT (T6) | 1 | 1 | 25 |
| R05 best MRPC by model size (T6) | 1 | 4 | 13 |
| R09 layers and heads vs accuracy (T6) | 2 | 5 | 21 |
| N08 6-layer configurations (T6) | 1 | 9 | 16 |
| N03 best feature-based layers (T7) | 1 | 7 | 2 |
| N04 embeddings-only NER (T7) | 1 | 6 | 3 |

- **T6 split.** The first unit holds the NER overview and Table 6's column definitions (#L, #H, #A, "LM (ppl)"). The
  column definitions are enough to match R02, which ranked first. Embedded whole, the 65% of NER text dominates the
  vector, and Table 6 drops out of the top 5 for every question.
- **T7 split.** The first unit holds only the method (WordPiece, BiLSTM), and the second the table and its findings.
  Neither half carries both the task (CoNLL NER, feature-based) and the row labels, so both rank low (6–7). Whole,
  they are together, and the descriptor ranks 2–3.
- **Both directions have one explanation.** The descriptor's text is a mixture, and the embedding of a mixture sits
  between its parts (`descriptor-single-001/FINDINGS.md` §3).
  - A table described amid another section's content is discoverable only when a unit happens to isolate its own
    part (T6 split).
  - A table described amid its own section's content is discoverable when the description stays whole (T7 single).
- **Even T7 at its best does not reach Raw.** Its whole descriptor ranks 2 and 3, where the raw table, holding
  "Concat Last Four Hidden 96.1" and "Embeddings 91.0" verbatim, ranks first for both.

### 3.4 What Tables 6 and 7 show

- **For T6, the wrong context comes from YADA's PDF reading order.** validation 011's assembly faithfully uses the
  section YADA reports, and the prompt cannot make the model describe a table whose explanatory text it never
  received.
- **For T7, the context is right and the descriptor is mostly about the table** (68%). It still adds method text
  (14%) and prose findings (14%), and it is still outranked by the raw table for value questions.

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

### 4.1 The approved prompt, verbatim (`table-descriptor-a1/prompts/describe-v4.md`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

{{CONTEXT}}

{{TABLE}}
```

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

## 6. Artefacts, in full, per table

For each table: the original table, the raw representation, the complete descriptor input, the complete descriptor, its line labels, and its two split units. Nothing is abridged.

### 6.1 T1: GLUE test results

**Analysis.**

- **Context.** Correct (4.1 GLUE).
- **Subject.** Stated well: GLUE test results comparing BERT with prior systems.
- **About the table.** 38%, mostly the measurement per task (from the caption), the training-set-size row and the
  Average note (C), all of which identify the table.
- **The rest.** 38% is fine-tuning method (X) and 20% the prose's findings (P), including the leaderboard score of
  80.5, which is not in the table.
- **Values.** No row of results appears.
- **Errors.** "Nine specific tasks" for eight.
- **Retrieval.** Weak on the training-examples question (R01: Single 39, Raw 2); close to Raw where the prose's
  findings match the question (R06: 2 in all three; N06: 2 against Raw's 1).

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| R01: number of training examples in MNLI | 2 | 46 | 39 | 1 | 1 | 1 |
| R06: difference in average GLUE score between BERT base and BERT large | 2 | 2 | 2 | 1 | 1 | 1 |
| R13: how accurately does BERT classify the sentiment of sentences | 5 | 17 | 16 | 33 | 6 | 11 |
| N06: BERT-Large's GLUE score is given as 80.5 in one place and 82.1 in another. Why? | 1 | 2 | 2 | 1 | 2 | 4 |
| N07: What metric is reported for STS-B in the GLUE results? | 1 | 4 | 4 | 1 | 1 | 2 |

**Tokens.** Raw 466; descriptor input 1127 (text and image); descriptor output 814; descriptor embedded whole 794, split 433 + 362.

#### Original table

Experiment 02's reference transcription (`table-retrieval/tables/BT1.md`; numbers verified against the PDF text layer):

**Table 1: GLUE Test results, scored by the evaluation server (https://gluebenchmark.com/leaderboard). The number below each task denotes the number of training examples. The "Average" column is slightly different than the official GLUE score, since we exclude the problematic WNLI set. BERT and OpenAI GPT are single-model, single task. F1 scores are reported for QQP and MRPC, Spearman correlations are reported for STS-B, and accuracy scores are reported for the other tasks. We exclude entries that use BERT as one of their components.**

| System | MNLI-(m/mm) | QQP | QNLI | SST-2 | CoLA | STS-B | MRPC | RTE | Average |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|  | 392k | 363k | 108k | 67k | 8.5k | 5.7k | 3.5k | 2.5k | - |
| Pre-OpenAI SOTA | 80.6/80.1 | 66.1 | 82.3 | 93.2 | 35.0 | 81.0 | 86.0 | 61.7 | 74.0 |
| BiLSTM+ELMo+Attn | 76.4/76.1 | 64.8 | 79.8 | 90.4 | 36.0 | 73.3 | 84.9 | 56.8 | 71.0 |
| OpenAI GPT | 82.1/81.4 | 70.3 | 87.4 | 91.3 | 45.4 | 80.0 | 82.3 | 56.0 | 75.1 |
| BERT BASE | 84.6/83.4 | 71.2 | 90.5 | 93.5 | 52.1 | 85.8 | 88.9 | 66.4 | 79.6 |
| BERT LARGE | 86.7/85.9 | 72.1 | 92.7 | 94.9 | 60.5 | 86.5 | 89.3 | 70.1 | 82.1 |

![T1 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T1-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
System MNLI-(m/mm) QQP QNLI SST-2 CoLA STS-B MRPC RTE Average 392k 363k 108k 67k 8.5k 5.7k 3.5k 2.5k - Pre-OpenAI SOTA 80.6/80.1 66.1 82.3 93.2 35.0 81.0 86.0 61.7 74.0 BiLSTM+ELMo+Attn 76.4/76.1 64.8 79.8 90.4 36.0 73.3 84.9 56.8 71.0 OpenAI GPT 82.1/81.4 70.3 87.4 91.3 45.4 80.0 82.3 56.0 75.1 BERTBASE 84.6/83.4 71.2 90.5 93.5 52.1 85.8 88.9 66.4 79.6 BERTLARGE 86.7/85.9 72.1 92.7 94.9 60.5 86.5 89.3 70.1 82.1
Table 1: GLUE Test results, scored by the evaluation server (https://gluebenchmark.com/leaderboard). The number below each task denotes the number of training examples. The “Average” column is slightly different than the ofﬁcial GLUE score, since we exclude the problematic WNLI set.8 BERT and OpenAI GPT are single- model, single task. F1 scores are reported for QQP and MRPC, Spearman correlations are reported for STS-B, and accuracy scores are reported for the other tasks. We exclude entries that use BERT as one of their components.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `validation-011/BT1`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
The General Language Understanding Evaluation (GLUE) benchmark (Wang et al., 2018a) is a col- lection of diverse natural language understanding tasks. Detailed descriptions of GLUE datasets are included in Appendix B.1.
To ﬁne-tune on GLUE, we represent the input sequence (for single sentence or sentence pairs) as described in Section 3, and use the ﬁnal hid- den vector C ∈RH corresponding to the ﬁrst input token ([CLS]) as the aggregate representa- tion. The only new parameters introduced during ﬁne-tuning are classiﬁcation layer weights W ∈ RK×H, where K is the number of labels. We com- pute a standard classiﬁcation loss with C and W, i.e., log(softmax(CW T )).
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
We use a batch size of 32 and ﬁne-tune for 3 epochs over the data for all GLUE tasks. For each task, we selected the best ﬁne-tuning learning rate (among 5e-5, 4e-5, 3e-5, and 2e-5) on the Dev set. Additionally, for BERTLARGE we found that ﬁne- tuning was sometimes unstable on small datasets, so we ran several random restarts and selected the best model on the Dev set. With random restarts, we use the same pre-trained checkpoint but per- form different ﬁne-tuning data shufﬂing and clas- siﬁer layer initialization.9
Results are presented in Table 1. Both BERTBASE and BERTLARGE outperform all sys- tems on all tasks by a substantial margin, obtaining 4.5% and 7.0% respective average accuracy im- provement over the prior state of the art. Note that BERTBASE and OpenAI GPT are nearly identical in terms of model architecture apart from the at- tention masking. For the largest and most widely reported GLUE task, MNLI, BERT obtains a 4.6% absolute accuracy improvement. On the ofﬁcial GLUE leaderboard10, BERTLARGE obtains a score of 80.5, compared to OpenAI GPT, which obtains 72.8 as of the date of writing.
We ﬁnd that BERTLARGE signiﬁcantly outper- forms BERTBASE across all tasks, especially those with very little training data. The effect of model size is explored more thoroughly in Section 5.2.

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes the experimental evaluation of the **BERT** (Bidirectional Encoder Representations from Transformers) models on the **GLUE** (General Language Understanding Evaluation) benchmark. It details the methodology used for fine-tuning, presents performance results in a comparative table, and summarizes the findings regarding model efficacy and size.

### Methodology
The text outlines how the BERT models were adapted for the GLUE tasks:
*   **Input Representation:** Input sequences (single sentences or sentence pairs) are processed as described in previous sections of the document. The final hidden vector corresponding to the first input token, denoted as **[CLS]** ($C \in \mathbb{R}^H$), is used as the aggregate representation of the sequence.
*   **Fine-tuning Parameters:** New parameters introduced during fine-tuning are limited to classification layer weights ($W \in \mathbb{R}^{K \times H}$), where $K$ represents the number of labels for a specific task.
*   **Loss Function:** A standard classification loss is computed using the aggregate representation and the new weights: $\log(\text{softmax}(CW^T))$.
*   **Training Configuration:** The models are fine-tuned for 3 epochs with a batch size of 32. The learning rate is selected from a set of four options ($5e-5, 4e-5, 3e-5, 2e-5$) based on performance on the development (Dev) set.
*   **Stability Measures:** For the larger model (**BERTLARGE**), random restarts are employed to address instability on small datasets. This involves using the same pre-trained checkpoint but varying data shuffling and classifier layer initialization.

### Results (Table 1)
The content includes a table reporting GLUE Test results scored by the official evaluation server. The table compares **BERTBASE** and **BERTLARGE** against prior state-of-the-art systems (**Pre-OpenAI SOTA**, **BiLSTM+ELMo+Attn**, and **OpenAI GPT**) across nine specific tasks.

*   **Tasks and Metrics:**
    *   **MNLI (m/mm):** Matched/Mismatched accuracy.
    *   **QQP:** F1 scores.
    *   **QNLI:** Accuracy.
    *   **SST-2:** Accuracy.
    *   **CoLA:** Accuracy.
    *   **STS-B:** Spearman correlations.
    *   **MRPC:** F1 scores.
    *   **RTE:** Accuracy.
*   **Data Scale:** The number of training examples for each task is listed below the task name (e.g., MNLI has 392k examples; RTE has 2.5k).
*   **Scoring Note:** The "Average" column represents a slightly modified score that excludes the problematic WNLI set, differing from the official GLUE score calculation.

### Summary of Findings
The text summarizes the performance data presented in the table:
*   **Performance:** Both BERTBASE and BERTLARGE outperform all compared systems on all tasks.
*   **Improvement Margins:** The models achieved average accuracy improvements of 4.5% (BERTBASE) and 7.0% (BERTLARGE) over the prior state of the art.
*   **MNLI Results:** On the MNLI task, BERT achieved a 4.6% absolute accuracy improvement.
*   **Official Leaderboard:** As of the writing date, BERTLARGE scored 80.5 on the official GLUE leaderboard, compared to OpenAI GPT's score of 72.8.
*   **Model Size Impact:** BERTLARGE significantly outperforms BERTBASE across all tasks, with a particularly pronounced effect on tasks with limited training data.
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | S (subject plus a statement that the text covers methodology and findings) | The provided content describes the experimental evaluation of the **BERT** (Bidirectional  |
| 2 | M | ### Methodology |
| 3 | X | The text outlines how the BERT models were adapted for the GLUE tasks: |
| 4 | X | *   **Input Representation:** Input sequences (single sentences or sentence pairs) are pro |
| 5 | X | *   **Fine-tuning Parameters:** New parameters introduced during fine-tuning are limited t |
| 6 | X | *   **Loss Function:** A standard classification loss is computed using the aggregate repr |
| 7 | X | *   **Training Configuration:** The models are fine-tuned for 3 epochs with a batch size o |
| 8 | X | *   **Stability Measures:** For the larger model (**BERTLARGE**), random restarts are empl |
| 10 | M | ### Results (Table 1) |
| 11 | S | The content includes a table reporting GLUE Test results scored by the official evaluation |
| 13 | M | *   **Tasks and Metrics:** |
| 14 | D | *   **MNLI (m/mm):** Matched/Mismatched accuracy. |
| 15 | D | *   **QQP:** F1 scores. |
| 16 | D | *   **QNLI:** Accuracy. |
| 17 | D | *   **SST-2:** Accuracy. |
| 18 | D | *   **CoLA:** Accuracy. |
| 19 | D | *   **STS-B:** Spearman correlations. |
| 20 | D | *   **MRPC:** F1 scores. |
| 21 | D | *   **RTE:** Accuracy. |
| 22 | C (the training-set-size row (with two of its values); needed to read the unlabelled row) | *   **Data Scale:** The number of training examples for each task is listed below the task |
| 23 | C | *   **Scoring Note:** The "Average" column represents a slightly modified score that exclu |
| 25 | M | ### Summary of Findings |
| 26 | M | The text summarizes the performance data presented in the table: |
| 27 | P | *   **Performance:** Both BERTBASE and BERTLARGE outperform all compared systems on all ta |
| 28 | P | *   **Improvement Margins:** The models achieved average accuracy improvements of 4.5% (BE |
| 29 | P | *   **MNLI Results:** On the MNLI task, BERT achieved a 4.6% absolute accuracy improvement |
| 30 | P | *   **Official Leaderboard:** As of the writing date, BERTLARGE scored 80.5 on the officia |
| 31 | P | *   **Model Size Impact:** BERTLARGE significantly outperforms BERTBASE across all tasks,  |

#### The two units of the Descriptor split condition

Unit 1 (1935 characters, 433 tokens):

```markdown
The provided content describes the experimental evaluation of the **BERT** (Bidirectional Encoder Representations from Transformers) models on the **GLUE** (General Language Understanding Evaluation) benchmark. It details the methodology used for fine-tuning, presents performance results in a comparative table, and summarizes the findings regarding model efficacy and size.

### Methodology
The text outlines how the BERT models were adapted for the GLUE tasks:
*   **Input Representation:** Input sequences (single sentences or sentence pairs) are processed as described in previous sections of the document. The final hidden vector corresponding to the first input token, denoted as **[CLS]** ($C \in \mathbb{R}^H$), is used as the aggregate representation of the sequence.
*   **Fine-tuning Parameters:** New parameters introduced during fine-tuning are limited to classification layer weights ($W \in \mathbb{R}^{K \times H}$), where $K$ represents the number of labels for a specific task.
*   **Loss Function:** A standard classification loss is computed using the aggregate representation and the new weights: $\log(\text{softmax}(CW^T))$.
*   **Training Configuration:** The models are fine-tuned for 3 epochs with a batch size of 32. The learning rate is selected from a set of four options ($5e-5, 4e-5, 3e-5, 2e-5$) based on performance on the development (Dev) set.
*   **Stability Measures:** For the larger model (**BERTLARGE**), random restarts are employed to address instability on small datasets. This involves using the same pre-trained checkpoint but varying data shuffling and classifier layer initialization.

### Results (Table 1)
The content includes a table reporting GLUE Test results scored by the official evaluation server. The table compares **BERTBASE** and **BERTLARGE** against prior state-of-the-art systems (**Pre-OpenAI SOTA**, **BiLSTM+ELMo+Attn**, and **OpenAI GPT**) across nine specific tasks.
```

Unit 2 (1349 characters, 362 tokens):

```markdown
*   **Tasks and Metrics:**
    *   **MNLI (m/mm):** Matched/Mismatched accuracy.
    *   **QQP:** F1 scores.
    *   **QNLI:** Accuracy.
    *   **SST-2:** Accuracy.
    *   **CoLA:** Accuracy.
    *   **STS-B:** Spearman correlations.
    *   **MRPC:** F1 scores.
    *   **RTE:** Accuracy.
*   **Data Scale:** The number of training examples for each task is listed below the task name (e.g., MNLI has 392k examples; RTE has 2.5k).
*   **Scoring Note:** The "Average" column represents a slightly modified score that excludes the problematic WNLI set, differing from the official GLUE score calculation.

### Summary of Findings
The text summarizes the performance data presented in the table:
*   **Performance:** Both BERTBASE and BERTLARGE outperform all compared systems on all tasks.
*   **Improvement Margins:** The models achieved average accuracy improvements of 4.5% (BERTBASE) and 7.0% (BERTLARGE) over the prior state of the art.
*   **MNLI Results:** On the MNLI task, BERT achieved a 4.6% absolute accuracy improvement.
*   **Official Leaderboard:** As of the writing date, BERTLARGE scored 80.5 on the official GLUE leaderboard, compared to OpenAI GPT's score of 72.8.
*   **Model Size Impact:** BERTLARGE significantly outperforms BERTBASE across all tasks, with a particularly pronounced effect on tasks with limited training data.
```

### 6.2 T2: SQuAD 1.1 results

**Analysis.**

- **Context.** Correct (4.2 SQuAD v1.1).
- **About the table.** 39%, the most value-rich descriptor (18% V: every BERT row's scores and the human row).
- **The rest.** 47% is the SQuAD fine-tuning formulation and settings (X), which identify the task, not the table.
- **Retrieval.** Single improved on Split for R04 and N09 (7 → 5) but stays below Raw. The SQuAD 2.0 table's
  descriptor (T3) outranks it for N10, sharing the same SQuAD 1.1 method text.

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| R04: SQuAD v1.1 dev and test EM and F1 scores | 2 | 7 | 5 | 2 | 1 | 1 |
| R12: comparing question answering systems with human performance | 3 | 2 | 2 | 5 | 1 | 1 |
| N09: What was the best test F1 among the published systems on SQuAD 1.1? | 2 | 7 | 5 | 2 | 2 | 2 |
| N10: How much did TriviaQA fine-tuning add to single BERT-Large's SQuAD 1.1 dev F1? | 1 | 3 | 5 | 1 | 1 | 1 |

**Tokens.** Raw 290; descriptor input 1044 (text and image); descriptor output 941; descriptor embedded whole 924, split 428 + 497.

#### Original table

Experiment 02's reference transcription (`table-retrieval/tables/BT2.md`; numbers verified against the PDF text layer):

**Table 2: SQuAD 1.1 results. The BERT ensemble is 7x systems which use different pre-training checkpoints and fine-tuning seeds.**

| System | Dev EM | Dev F1 | Test EM | Test F1 |
| --- | --- | --- | --- | --- |
| Top Leaderboard Systems (Dec 10th, 2018) |  |  |  |  |
| Human | - | - | 82.3 | 91.2 |
| #1 Ensemble - nlnet | - | - | 86.0 | 91.7 |
| #2 Ensemble - QANet | - | - | 84.5 | 90.5 |
| Published |  |  |  |  |
| BiDAF+ELMo (Single) | - | 85.6 | - | 85.8 |
| R.M. Reader (Ensemble) | 81.2 | 87.9 | 82.3 | 88.5 |
| Ours |  |  |  |  |
| BERT BASE (Single) | 80.8 | 88.5 | - | - |
| BERT LARGE (Single) | 84.1 | 90.9 | - | - |
| BERT LARGE (Ensemble) | 85.8 | 91.8 | - | - |
| BERT LARGE (Sgl.+TriviaQA) | 84.2 | 91.1 | 85.1 | 91.8 |
| BERT LARGE (Ens.+TriviaQA) | 86.2 | 92.2 | 87.4 | 93.2 |

![T2 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T2-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
System Dev Test EM F1 EM F1
Top Leaderboard Systems (Dec 10th, 2018) Human - - 82.3 91.2 #1 Ensemble - nlnet - - 86.0 91.7 #2 Ensemble - QANet - - 84.5 90.5
Published BiDAF+ELMo (Single) - 85.6 - 85.8 R.M. Reader (Ensemble) 81.2 87.9 82.3 88.5
Ours BERTBASE (Single) 80.8 88.5 - - BERTLARGE (Single) 84.1 90.9 - - BERTLARGE (Ensemble) 85.8 91.8 - - BERTLARGE (Sgl.+TriviaQA) 84.2 91.1 85.1 91.8 BERTLARGE (Ens.+TriviaQA) 86.2 92.2 87.4 93.2
Table 2: SQuAD 1.1 results. The BERT ensemble is 7x systems which use different pre-training check- points and ﬁne-tuning seeds.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `validation-011/BT2`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.2 SQuAD v1.1

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
The Stanford Question Answering Dataset (SQuAD v1.1) is a collection of 100k crowd- sourced question/answer pairs (Rajpurkar et al., 2016). Given a question and a passage from
Wikipedia containing the answer, the task is to predict the answer text span in the passage.
As shown in Figure 1, in the question answer- ing task, we represent the input question and pas- sage as a single packed sequence, with the ques- tion using the A embedding and the passage using the B embedding. We only introduce a start vec- tor S ∈RH and an end vector E ∈RH during ﬁne-tuning. The probability of word i being the start of the answer span is computed as a dot prod- uct between Ti and S followed by a softmax over all of the words in the paragraph: Pi = eS·Ti P
j eS·Tj .
The analogous formula is used for the end of the answer span. The score of a candidate span from position i to position j is deﬁned as S·Ti + E·Tj, and the maximum scoring span where j ≥i is used as a prediction. The training objective is the sum of the log-likelihoods of the correct start and end positions. We ﬁne-tune for 3 epochs with a learning rate of 5e-5 and a batch size of 32.
Table 2 shows top leaderboard entries as well as results from top published systems (Seo et al., 2017; Clark and Gardner, 2018; Peters et al., 2018a; Hu et al., 2018). The top results from the SQuAD leaderboard do not have up-to-date public system descriptions available,11 and are allowed to use any public data when training their systems. We therefore use modest data augmentation in our system by ﬁrst ﬁne-tuning on TriviaQA (Joshi et al., 2017) befor ﬁne-tuning on SQuAD.
Our best performing system outperforms the top leaderboard system by +1.5 F1 in ensembling and +1.3 F1 as a single system. In fact, our single BERT model outperforms the top ensemble sys- tem in terms of F1 score. Without TriviaQA ﬁne-
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
[Table: contents not included]
tuning data, we only lose 0.1-0.4 F1, still outper- forming all existing systems by a wide margin.12

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes the experimental setup and results for the Stanford Question Answering Dataset (SQuAD v1.1) within the context of the BERT model. It details the task definition, the specific input representations and mathematical formulas used to predict answer spans, the fine-tuning parameters, and a comparison of performance metrics against other systems.

**Task Definition and Input Representation**
The content defines SQuAD v1.1 as a dataset containing 100,000 crowd-sourced question/answer pairs derived from Wikipedia passages. The objective is to predict the specific text span within a passage that answers a given question.

To achieve this, the model represents the input question and passage as a single packed sequence. This representation utilizes two distinct embedding types:
*   **A embedding:** Used for the question tokens.
*   **B embedding:** Used for the passage tokens.

**Mathematical Formulation**
The text outlines the mechanism for identifying the answer span during fine-tuning:
*   **Vectors:** Two vectors are introduced, a start vector $S \in \mathbb{R}^H$ and an end vector $E \in \mathbb{R}^H$.
*   **Start Probability:** The probability ($P_i$) of word $i$ being the start of the answer is calculated using a dot product between the start vector $S$ and the token representation $T_i$, followed by a softmax over all words in the paragraph:
    $$P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$$
*   **End Probability:** An analogous formula is used for the end of the answer span.
*   **Span Scoring:** The score for a candidate span from position $i$ to $j$ is defined as $S \cdot T_i + E \cdot T_j$. The prediction is the maximum scoring span where $j \ge i$.
*   **Training Objective:** The objective function is the sum of the log-likelihoods of the correct start and end positions.

**Fine-Tuning Parameters**
The model is fine-tuned for 3 epochs using a learning rate of $5e^{-5}$ and a batch size of 32. To improve performance, the system employs data augmentation by fine-tuning on the TriviaQA dataset prior to fine-tuning on SQuAD.

**Performance Results (Table 2)**
The content includes Table 2, which compares the BERT model against "Top Leaderboard Systems" and "Published" systems. The table reports performance using two metrics: Exact Match (EM) and F1 score, evaluated on both Development (Dev) and Test sets.

*   **Human Performance:** Listed as a baseline with an EM of 82.3 and F1 of 91.2 on the Test set.
*   **Published Systems:** Includes results for BiDAF+ELMo (Single), R.M. Reader (Ensemble), and others.
*   **BERT Results ("Ours"):**
    *   **BERT$_{BASE}$ (Single):** Achieved 80.8 EM and 88.5 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Single):** Achieved 84.1 EM and 90.9 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Ensemble):** Achieved 85.8 EM and 91.8 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Sgl.+TriviaQA):** Achieved 84.2 EM and 91.1 F1 on the Dev set, and 85.1 EM and 91.8 F1 on the Test set.
    *   **BERT$_{LARGE}$ (Ens.+TriviaQA):** Achieved 86.2 EM and 92.2 F1 on the Dev set, and 87.4 EM and 93.2 F1 on the Test set.

The table caption notes that the BERT ensemble consists of 7 systems utilizing different pre-training checkpoints and fine-tuning seeds. The accompanying text highlights that the single BERT model outperforms top leaderboard ensembles in terms of F1 score, and that excluding TriviaQA data results in only a minor loss (0.1-0.4 F1).
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | S | The provided content describes the experimental setup and results for the Stanford Questio |
| 2 | M | **Task Definition and Input Representation** |
| 3 | X | The content defines SQuAD v1.1 as a dataset containing 100,000 crowd-sourced question/answ |
| 5 | X | To achieve this, the model represents the input question and passage as a single packed se |
| 6 | X | *   **A embedding:** Used for the question tokens. |
| 7 | X | *   **B embedding:** Used for the passage tokens. |
| 9 | M | **Mathematical Formulation** |
| 10 | X | The text outlines the mechanism for identifying the answer span during fine-tuning: |
| 11 | X | *   **Vectors:** Two vectors are introduced, a start vector $S \in \mathbb{R}^H$ and an en |
| 12 | X | *   **Start Probability:** The probability ($P_i$) of word $i$ being the start of the answ |
| 13 | X | $$P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$$ |
| 14 | X | *   **End Probability:** An analogous formula is used for the end of the answer span. |
| 15 | X | *   **Span Scoring:** The score for a candidate span from position $i$ to $j$ is defined a |
| 16 | X | *   **Training Objective:** The objective function is the sum of the log-likelihoods of th |
| 18 | M | **Fine-Tuning Parameters** |
| 19 | X (training settings (X) and the TriviaQA augmentation, which explains the '+TriviaQA' row labels (C)) | The model is fine-tuned for 3 epochs using a learning rate of $5e^{-5}$ and a batch size o |
| 21 | M | **Performance Results (Table 2)** |
| 22 | D | The content includes Table 2, which compares the BERT model against "Top Leaderboard Syste |
| 24 | V | *   **Human Performance:** Listed as a baseline with an EM of 82.3 and F1 of 91.2 on the T |
| 25 | D | *   **Published Systems:** Includes results for BiDAF+ELMo (Single), R.M. Reader (Ensemble |
| 26 | M | *   **BERT Results ("Ours"):** |
| 27 | V | *   **BERT$_{BASE}$ (Single):** Achieved 80.8 EM and 88.5 F1 on the Dev set. |
| 28 | V | *   **BERT$_{LARGE}$ (Single):** Achieved 84.1 EM and 90.9 F1 on the Dev set. |
| 29 | V | *   **BERT$_{LARGE}$ (Ensemble):** Achieved 85.8 EM and 91.8 F1 on the Dev set. |
| 30 | V | *   **BERT$_{LARGE}$ (Sgl.+TriviaQA):** Achieved 84.2 EM and 91.1 F1 on the Dev set, and 8 |
| 31 | V | *   **BERT$_{LARGE}$ (Ens.+TriviaQA):** Achieved 86.2 EM and 92.2 F1 on the Dev set, and 8 |
| 33 | P (the caption's ensemble note (C, about a third) and two prose claims (P)) | The table caption notes that the BERT ensemble consists of 7 systems utilizing different p |

#### The two units of the Descriptor split condition

Unit 1 (1845 characters, 428 tokens):

```markdown
The provided content describes the experimental setup and results for the Stanford Question Answering Dataset (SQuAD v1.1) within the context of the BERT model. It details the task definition, the specific input representations and mathematical formulas used to predict answer spans, the fine-tuning parameters, and a comparison of performance metrics against other systems.

**Task Definition and Input Representation**
The content defines SQuAD v1.1 as a dataset containing 100,000 crowd-sourced question/answer pairs derived from Wikipedia passages. The objective is to predict the specific text span within a passage that answers a given question.

To achieve this, the model represents the input question and passage as a single packed sequence. This representation utilizes two distinct embedding types:
*   **A embedding:** Used for the question tokens.
*   **B embedding:** Used for the passage tokens.

**Mathematical Formulation**
The text outlines the mechanism for identifying the answer span during fine-tuning:
*   **Vectors:** Two vectors are introduced, a start vector $S \in \mathbb{R}^H$ and an end vector $E \in \mathbb{R}^H$.
*   **Start Probability:** The probability ($P_i$) of word $i$ being the start of the answer is calculated using a dot product between the start vector $S$ and the token representation $T_i$, followed by a softmax over all words in the paragraph:
    $$P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$$
*   **End Probability:** An analogous formula is used for the end of the answer span.
*   **Span Scoring:** The score for a candidate span from position $i$ to $j$ is defined as $S \cdot T_i + E \cdot T_j$. The prediction is the maximum scoring span where $j \ge i$.
*   **Training Objective:** The objective function is the sum of the log-likelihoods of the correct start and end positions.
```

Unit 2 (1615 characters, 497 tokens):

```markdown
**Fine-Tuning Parameters**
The model is fine-tuned for 3 epochs using a learning rate of $5e^{-5}$ and a batch size of 32. To improve performance, the system employs data augmentation by fine-tuning on the TriviaQA dataset prior to fine-tuning on SQuAD.

**Performance Results (Table 2)**
The content includes Table 2, which compares the BERT model against "Top Leaderboard Systems" and "Published" systems. The table reports performance using two metrics: Exact Match (EM) and F1 score, evaluated on both Development (Dev) and Test sets.

*   **Human Performance:** Listed as a baseline with an EM of 82.3 and F1 of 91.2 on the Test set.
*   **Published Systems:** Includes results for BiDAF+ELMo (Single), R.M. Reader (Ensemble), and others.
*   **BERT Results ("Ours"):**
    *   **BERT$_{BASE}$ (Single):** Achieved 80.8 EM and 88.5 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Single):** Achieved 84.1 EM and 90.9 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Ensemble):** Achieved 85.8 EM and 91.8 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Sgl.+TriviaQA):** Achieved 84.2 EM and 91.1 F1 on the Dev set, and 85.1 EM and 91.8 F1 on the Test set.
    *   **BERT$_{LARGE}$ (Ens.+TriviaQA):** Achieved 86.2 EM and 92.2 F1 on the Dev set, and 87.4 EM and 93.2 F1 on the Test set.

The table caption notes that the BERT ensemble consists of 7 systems utilizing different pre-training checkpoints and fine-tuning seeds. The accompanying text highlights that the single BERT model outperforms top leaderboard ensembles in terms of F1 score, and that excluding TriviaQA data results in only a minor loss (0.1-0.4 F1).
```

### 6.3 T3: SQuAD 2.0 results

**Analysis.**

- **Context.** Wrong: the parser places Table 3 (SQuAD 2.0) under "4.2 SQuAD v1.1", so its input is Table 2's
  section, word for word.
- **Neighbouring content.** 62% is that section's method and settings (N), presented as this table's. The settings
  are wrong for SQuAD 2.0.
- **What it lacks.** No value, and nothing about unanswerable questions, SQuAD 2.0's defining feature.
- **What still works.** The system list (D) and the subject sentence.
- **Retrieval.** First for R03 and R11 when split (a short first unit, 159 tokens, carrying the subject); fourth for
  both when whole.

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| R03: BERT large test F1 on SQuAD 2.0 | 1 | 1 | 4 | 1 | 4 | 3 |
| R11: did BERT beat the best leaderboard system on SQuAD 2.0 | 1 | 1 | 4 | 2 | 3 | 3 |
| R12: comparing question answering systems with human performance | 3 | 2 | 2 | 5 | 1 | 1 |

**Tokens.** Raw 187; descriptor input 984 (text and image); descriptor output 572; descriptor embedded whole 559, split 159 + 400.

#### Original table

Experiment 02's reference transcription (`table-retrieval/tables/BT3.md`; numbers verified against the PDF text layer):

**Table 3: SQuAD 2.0 results. We exclude entries that use BERT as one of their components.**

| System | Dev EM | Dev F1 | Test EM | Test F1 |
| --- | --- | --- | --- | --- |
| Top Leaderboard Systems (Dec 10th, 2018) |  |  |  |  |
| Human | 86.3 | 89.0 | 86.9 | 89.5 |
| #1 Single - MIR-MRC (F-Net) | - | - | 74.8 | 78.0 |
| #2 Single - nlnet | - | - | 74.2 | 77.1 |
| Published |  |  |  |  |
| unet (Ensemble) | - | - | 71.4 | 74.9 |
| SLQA+ (Single) | - |  | 71.4 | 74.4 |
| Ours |  |  |  |  |
| BERT LARGE (Single) | 78.7 | 81.9 | 80.0 | 83.1 |

![T3 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T3-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
System Dev Test EM F1 EM F1
Top Leaderboard Systems (Dec 10th, 2018) Human 86.3 89.0 86.9 89.5 #1 Single - MIR-MRC (F-Net) - - 74.8 78.0 #2 Single - nlnet - - 74.2 77.1
Published unet (Ensemble) - - 71.4 74.9 SLQA+ (Single) - 71.4 74.4
Ours BERTLARGE (Single) 78.7 81.9 80.0 83.1
Table 3: SQuAD 2.0 results. We exclude entries that use BERT as one of their components.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `validation-011/BT3`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.2 SQuAD v1.1

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
The Stanford Question Answering Dataset (SQuAD v1.1) is a collection of 100k crowd- sourced question/answer pairs (Rajpurkar et al., 2016). Given a question and a passage from
Wikipedia containing the answer, the task is to predict the answer text span in the passage.
As shown in Figure 1, in the question answer- ing task, we represent the input question and pas- sage as a single packed sequence, with the ques- tion using the A embedding and the passage using the B embedding. We only introduce a start vec- tor S ∈RH and an end vector E ∈RH during ﬁne-tuning. The probability of word i being the start of the answer span is computed as a dot prod- uct between Ti and S followed by a softmax over all of the words in the paragraph: Pi = eS·Ti P
j eS·Tj .
The analogous formula is used for the end of the answer span. The score of a candidate span from position i to position j is deﬁned as S·Ti + E·Tj, and the maximum scoring span where j ≥i is used as a prediction. The training objective is the sum of the log-likelihoods of the correct start and end positions. We ﬁne-tune for 3 epochs with a learning rate of 5e-5 and a batch size of 32.
Table 2 shows top leaderboard entries as well as results from top published systems (Seo et al., 2017; Clark and Gardner, 2018; Peters et al., 2018a; Hu et al., 2018). The top results from the SQuAD leaderboard do not have up-to-date public system descriptions available,11 and are allowed to use any public data when training their systems. We therefore use modest data augmentation in our system by ﬁrst ﬁne-tuning on TriviaQA (Joshi et al., 2017) befor ﬁne-tuning on SQuAD.
Our best performing system outperforms the top leaderboard system by +1.5 F1 in ensembling and +1.3 F1 as a single system. In fact, our single BERT model outperforms the top ensemble sys- tem in terms of F1 score. Without TriviaQA ﬁne-
[Table: contents not included]
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
tuning data, we only lose 0.1-0.4 F1, still outper- forming all existing systems by a wide margin.12

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes the experimental setup and results for the BERT model on the Stanford Question Answering Dataset (SQuAD v1.1). It details the task definition, the specific input representation used to encode questions and passages, and the mathematical formulas employed to calculate the probability of answer spans during fine-tuning. The text also outlines the training hyperparameters and discusses data augmentation strategies involving the TriviaQA dataset.

The content includes a table (Table 3) presenting SQuAD 2.0 results, which compares the performance of the BERT model against human baselines, top leaderboard systems, and other published systems. The table is organized by system type and lists evaluation metrics for both development (Dev) and test sets.

**Key Terms, Units, and Notation:**

*   **SQuAD v1.1 / SQuAD 2.0:** Stanford Question Answering Dataset versions 1.1 and 2.0.
*   **Input Representation:** The model represents the input as a single packed sequence where the question uses "A embedding" and the passage uses "B embedding."
*   **Vectors:**
    *   $S \in R^H$: A start vector introduced during fine-tuning.
    *   $E \in R^H$: An end vector introduced during fine-tuning.
    *   $T_i$: The representation of word $i$.
*   **Formulas:**
    *   **Start Probability ($P_i$):** Computed as a dot product between the start vector $S$ and word representation $T_i$, followed by a softmax over all words in the paragraph. Formula: $P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$.
    *   **Span Score:** Defined as the sum of the dot products for the start and end positions: $S \cdot T_i + E \cdot T_j$.
*   **Training Parameters:**
    *   **Epochs:** 3.
    *   **Learning Rate:** 5e-5.
    *   **Batch Size:** 32.
*   **Metrics (in Table 3):**
    *   **EM:** Exact Match score.
    *   **F1:** F1 score.
*   **Systems Listed in Table 3:**
    *   **Human:** Human performance baseline.
    *   **Top Leaderboard Systems:** Specifically #1 Single (MIR-MRC) and #2 Single (nlnet).
    *   **Published Systems:** unet (Ensemble) and SLQA+ (Single).
    *   **Ours:** BERT_LARGE (Single).
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | N | The provided content describes the experimental setup and results for the BERT model on th |
| 2 | S | The content includes a table (Table 3) presenting SQuAD 2.0 results, which compares the pe |
| 4 | M | **Key Terms, Units, and Notation:** |
| 6 | C (expands both SQuAD names; the v1.1 half belongs to the neighbouring section) | *   **SQuAD v1.1 / SQuAD 2.0:** Stanford Question Answering Dataset versions 1.1 and 2.0. |
| 7 | N | *   **Input Representation:** The model represents the input as a single packed sequence w |
| 8 | N | *   **Vectors:** |
| 9 | N | *   $S \in R^H$: A start vector introduced during fine-tuning. |
| 10 | N | *   $E \in R^H$: An end vector introduced during fine-tuning. |
| 11 | N | *   $T_i$: The representation of word $i$. |
| 12 | M | *   **Formulas:** |
| 13 | N | *   **Start Probability ($P_i$):** Computed as a dot product between the start vector $S$  |
| 14 | N | *   **Span Score:** Defined as the sum of the dot products for the start and end positions |
| 15 | N | *   **Training Parameters:** |
| 16 | N | *   **Epochs:** 3. |
| 17 | N | *   **Learning Rate:** 5e-5. |
| 18 | N | *   **Batch Size:** 32. |
| 19 | D | *   **Metrics (in Table 3):** |
| 20 | D | *   **EM:** Exact Match score. |
| 21 | D | *   **F1:** F1 score. |
| 22 | D | *   **Systems Listed in Table 3:** |
| 23 | D | *   **Human:** Human performance baseline. |
| 24 | D | *   **Top Leaderboard Systems:** Specifically #1 Single (MIR-MRC) and #2 Single (nlnet). |
| 25 | D | *   **Published Systems:** unet (Ensemble) and SLQA+ (Single). |
| 26 | D | *   **Ours:** BERT_LARGE (Single). |

#### The two units of the Descriptor split condition

Unit 1 (821 characters, 159 tokens):

```markdown
The provided content describes the experimental setup and results for the BERT model on the Stanford Question Answering Dataset (SQuAD v1.1). It details the task definition, the specific input representation used to encode questions and passages, and the mathematical formulas employed to calculate the probability of answer spans during fine-tuning. The text also outlines the training hyperparameters and discusses data augmentation strategies involving the TriviaQA dataset.

The content includes a table (Table 3) presenting SQuAD 2.0 results, which compares the performance of the BERT model against human baselines, top leaderboard systems, and other published systems. The table is organized by system type and lists evaluation metrics for both development (Dev) and test sets.

**Key Terms, Units, and Notation:**
```

Unit 2 (1322 characters, 400 tokens):

```markdown
*   **SQuAD v1.1 / SQuAD 2.0:** Stanford Question Answering Dataset versions 1.1 and 2.0.
*   **Input Representation:** The model represents the input as a single packed sequence where the question uses "A embedding" and the passage uses "B embedding."
*   **Vectors:**
    *   $S \in R^H$: A start vector introduced during fine-tuning.
    *   $E \in R^H$: An end vector introduced during fine-tuning.
    *   $T_i$: The representation of word $i$.
*   **Formulas:**
    *   **Start Probability ($P_i$):** Computed as a dot product between the start vector $S$ and word representation $T_i$, followed by a softmax over all words in the paragraph. Formula: $P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$.
    *   **Span Score:** Defined as the sum of the dot products for the start and end positions: $S \cdot T_i + E \cdot T_j$.
*   **Training Parameters:**
    *   **Epochs:** 3.
    *   **Learning Rate:** 5e-5.
    *   **Batch Size:** 32.
*   **Metrics (in Table 3):**
    *   **EM:** Exact Match score.
    *   **F1:** F1 score.
*   **Systems Listed in Table 3:**
    *   **Human:** Human performance baseline.
    *   **Top Leaderboard Systems:** Specifically #1 Single (MIR-MRC) and #2 Single (nlnet).
    *   **Published Systems:** unet (Ensemble) and SLQA+ (Single).
    *   **Ours:** BERT_LARGE (Single).
```

### 6.4 T4: SWAG Dev and Test accuracies

**Analysis.**

- **Context.** Wrong: Table 4 (SWAG) sits under "4.3 SQuAD v2.0".
- **Subject.** The descriptor frames itself as "applying the BERT model to the SQuAD v2.0 reading comprehension task".
- **Neighbouring content.** 62% is SQuAD 2.0's method, settings and its "+5.1 F1" claim (N). The model noticed the
  mismatch ("the text also references 'Table 3' … though the table image provided is labeled Table 4").
- **What identifies it.** SWAG appears only through the caption, with BERT's values and the dagger note.
- **Retrieval.** N01 2, N02 2 (Single) against 1 and 1 (Raw).

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| N01: What accuracy did BERT-Large achieve on the SWAG test set? | 1 | 2 | 2 | 1 | 1 | 1 |
| N02: How well did human experts do on SWAG, and how was that measured? | 1 | 1 | 2 | 1 | 1 | 1 |

**Tokens.** Raw 130; descriptor input 749 (text and image); descriptor output 695; descriptor embedded whole 678, split 421 + 258.

#### Original table

No reference transcription exists for this table (Experiment 02 did not use it). The original is the page region below, which is also the image the descriptor model was given.

![T4 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T4-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
System Dev Test
ESIM+GloVe 51.9 52.7 ESIM+ELMo 59.1 59.2 OpenAI GPT - 78.0
BERTBASE 81.6 - BERTLARGE 86.6 86.3
Human (expert)† - 85.0 Human (5 annotations)† - 88.0
Table 4: SWAG Dev and Test accuracies. †Human per- formance is measured with 100 samples, as reported in the SWAG paper.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `descriptor/T4 (this run)`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.3 SQuAD v2.0

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
The SQuAD 2.0 task extends the SQuAD 1.1 problem deﬁnition by allowing for the possibility that no short answer exists in the provided para- graph, making the problem more realistic.
We use a simple approach to extend the SQuAD v1.1 BERT model for this task. We treat ques- tions that do not have an answer as having an an- swer span with start and end at the [CLS] to- ken. The probability space for the start and end answer span positions is extended to include the position of the [CLS] token. For prediction, we compare the score of the no-answer span: snull = S·C + E·C to the score of the best non-null span
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
ˆ si,j = maxj≥iS·Ti + E·Tj. We predict a non-null answer when ˆ si,j > snull + τ, where the thresh- old τ is selected on the dev set to maximize F1. We did not use TriviaQA data for this model. We ﬁne-tuned for 2 epochs with a learning rate of 5e-5 and a batch size of 48.
The results compared to prior leaderboard en- tries and top published work (Sun et al., 2018; Wang et al., 2018b) are shown in Table 3, exclud- ing systems that use BERT as one of their com- ponents. We observe a +5.1 F1 improvement over the previous best system.

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes the methodology and results for applying the BERT model to the SQuAD v2.0 reading comprehension task. It details how the standard BERT architecture is adapted to handle questions that may not have an answer within the text, and it presents performance metrics comparing the model against other systems.

**Methodology and Notation**
The text explains that the SQuAD 2.0 task differs from version 1.1 by allowing for "unanswerable" questions. To address this, the authors extend the BERT model using the following logic:
*   **No-Answer Representation:** Questions with no answer are treated as having an answer span where both the start and end positions correspond to the `[CLS]` token.
*   **Probability Space:** The range of possible start and end positions is expanded to include the position of the `[CLS]` token.
*   **Scoring Terms:**
    *   $s_{null}$: The score for the no-answer span, calculated as $S \cdot C + E \cdot C$.
    *   $\hat{s}_{i,j}$: The score for a non-null answer span, calculated as $\max_{j \ge i} (S \cdot T_i + E \cdot T_j)$.
*   **Prediction Logic:** A non-null answer is predicted if the best non-null score exceeds the no-answer score by a threshold $\tau$ ($\hat{s}_{i,j} > s_{null} + \tau$). The threshold $\tau$ is selected on the development set to maximize F1.
*   **Training Parameters:** The model was fine-tuned for 2 epochs with a learning rate of $5e-5$ and a batch size of 48.

**Results and Organization**
The content presents performance data in a table labeled "Table 4," which lists accuracy scores for various systems on Development (Dev) and Test sets. The text also references "Table 3" regarding F1 improvements, though the table image provided is labeled Table 4.

*   **Systems Evaluated:** ESIM+GloVe, ESIM+ELMo, OpenAI GPT, BERTBASE, BERTLARGE, Human (expert), and Human (5 annotations).
*   **Metrics:** The table displays accuracy percentages for the Dev and Test sets.
    *   **BERTBASE** achieved a Dev score of 81.6.
    *   **BERTLARGE** achieved a Dev score of 86.6 and a Test score of 86.3.
*   **Human Baselines:** Human performance is noted with a dagger symbol ($^\dagger$), indicating it was measured with 100 samples as reported in the SWAG paper. The expert human score on the Test set is 85.0, while the average of 5 annotators is 88.0.
*   **Caption:** The caption for Table 4 explicitly identifies the data as "SWAG Dev and Test accuracies."

**Textual Analysis**
The accompanying text states that the results (referenced as Table 3) compare the model to prior leaderboard entries and top published work, excluding systems that use BERT. It claims a "+5.1 F1 improvement over the previous best system."
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | N | The provided content describes the methodology and results for applying the BERT model to  |
| 2 | M | **Methodology and Notation** |
| 3 | N | The text explains that the SQuAD 2.0 task differs from version 1.1 by allowing for "unansw |
| 4 | N | *   **No-Answer Representation:** Questions with no answer are treated as having an answer |
| 5 | N | *   **Probability Space:** The range of possible start and end positions is expanded to in |
| 6 | N | *   **Scoring Terms:** |
| 7 | N | *   $s_{null}$: The score for the no-answer span, calculated as $S \cdot C + E \cdot C$. |
| 8 | N | *   $\hat{s}_{i,j}$: The score for a non-null answer span, calculated as $\max_{j \ge i} ( |
| 9 | N | *   **Prediction Logic:** A non-null answer is predicted if the best non-null score exceed |
| 10 | N | *   **Training Parameters:** The model was fine-tuned for 2 epochs with a learning rate of |
| 12 | M | **Results and Organization** |
| 13 | S (table 4 is accuracy for systems on Dev/Test (S), with a note that the text refers to Table 3) | The content presents performance data in a table labeled "Table 4," which lists accuracy s |
| 15 | D | *   **Systems Evaluated:** ESIM+GloVe, ESIM+ELMo, OpenAI GPT, BERTBASE, BERTLARGE, Human ( |
| 16 | D | *   **Metrics:** The table displays accuracy percentages for the Dev and Test sets. |
| 17 | V | *   **BERTBASE** achieved a Dev score of 81.6. |
| 18 | V | *   **BERTLARGE** achieved a Dev score of 86.6 and a Test score of 86.3. |
| 19 | C (the dagger note (C) with the two human values (V)) | *   **Human Baselines:** Human performance is noted with a dagger symbol ($^\dagger$), ind |
| 20 | S | *   **Caption:** The caption for Table 4 explicitly identifies the data as "SWAG Dev and T |
| 22 | M | **Textual Analysis** |
| 23 | N | The accompanying text states that the results (referenced as Table 3) compare the model to |

#### The two units of the Descriptor split condition

Unit 1 (1749 characters, 421 tokens):

```markdown
The provided content describes the methodology and results for applying the BERT model to the SQuAD v2.0 reading comprehension task. It details how the standard BERT architecture is adapted to handle questions that may not have an answer within the text, and it presents performance metrics comparing the model against other systems.

**Methodology and Notation**
The text explains that the SQuAD 2.0 task differs from version 1.1 by allowing for "unanswerable" questions. To address this, the authors extend the BERT model using the following logic:
*   **No-Answer Representation:** Questions with no answer are treated as having an answer span where both the start and end positions correspond to the `[CLS]` token.
*   **Probability Space:** The range of possible start and end positions is expanded to include the position of the `[CLS]` token.
*   **Scoring Terms:**
    *   $s_{null}$: The score for the no-answer span, calculated as $S \cdot C + E \cdot C$.
    *   $\hat{s}_{i,j}$: The score for a non-null answer span, calculated as $\max_{j \ge i} (S \cdot T_i + E \cdot T_j)$.
*   **Prediction Logic:** A non-null answer is predicted if the best non-null score exceeds the no-answer score by a threshold $\tau$ ($\hat{s}_{i,j} > s_{null} + \tau$). The threshold $\tau$ is selected on the development set to maximize F1.
*   **Training Parameters:** The model was fine-tuned for 2 epochs with a learning rate of $5e-5$ and a batch size of 48.

**Results and Organization**
The content presents performance data in a table labeled "Table 4," which lists accuracy scores for various systems on Development (Dev) and Test sets. The text also references "Table 3" regarding F1 improvements, though the table image provided is labeled Table 4.
```

Unit 2 (958 characters, 258 tokens):

```markdown
*   **Systems Evaluated:** ESIM+GloVe, ESIM+ELMo, OpenAI GPT, BERTBASE, BERTLARGE, Human (expert), and Human (5 annotations).
*   **Metrics:** The table displays accuracy percentages for the Dev and Test sets.
    *   **BERTBASE** achieved a Dev score of 81.6.
    *   **BERTLARGE** achieved a Dev score of 86.6 and a Test score of 86.3.
*   **Human Baselines:** Human performance is noted with a dagger symbol ($^\dagger$), indicating it was measured with 100 samples as reported in the SWAG paper. The expert human score on the Test set is 85.0, while the average of 5 annotators is 88.0.
*   **Caption:** The caption for Table 4 explicitly identifies the data as "SWAG Dev and Test accuracies."

**Textual Analysis**
The accompanying text states that the results (referenced as Table 3) compare the model to prior leaderboard entries and top published work, excluding systems that use BERT. It claims a "+5.1 F1 improvement over the previous best system."
```

### 6.5 T5: Ablation over the pre-training tasks

**Analysis.**

- **Context.** Too wide: the block sits directly under "5 Ablation Studies", whose span holds 5.1, 5.2 and 5.3. Its
  input is the largest (7,799 characters, 2,040 tokens).
- **Neighbouring content.** 41% describes 5.2 (Table 6's subject) and 5.3 (Table 7's) (N).
- **What identifies it.** The definitions of its rows (No NSP, LTR & No NSP, + BiLSTM: C, 20%).
- **Findings.** Presented as "The table shows …", though they are the prose's.
- **Values.** None.
- **Retrieval.** Its descriptor outranks Table 6's for a model-size question (R05). For its own derived question (N05)
  it ranks 21 (Split) and 33 (Single), against Raw's 2.

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| R13: how accurately does BERT classify the sentiment of sentences | 5 | 17 | 16 | 33 | 6 | 11 |
| N05: Which task's accuracy dropped most when next sentence prediction was removed? | 2 | 21 | 33 | 6 | 9 | 9 |

**Tokens.** Raw 246; descriptor input 2040 (text and image); descriptor output 769; descriptor embedded whole 755, split 451 + 305.

#### Original table

No reference transcription exists for this table (Experiment 02 did not use it). The original is the page region below, which is also the image the descriptor model was given.

![T5 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T5-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
Dev Set Tasks MNLI-m QNLI MRPC SST-2 SQuAD
(Acc) (Acc) (Acc) (Acc) (F1)
BERTBASE 84.4 88.4 86.7 92.7 88.5 No NSP 83.9 84.9 86.5 92.6 87.9 LTR & No NSP 82.1 84.3 77.5 92.1 77.8 + BiLSTM 82.1 84.1 75.7 91.6 84.9
Table 5: Ablation over the pre-training tasks using the BERTBASE architecture. “No NSP” is trained without the next sentence prediction task. “LTR & No NSP” is trained as a left-to-right LM without the next sentence prediction, like OpenAI GPT. “+ BiLSTM” adds a ran- domly initialized BiLSTM on top of the “LTR + No NSP” model during ﬁne-tuning.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `descriptor/T5 (this run)`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
In this section, we perform ablation experiments over a number of facets of BERT in order to better understand their relative importance. Additional
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
ablation studies can be found in Appendix C.
5.1 Effect of Pre-training Tasks
We demonstrate the importance of the deep bidi- rectionality of BERT by evaluating two pre- training objectives using exactly the same pre- training data, ﬁne-tuning scheme, and hyperpa- rameters as BERTBASE:
No NSP: A bidirectional model which is trained using the “masked LM” (MLM) but without the “next sentence prediction” (NSP) task.
LTR & No NSP: A left-context-only model which is trained using a standard Left-to-Right (LTR) LM, rather than an MLM. The left-only constraint was also applied at ﬁne-tuning, because removing it introduced a pre-train/ﬁne-tune mismatch that degraded downstream performance. Additionally, this model was pre-trained without the NSP task. This is directly comparable to OpenAI GPT, but using our larger training dataset, our input repre- sentation, and our ﬁne-tuning scheme.
We ﬁrst examine the impact brought by the NSP task. In Table 5, we show that removing NSP hurts performance signiﬁcantly on QNLI, MNLI, and SQuAD 1.1. Next, we evaluate the impact of training bidirectional representations by com- paring “No NSP” to “LTR & No NSP”. The LTR model performs worse than the MLM model on all tasks, with large drops on MRPC and SQuAD.
For SQuAD it is intuitively clear that a LTR model will perform poorly at token predictions, since the token-level hidden states have no right- side context. In order to make a good faith at- tempt at strengthening the LTR system, we added a randomly initialized BiLSTM on top. This does signiﬁcantly improve results on SQuAD, but the
results are still far worse than those of the pre- trained bidirectional models. The BiLSTM hurts performance on the GLUE tasks.
We recognize that it would also be possible to train separate LTR and RTL models and represent each token as the concatenation of the two mod- els, as ELMo does. However: (a) this is twice as expensive as a single bidirectional model; (b) this is non-intuitive for tasks like QA, since the RTL model would not be able to condition the answer on the question; (c) this it is strictly less powerful than a deep bidirectional model, since it can use both left and right context at every layer.
5.2 Effect of Model Size
In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.
Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.
It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as machine translation and language modeling, which is demonstrated by the LM perplexity of held-out training data shown in Table 6. However, we believe that this is the ﬁrst work to demonstrate convinc- ingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufﬁ- ciently pre-trained. Peters et al. (2018b) presented
mixed results on the downstream task impact of increasing the pre-trained bi-LM size from two to four layers and Melamud et al. (2016) men- tioned in passing that increasing hidden dimen- sion size from 200 to 600 helped, but increasing further to 1,000 did not bring further improve- ments. Both of these prior works used a feature- based approach — we hypothesize that when the model is ﬁne-tuned directly on the downstream tasks and uses only a very small number of ran- domly initialized additional parameters, the task- speciﬁc models can beneﬁt from the larger, more expressive pre-trained representations even when downstream task data is very small.
5.3 Feature-based Approach with BERT
All of the BERT results presented so far have used the ﬁne-tuning approach, where a simple classiﬁ- cation layer is added to the pre-trained model, and all parameters are jointly ﬁne-tuned on a down- stream task. However, the feature-based approach, where ﬁxed features are extracted from the pre- trained model, has certain advantages. First, not all tasks can be easily represented by a Trans- former encoder architecture, and therefore require a task-speciﬁc model architecture to be added. Second, there are major computational beneﬁts to pre-compute an expensive representation of the training data once and then run many experiments with cheaper models on top of this representation.
In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003). In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data. Following standard practice, we for- mulate this as a tagging task but do not use a CRF
[Table: contents not included]
[Table: contents not included]
layer in the output. We use the representation of the ﬁrst sub-token as the input to the token-level classiﬁer over the NER label set.
To ablate the ﬁne-tuning approach, we apply the feature-based approach by extracting the activa- tions from one or more layers without ﬁne-tuning any parameters of BERT. These contextual em- beddings are used as input to a randomly initial- ized two-layer 768-dimensional BiLSTM before the classiﬁcation layer.
Results are presented in Table 7. BERTLARGE performs competitively with state-of-the-art meth- ods. The best performing method concatenates the token representations from the top four hidden lay- ers of the pre-trained Transformer, which is only 0.3 F1 behind ﬁne-tuning the entire model. This demonstrates that BERT is effective for both ﬁne- tuning and feature-based approaches.

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content is from Section 5 ("Ablation Studies") of a research paper titled "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding." It details experiments designed to evaluate the relative importance of specific architectural choices, pre-training objectives, and model scaling in the BERT framework. The section is organized into three subsections (5.1, 5.2, and 5.3) and includes one visible data table (Table 5).

**Section 5.1: Effect of Pre-training Tasks**
This subsection investigates the impact of specific pre-training objectives—specifically "Masked Language Modeling" (MLM), "Next Sentence Prediction" (NSP), and bidirectionality—on downstream performance. It compares three model configurations against the standard `BERTBASE` architecture:
*   **No NSP:** A bidirectional model trained with MLM but without the NSP task.
*   **LTR & No NSP:** A left-to-right language model (LTR) trained without NSP, comparable to OpenAI GPT but using BERT's training data and input representation.
*   **LTR & No NSP + BiLSTM:** The LTR model augmented with a randomly initialized Bidirectional LSTM on top during fine-tuning.

**Table 5** presents the results of these ablation studies on the Development Set for five tasks: MNLI-m (Matched), QNLI, MRPC, SST-2, and SQuAD.
*   **Metrics:** Accuracy (Acc) is reported for MNLI-m, QNLI, MRPC, and SST-2; F1 score is reported for SQuAD.
*   **Findings:** The table shows that removing NSP ("No NSP") significantly reduces performance on QNLI, MNLI, and SQuAD compared to the full `BERTBASE`. Comparing "No NSP" to "LTR & No NSP," the bidirectional model outperforms the left-to-right model across all tasks. The addition of a BiLSTM to the LTR model improves SQuAD results but degrades performance on GLUE tasks (MNLI, QNLI, MRPC, SST-2).

**Section 5.2: Effect of Model Size**
This subsection explores how scaling the number of layers, hidden units, and attention heads affects accuracy. It notes that larger models lead to strict accuracy improvements across datasets, even those with small training sets like MRPC (3,600 examples). The text compares BERT's parameter count (`BERTBASE` at 110M; `BERTLARGE` at 340M) against previous literature on Transformer sizes. It argues that while scaling is known to help large-scale tasks, this work demonstrates its efficacy for small-scale tasks provided the model is sufficiently pre-trained.

**Section 5.3: Feature-based Approach with BERT**
This subsection compares the standard "fine-tuning" approach (jointly updating all parameters) against a "feature-based" approach (extracting fixed features from the pre-trained model). The comparison uses the CoNLL-2003 Named Entity Recognition (NER) task.
*   **Methodology:** For the feature-based approach, activations are extracted from one or more layers without fine-tuning BERT parameters. These embeddings are fed into a randomly initialized two-layer 768-dimensional BiLSTM before a classification layer.
*   **Results:** The text states that `BERTLARGE` performs competitively with state-of-the-art methods in this setting. Specifically, concatenating token representations from the top four hidden layers yields results only 0.3 F1 behind full fine-tuning.
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | X (frames the whole of Section 5 rather than the table) | The provided content is from Section 5 ("Ablation Studies") of a research paper titled "BE |
| 2 | M | **Section 5.1: Effect of Pre-training Tasks** |
| 3 | C | This subsection investigates the impact of specific pre-training objectives—specifically " |
| 4 | C | *   **No NSP:** A bidirectional model trained with MLM but without the NSP task. |
| 5 | C | *   **LTR & No NSP:** A left-to-right language model (LTR) trained without NSP, comparable |
| 6 | C | *   **LTR & No NSP + BiLSTM:** The LTR model augmented with a randomly initialized Bidirec |
| 8 | S | **Table 5** presents the results of these ablation studies on the Development Set for five |
| 9 | D | *   **Metrics:** Accuracy (Acc) is reported for MNLI-m, QNLI, MRPC, and SST-2; F1 score is |
| 10 | P (the prose's findings presented as what 'the table shows') | *   **Findings:** The table shows that removing NSP ("No NSP") significantly reduces perfo |
| 12 | M | **Section 5.2: Effect of Model Size** |
| 13 | N | This subsection explores how scaling the number of layers, hidden units, and attention hea |
| 15 | M | **Section 5.3: Feature-based Approach with BERT** |
| 16 | N | This subsection compares the standard "fine-tuning" approach (jointly updating all paramet |
| 17 | N | *   **Methodology:** For the feature-based approach, activations are extracted from one or |
| 18 | N | *   **Results:** The text states that `BERTLARGE` performs competitively with state-of-the |

#### The two units of the Descriptor split condition

Unit 1 (1823 characters, 451 tokens):

```markdown
The provided content is from Section 5 ("Ablation Studies") of a research paper titled "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding." It details experiments designed to evaluate the relative importance of specific architectural choices, pre-training objectives, and model scaling in the BERT framework. The section is organized into three subsections (5.1, 5.2, and 5.3) and includes one visible data table (Table 5).

**Section 5.1: Effect of Pre-training Tasks**
This subsection investigates the impact of specific pre-training objectives—specifically "Masked Language Modeling" (MLM), "Next Sentence Prediction" (NSP), and bidirectionality—on downstream performance. It compares three model configurations against the standard `BERTBASE` architecture:
*   **No NSP:** A bidirectional model trained with MLM but without the NSP task.
*   **LTR & No NSP:** A left-to-right language model (LTR) trained without NSP, comparable to OpenAI GPT but using BERT's training data and input representation.
*   **LTR & No NSP + BiLSTM:** The LTR model augmented with a randomly initialized Bidirectional LSTM on top during fine-tuning.

**Table 5** presents the results of these ablation studies on the Development Set for five tasks: MNLI-m (Matched), QNLI, MRPC, SST-2, and SQuAD.
*   **Metrics:** Accuracy (Acc) is reported for MNLI-m, QNLI, MRPC, and SST-2; F1 score is reported for SQuAD.
*   **Findings:** The table shows that removing NSP ("No NSP") significantly reduces performance on QNLI, MNLI, and SQuAD compared to the full `BERTBASE`. Comparing "No NSP" to "LTR & No NSP," the bidirectional model outperforms the left-to-right model across all tasks. The addition of a BiLSTM to the LTR model improves SQuAD results but degrades performance on GLUE tasks (MNLI, QNLI, MRPC, SST-2).
```

Unit 2 (1418 characters, 305 tokens):

```markdown
**Section 5.2: Effect of Model Size**
This subsection explores how scaling the number of layers, hidden units, and attention heads affects accuracy. It notes that larger models lead to strict accuracy improvements across datasets, even those with small training sets like MRPC (3,600 examples). The text compares BERT's parameter count (`BERTBASE` at 110M; `BERTLARGE` at 340M) against previous literature on Transformer sizes. It argues that while scaling is known to help large-scale tasks, this work demonstrates its efficacy for small-scale tasks provided the model is sufficiently pre-trained.

**Section 5.3: Feature-based Approach with BERT**
This subsection compares the standard "fine-tuning" approach (jointly updating all parameters) against a "feature-based" approach (extracting fixed features from the pre-trained model). The comparison uses the CoNLL-2003 Named Entity Recognition (NER) task.
*   **Methodology:** For the feature-based approach, activations are extracted from one or more layers without fine-tuning BERT parameters. These embeddings are fed into a randomly initialized two-layer 768-dimensional BiLSTM before a classification layer.
*   **Results:** The text states that `BERTLARGE` performs competitively with state-of-the-art methods in this setting. Specifically, concatenating token representations from the top four hidden layers yields results only 0.3 F1 behind full fine-tuning.
```

### 6.6 T6: Ablation over BERT model size

**Analysis.**

- **Context.** Wrong (5.3; its own section 5.2 is in T5's input). See §3.
- **About the table.** 32%: the column definitions and two perplexity values.
- **Neighbouring content.** 65% is the NER study and Table 7's result.
- **Errors.** Six rows called five, and a trend derived from the table.
- **Retrieval.** Out of the top 5 for every question when whole.

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| R02: language model perplexity of the 24-layer BERT | 1 | 1 | 25 | 1 | 1 | 1 |
| R05: which BERT model size gave the best MRPC accuracy | 1 | 4 | 13 | 3 | 4 | 5 |
| R09: effect of the number of transformer layers and attention heads on accuracy | 2 | 5 | 21 | 2 | 4 | 4 |
| R13: how accurately does BERT classify the sentiment of sentences | 5 | 17 | 16 | 33 | 6 | 11 |
| N08: With 6 layers, which hidden size and number of attention heads gave the better MNLI accuracy? | 1 | 9 | 16 | 1 | 1 | 1 |

**Tokens.** Raw 261; descriptor input 866 (text and image); descriptor output 558; descriptor embedded whole 545, split 364 + 182.

#### Original table

Experiment 02's reference transcription (`table-retrieval/tables/BT6.md`; numbers verified against the PDF text layer):

**Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of attention heads. "LM (ppl)" is the masked LM perplexity of held-out training data.**

| Hyperparams #L | Hyperparams #H | Hyperparams #A | LM (ppl) | Dev Set Accuracy MNLI-m | Dev Set Accuracy MRPC | Dev Set Accuracy SST-2 |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 768 | 12 | 5.84 | 77.9 | 79.8 | 88.4 |
| 6 | 768 | 3 | 5.24 | 80.6 | 82.2 | 90.7 |
| 6 | 768 | 12 | 4.68 | 81.9 | 84.8 | 91.3 |
| 12 | 768 | 12 | 3.99 | 84.4 | 86.7 | 92.9 |
| 12 | 1024 | 16 | 3.54 | 85.7 | 86.9 | 93.3 |
| 24 | 1024 | 16 | 3.23 | 86.6 | 87.8 | 93.7 |

![T6 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T6-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `validation-011/BT6`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
All of the BERT results presented so far have used the ﬁne-tuning approach, where a simple classiﬁ- cation layer is added to the pre-trained model, and all parameters are jointly ﬁne-tuned on a down- stream task. However, the feature-based approach, where ﬁxed features are extracted from the pre- trained model, has certain advantages. First, not all tasks can be easily represented by a Trans- former encoder architecture, and therefore require a task-speciﬁc model architecture to be added. Second, there are major computational beneﬁts to pre-compute an expensive representation of the training data once and then run many experiments with cheaper models on top of this representation.
In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003). In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data. Following standard practice, we for- mulate this as a tagging task but do not use a CRF
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
[Table: contents not included]
layer in the output. We use the representation of the ﬁrst sub-token as the input to the token-level classiﬁer over the NER label set.
To ablate the ﬁne-tuning approach, we apply the feature-based approach by extracting the activa- tions from one or more layers without ﬁne-tuning any parameters of BERT. These contextual em- beddings are used as input to a randomly initial- ized two-layer 768-dimensional BiLSTM before the classiﬁcation layer.
Results are presented in Table 7. BERTLARGE performs competitively with state-of-the-art meth- ods. The best performing method concatenates the token representations from the top four hidden lay- ers of the pre-trained Transformer, which is only 0.3 F1 behind ﬁne-tuning the entire model. This demonstrates that BERT is effective for both ﬁne- tuning and feature-based approaches.

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes an ablation study (Section 5.3) within a research paper regarding the **BERT** model. The section focuses on comparing two methods of applying pre-trained models to downstream tasks: the **fine-tuning approach** and the **feature-based approach**.

**Content Overview**
The text explains that while previous results in the document utilized fine-tuning (adding a classification layer and updating all parameters), this section investigates the feature-based approach. This method involves extracting fixed features from the pre-trained model without updating its parameters, which is noted as advantageous for tasks requiring specific architectures or for computational efficiency via pre-computation.

The study applies BERT to the **CoNLL-2003 Named Entity Recognition (NER)** task. The methodology includes:
*   Using a case-preserving WordPiece model with maximal document context.
*   Formulating the task as tagging without a Conditional Random Field (CRF) layer.
*   Using the representation of the first sub-token for classification.
*   For the feature-based approach, extracting activations from one or more layers to serve as input for a randomly initialized two-layer 768-dimensional BiLSTM.

**Table 6 Description**
The content includes **Table 6**, titled "Ablation over BERT model size." This table presents data correlating hyperparameters with performance metrics on the development set.

*   **Columns:**
    *   **#L**: The number of layers.
    *   **#H**: The hidden size.
    *   **#A**: The number of attention heads.
    *   **LM (ppl)**: The masked Language Model perplexity of held-out training data.
    *   **MNLI-m, MRPC, SST-2**: Accuracy scores on specific datasets.

*   **Rows:** The table lists five configurations ranging from a small model (#L=3) to the largest configuration used in the study (#L=24, #H=1024, #A=16). As the model size increases (e.g., from 3 layers to 24), the LM perplexity decreases (improves from 5.84 to 3.23), and accuracy scores generally increase across all listed tasks.

**Results Summary**
The text concludes by referencing **Table 7** (which is not included in the provided content). It states that BERT performs competitively with state-of-the-art methods using the feature-based approach. Specifically, concatenating token representations from the top four hidden layers resulted in performance only 0.3 F1 behind fine-tuning the entire model, demonstrating BERT's effectiveness for both approaches.
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | N | The provided content describes an ablation study (Section 5.3) within a research paper reg |
| 2 | M | **Content Overview** |
| 3 | N | The text explains that while previous results in the document utilized fine-tuning (adding |
| 5 | N | The study applies BERT to the **CoNLL-2003 Named Entity Recognition (NER)** task. The meth |
| 6 | N | *   Using a case-preserving WordPiece model with maximal document context. |
| 7 | N | *   Formulating the task as tagging without a Conditional Random Field (CRF) layer. |
| 8 | N | *   Using the representation of the first sub-token for classification. |
| 9 | N | *   For the feature-based approach, extracting activations from one or more layers to serv |
| 11 | M | **Table 6 Description** |
| 12 | S | The content includes **Table 6**, titled "Ablation over BERT model size." This table prese |
| 14 | M | *   **Columns:** |
| 15 | D | *   **#L**: The number of layers. |
| 16 | D | *   **#H**: The hidden size. |
| 17 | D | *   **#A**: The number of attention heads. |
| 18 | D | *   **LM (ppl)**: The masked Language Model perplexity of held-out training data. |
| 19 | D | *   **MNLI-m, MRPC, SST-2**: Accuracy scores on specific datasets. |
| 21 | V (rows (D) and a trend derived from them (V)) | *   **Rows:** The table lists five configurations ranging from a small model (#L=3) to the |
| 23 | M | **Results Summary** |
| 24 | N | The text concludes by referencing **Table 7** (which is not included in the provided conte |

#### The two units of the Descriptor split condition

Unit 1 (1728 characters, 364 tokens):

```markdown
The provided content describes an ablation study (Section 5.3) within a research paper regarding the **BERT** model. The section focuses on comparing two methods of applying pre-trained models to downstream tasks: the **fine-tuning approach** and the **feature-based approach**.

**Content Overview**
The text explains that while previous results in the document utilized fine-tuning (adding a classification layer and updating all parameters), this section investigates the feature-based approach. This method involves extracting fixed features from the pre-trained model without updating its parameters, which is noted as advantageous for tasks requiring specific architectures or for computational efficiency via pre-computation.

The study applies BERT to the **CoNLL-2003 Named Entity Recognition (NER)** task. The methodology includes:
*   Using a case-preserving WordPiece model with maximal document context.
*   Formulating the task as tagging without a Conditional Random Field (CRF) layer.
*   Using the representation of the first sub-token for classification.
*   For the feature-based approach, extracting activations from one or more layers to serve as input for a randomly initialized two-layer 768-dimensional BiLSTM.

**Table 6 Description**
The content includes **Table 6**, titled "Ablation over BERT model size." This table presents data correlating hyperparameters with performance metrics on the development set.

*   **Columns:**
    *   **#L**: The number of layers.
    *   **#H**: The hidden size.
    *   **#A**: The number of attention heads.
    *   **LM (ppl)**: The masked Language Model perplexity of held-out training data.
    *   **MNLI-m, MRPC, SST-2**: Accuracy scores on specific datasets.
```

Unit 2 (768 characters, 182 tokens):

```markdown
*   **Rows:** The table lists five configurations ranging from a small model (#L=3) to the largest configuration used in the study (#L=24, #H=1024, #A=16). As the model size increases (e.g., from 3 layers to 24), the LM perplexity decreases (improves from 5.84 to 3.23), and accuracy scores generally increase across all listed tasks.

**Results Summary**
The text concludes by referencing **Table 7** (which is not included in the provided content). It states that BERT performs competitively with state-of-the-art methods using the feature-based approach. Specifically, concatenating token representations from the top four hidden layers resulted in performance only 0.3 F1 behind fine-tuning the entire model, demonstrating BERT's effectiveness for both approaches.
```

### 6.7 T7: CoNLL-2003 Named Entity Recognition results

**Analysis.**

- **Context.** Correct. See §3.
- **About the table.** 68%: the row groups (fine-tuning, feature-based) and all six feature-based methods by name,
  three values and the caption's note.
- **The rest.** Method (14%) and prose findings (14%).
- **Retrieval.** Best as a whole unit (2 and 3), still below Raw (1 and 1).

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| N03: Which feature-based layer combination came closest to fine-tuning on CoNLL-2003 NER? | 1 | 7 | 2 | 3 | 1 | 2 |
| N04: What dev F1 did the embeddings-only feature-based approach get on NER? | 1 | 6 | 3 | 3 | 1 | 1 |

**Tokens.** Raw 226; descriptor input 926 (text and image); descriptor output 628; descriptor embedded whole 612, split 254 + 359.

#### Original table

No reference transcription exists for this table (Experiment 02 did not use it). The original is the page region below, which is also the image the descriptor model was given.

![T7 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T7-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
System Dev F1 Test F1
ELMo (Peters et al., 2018a) 95.7 92.2 CVT (Clark et al., 2018) - 92.6 CSE (Akbik et al., 2018) - 93.1
Fine-tuning approach
BERTLARGE 96.6 92.8 BERTBASE 96.4 92.4
Feature-based approach (BERTBASE)
Embeddings 91.0 - Second-to-Last Hidden 95.6 - Last Hidden 94.9 - Weighted Sum Last Four Hidden 95.9 - Concat Last Four Hidden 96.1 - Weighted Sum All 12 Layers 95.5 -
Table 7: CoNLL-2003 Named Entity Recognition re- sults. Hyperparameters were selected using the Dev set. The reported Dev and Test scores are averaged over 5 random restarts using those hyperparameters.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `descriptor/T7 (this run)`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
All of the BERT results presented so far have used the ﬁne-tuning approach, where a simple classiﬁ- cation layer is added to the pre-trained model, and all parameters are jointly ﬁne-tuned on a down- stream task. However, the feature-based approach, where ﬁxed features are extracted from the pre- trained model, has certain advantages. First, not all tasks can be easily represented by a Trans- former encoder architecture, and therefore require a task-speciﬁc model architecture to be added. Second, there are major computational beneﬁts to pre-compute an expensive representation of the training data once and then run many experiments with cheaper models on top of this representation.
In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003). In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data. Following standard practice, we for- mulate this as a tagging task but do not use a CRF
[Table: contents not included]
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
layer in the output. We use the representation of the ﬁrst sub-token as the input to the token-level classiﬁer over the NER label set.
To ablate the ﬁne-tuning approach, we apply the feature-based approach by extracting the activa- tions from one or more layers without ﬁne-tuning any parameters of BERT. These contextual em- beddings are used as input to a randomly initial- ized two-layer 768-dimensional BiLSTM before the classiﬁcation layer.
Results are presented in Table 7. BERTLARGE performs competitively with state-of-the-art meth- ods. The best performing method concatenates the token representations from the top four hidden lay- ers of the pre-trained Transformer, which is only 0.3 F1 behind ﬁne-tuning the entire model. This demonstrates that BERT is effective for both ﬁne- tuning and feature-based approaches.

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes an ablation study (Section 5.3) from a research paper regarding the **BERT** model, specifically comparing two methods of applying pre-trained models to downstream tasks: the **fine-tuning approach** and the **feature-based approach**. The study focuses on the **CoNLL-2003 Named Entity Recognition (NER)** task.

**Content Overview**
The text explains that while previous results in the document used fine-tuning, this section evaluates a feature-based approach where fixed features are extracted from the pre-trained model without updating its parameters. The authors outline the specific methodology used for this comparison:
*   **Input Processing:** A case-preserving WordPiece model is used, incorporating maximal document context.
*   **Feature Extraction:** Activations are extracted from one or more layers of BERT without fine-tuning.
*   **Downstream Architecture:** These contextual embeddings serve as input to a randomly initialized two-layer BiLSTM (768-dimensional) followed by a classification layer. The representation of the first sub-token is used for token-level classification.

**Table 7 Description**
The content includes **Table 7**, which presents the CoNLL-2003 Named Entity Recognition results comparing various systems.

*   **Columns:** The table lists three columns: "System," "Dev F1," and "Test F1."
*   **Systems Evaluated:**
    *   **Baselines:** ELMo, CVT, and CSE (results from other papers).
    *   **Fine-tuning approach:** BERT$_{LARGE}$ and BERT$_{BASE}$.
    *   **Feature-based approach (BERT$_{BASE}$):** This section lists specific methods of extracting features:
        *   Embeddings
        *   Second-to-Last Hidden
        *   Last Hidden
        *   Weighted Sum Last Four Hidden
        *   Concat Last Four Hidden
        *   Weighted Sum All 12 Layers
*   **Data Values:** The table provides numerical scores for Dev F1 and Test F1. For example, BERT$_{LARGE}$ (fine-tuning) achieved a Dev F1 of 96.6 and Test F1 of 92.8. The best feature-based method ("Concat Last Four Hidden") achieved a Dev F1 of 96.1.
*   **Caption:** The table caption notes that hyperparameters were selected using the Dev set, and reported scores are averaged over 5 random restarts.

**Summary Text**
The text following the table summarizes the findings:
*   BERT$_{LARGE}$ performs competitively with state-of-the-art methods.
*   The best feature-based method (concatenating token representations from the top four hidden layers) achieved a score only 0.3 F1 behind the fine-tuned model.
*   The conclusion states that these results demonstrate BERT's effectiveness for both fine-tuning and feature-based approaches.
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | S | The provided content describes an ablation study (Section 5.3) from a research paper regar |
| 2 | M | **Content Overview** |
| 3 | C | The text explains that while previous results in the document used fine-tuning, this secti |
| 4 | X | *   **Input Processing:** A case-preserving WordPiece model is used, incorporating maximal |
| 5 | C | *   **Feature Extraction:** Activations are extracted from one or more layers of BERT with |
| 6 | X (the BiLSTM architecture (X) and the first-sub-token rule (X)) | *   **Downstream Architecture:** These contextual embeddings serve as input to a randomly  |
| 8 | M | **Table 7 Description** |
| 9 | S | The content includes **Table 7**, which presents the CoNLL-2003 Named Entity Recognition r |
| 11 | D | *   **Columns:** The table lists three columns: "System," "Dev F1," and "Test F1." |
| 12 | M | *   **Systems Evaluated:** |
| 13 | D | *   **Baselines:** ELMo, CVT, and CSE (results from other papers). |
| 14 | D | *   **Fine-tuning approach:** BERT$_{LARGE}$ and BERT$_{BASE}$. |
| 15 | D | *   **Feature-based approach (BERT$_{BASE}$):** This section lists specific methods of ext |
| 16 | D | *   Embeddings |
| 17 | D | *   Second-to-Last Hidden |
| 18 | D | *   Last Hidden |
| 19 | D | *   Weighted Sum Last Four Hidden |
| 20 | D | *   Concat Last Four Hidden |
| 21 | D | *   Weighted Sum All 12 Layers |
| 22 | V | *   **Data Values:** The table provides numerical scores for Dev F1 and Test F1. For examp |
| 23 | C | *   **Caption:** The table caption notes that hyperparameters were selected using the Dev  |
| 25 | M | **Summary Text** |
| 26 | M | The text following the table summarizes the findings: |
| 27 | P | *   BERT$_{LARGE}$ performs competitively with state-of-the-art methods. |
| 28 | P | *   The best feature-based method (concatenating token representations from the top four h |
| 29 | P | *   The conclusion states that these results demonstrate BERT's effectiveness for both fin |

#### The two units of the Descriptor split condition

Unit 1 (1279 characters, 254 tokens):

```markdown
The provided content describes an ablation study (Section 5.3) from a research paper regarding the **BERT** model, specifically comparing two methods of applying pre-trained models to downstream tasks: the **fine-tuning approach** and the **feature-based approach**. The study focuses on the **CoNLL-2003 Named Entity Recognition (NER)** task.

**Content Overview**
The text explains that while previous results in the document used fine-tuning, this section evaluates a feature-based approach where fixed features are extracted from the pre-trained model without updating its parameters. The authors outline the specific methodology used for this comparison:
*   **Input Processing:** A case-preserving WordPiece model is used, incorporating maximal document context.
*   **Feature Extraction:** Activations are extracted from one or more layers of BERT without fine-tuning.
*   **Downstream Architecture:** These contextual embeddings serve as input to a randomly initialized two-layer BiLSTM (768-dimensional) followed by a classification layer. The representation of the first sub-token is used for token-level classification.

**Table 7 Description**
The content includes **Table 7**, which presents the CoNLL-2003 Named Entity Recognition results comparing various systems.
```

Unit 2 (1401 characters, 359 tokens):

```markdown
*   **Columns:** The table lists three columns: "System," "Dev F1," and "Test F1."
*   **Systems Evaluated:**
    *   **Baselines:** ELMo, CVT, and CSE (results from other papers).
    *   **Fine-tuning approach:** BERT$_{LARGE}$ and BERT$_{BASE}$.
    *   **Feature-based approach (BERT$_{BASE}$):** This section lists specific methods of extracting features:
        *   Embeddings
        *   Second-to-Last Hidden
        *   Last Hidden
        *   Weighted Sum Last Four Hidden
        *   Concat Last Four Hidden
        *   Weighted Sum All 12 Layers
*   **Data Values:** The table provides numerical scores for Dev F1 and Test F1. For example, BERT$_{LARGE}$ (fine-tuning) achieved a Dev F1 of 96.6 and Test F1 of 92.8. The best feature-based method ("Concat Last Four Hidden") achieved a Dev F1 of 96.1.
*   **Caption:** The table caption notes that hyperparameters were selected using the Dev set, and reported scores are averaged over 5 random restarts.

**Summary Text**
The text following the table summarizes the findings:
*   BERT$_{LARGE}$ performs competitively with state-of-the-art methods.
*   The best feature-based method (concatenating token representations from the top four hidden layers) achieved a score only 0.3 F1 behind the fine-tuned model.
*   The conclusion states that these results demonstrate BERT's effectiveness for both fine-tuning and feature-based approaches.
```

### 6.8 T8: Ablation over different masking strategies

**Analysis.**

- **Context.** Correct and narrow (C.2).
- **About the table.** 75%, the highest: the two header groups, the probabilities, MNLI and NER with their
  sub-columns, and the definitions of MASK, SAME and RND (given twice: redundancy).
- **The rest.** Framing 13% and the prose's three findings (P 12%).
- **Values.** None. It hedges the unit of the scores.
- **Retrieval.** Stable at 2–3 in Split and Single for all four questions, where Raw ranks 1, 2, 1, 3.

**Retrieval (gold-table rank).**

| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |
|---|---|---|---|---|---|---|
| R07: which masking strategy works best for feature-based NER | 1 | 2 | 3 | 2 | 2 | 2 |
| R08: how the masking strategy in pre-training affects fine-tuning and feature-based results | 2 | 2 | 2 | 3 | 1 | 1 |
| R10: masking rates MASK SAME RND fine-tune feature-based | 1 | 2 | 3 | 1 | 1 | 1 |
| N11: What fine-tuned MNLI accuracy did BERT get when masking used only random tokens? | 3 | 3 | 3 | 11 | 4 | 2 |

**Tokens.** Raw 194; descriptor input 773 (text and image); descriptor output 656; descriptor embedded whole 631, split 323 + 309.

#### Original table

Experiment 02's reference transcription (`table-retrieval/tables/BT8.md`; numbers verified against the PDF text layer):

**Table 8: Ablation over different masking strategies.**

| Masking Rates MASK | Masking Rates SAME | Masking Rates RND | Dev Set Results MNLI Fine-tune | Dev Set Results NER Fine-tune | Dev Set Results NER Feature-based |
| --- | --- | --- | --- | --- | --- |
| 80% | 10% | 10% | 84.2 | 95.4 | 94.9 |
| 100% | 0% | 0% | 84.3 | 94.9 | 94.0 |
| 80% | 0% | 20% | 84.1 | 95.2 | 94.6 |
| 80% | 20% | 0% | 84.4 | 95.2 | 94.7 |
| 0% | 20% | 80% | 83.7 | 94.8 | 94.6 |
| 0% | 0% | 100% | 83.6 | 94.9 | 94.6 |

![T8 as rendered from the PDF page (150 dpi), the descriptor model's input image](images/T8-input-1.png)

#### Raw representation (the Raw condition's unit, byte for byte)

```text
Masking Rates Dev Set Results
MASK SAME RND MNLI NER Fine-tune Fine-tune Feature-based
80% 10% 10% 84.2 95.4 94.9 100% 0% 0% 84.3 94.9 94.0 80% 0% 20% 84.1 95.2 94.6 80% 20% 0% 84.4 95.2 94.7 0% 20% 80% 83.7 94.8 94.6 0% 0% 100% 83.6 94.9 94.6
Table 8: Ablation over different masking strategies.
```

#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `validation-011/BT8`)

```text
You will be given content from a document, with context from around it. Write a faithful description of what the content is about and what knowledge it contains, so that someone who has not seen it can understand what information it holds: what it covers, how it is organised, and what its terms, units and notation mean.

- Describe; do not investigate. Do not analyse or evaluate the content, or derive findings, trends, comparisons or conclusions from it.
- Use the context to understand the content, not to describe the surrounding document.
- State only what the content and its context support.

CONTEXT (from the document)
Document: document-001.pdf (PDF)
Title: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
Author: Jacob Devlin ; Ming-Wei Chang ; Kenton Lee ; Kristina Toutanova
Subject: N19-1 2019
Section: BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures

SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)
In Section 3.1, we mention that BERT uses a mixed strategy for masking the target tokens when pre-training with the masked language model (MLM) objective. The following is an ablation study to evaluate the effect of different masking strategies.
Note that the purpose of the masking strategies is to reduce the mismatch between pre-training
[Chart: contents not included]
and ﬁne-tuning, as the [MASK] symbol never ap- pears during the ﬁne-tuning stage. We report the Dev results for both MNLI and NER. For NER, we report both ﬁne-tuning and feature-based ap- proaches, as we expect the mismatch will be am- pliﬁed for the feature-based approach as the model will not have the chance to adjust the representa- tions.
[TARGET TABLE: begin]
[img]
[TARGET TABLE: end]
The results are presented in Table 8. In the table, MASK means that we replace the target token with the [MASK] symbol for MLM; SAME means that we keep the target token as is; RND means that we replace the target token with another random token.
The numbers in the left part of the table repre- sent the probabilities of the speciﬁc strategies used during MLM pre-training (BERT uses 80%, 10%, 10%). The right part of the paper represents the Dev set results. For the feature-based approach, we concatenate the last 4 layers of BERT as the features, which was shown to be the best approach in Section 5.3.
From the table it can be seen that ﬁne-tuning is surprisingly robust to different masking strategies. However, as expected, using only the MASK strat- egy was problematic when applying the feature- based approach to NER. Interestingly, using only the RND strategy performs much worse than our strategy as well.

```

#### Descriptor (complete, as generated and embedded)

```markdown
The provided content describes an ablation study (Table 8) evaluating the impact of different masking strategies used during the Masked Language Model (MLM) pre-training phase of BERT. The objective is to assess how these strategies affect performance on downstream tasks, specifically Natural Language Inference (MNLI) and Named Entity Recognition (NER).

**Organization and Structure**
The content consists of a textual introduction explaining the study's purpose, followed by Table 8, which presents quantitative results, and a concluding paragraph interpreting those results.

**Table 8: Ablation over different masking strategies**
The table is divided into two main sections: "Masking Rates" (probabilities) and "Dev Set Results" (performance metrics).

*   **Masking Rates:** The left side of the table lists three columns representing the probability distribution used to select a masking strategy for each target token during pre-training.
    *   **MASK:** The probability of replacing a token with the `[MASK]` symbol.
    *   **SAME:** The probability of keeping the token unchanged.
    *   **RND:** The probability of replacing the token with a random token.
    *   The rows represent different combinations of these probabilities (e.g., 80%, 10%, 10%).

*   **Dev Set Results:** The right side of the table displays performance scores on development sets for two tasks:
    *   **MNLI:** Reported under a single column labeled "Fine-tune."
    *   **NER:** Reported under two sub-columns: "Fine-tune" and "Feature-based."

**Terms, Units, and Notation**
*   **Masking Strategies:** The text defines the specific operations corresponding to the table headers:
    *   **MASK:** Replaces the target token with the `[MASK]` symbol.
    *   **SAME:** Keeps the target token as is.
    *   **RND:** Replaces the target token with another random token.
*   **Fine-tune vs. Feature-based:** The text distinguishes between two evaluation methods for NER:
    *   **Fine-tune:** Standard fine-tuning of the model parameters.
    *   **Feature-based:** A method where features are extracted from the model without updating weights. Specifically, the text notes that for this approach, "the last 4 layers of BERT" are concatenated to form the features.
*   **Numerical Values:** The numbers in the table represent performance scores (likely accuracy or F1 score, though units are not explicitly defined in the snippet) on the respective development sets.

**Summary of Findings Presented**
The text accompanying the table highlights three key observations derived from the data:
1.  Fine-tuning performance is robust across different masking strategies.
2.  Using only the `MASK` strategy (100% probability) results in poor performance for the feature-based NER approach, attributed to the mismatch between pre-training and fine-tuning stages.
3.  Using only the `RND` strategy performs significantly worse than the mixed strategy (80/10/10).
```

#### Line labels

| Line | Label | Start of line |
|---|---|---|
| 0 | S | The provided content describes an ablation study (Table 8) evaluating the impact of differ |
| 2 | M | **Organization and Structure** |
| 3 | M | The content consists of a textual introduction explaining the study's purpose, followed by |
| 5 | S | **Table 8: Ablation over different masking strategies** |
| 6 | D | The table is divided into two main sections: "Masking Rates" (probabilities) and "Dev Set  |
| 8 | D | *   **Masking Rates:** The left side of the table lists three columns representing the pro |
| 9 | D | *   **MASK:** The probability of replacing a token with the `[MASK]` symbol. |
| 10 | D | *   **SAME:** The probability of keeping the token unchanged. |
| 11 | D | *   **RND:** The probability of replacing the token with a random token. |
| 12 | D | *   The rows represent different combinations of these probabilities (e.g., 80%, 10%, 10%) |
| 14 | D | *   **Dev Set Results:** The right side of the table displays performance scores on develo |
| 15 | D | *   **MNLI:** Reported under a single column labeled "Fine-tune." |
| 16 | D | *   **NER:** Reported under two sub-columns: "Fine-tune" and "Feature-based." |
| 18 | M | **Terms, Units, and Notation** |
| 19 | C | *   **Masking Strategies:** The text defines the specific operations corresponding to the  |
| 20 | C | *   **MASK:** Replaces the target token with the `[MASK]` symbol. |
| 21 | C | *   **SAME:** Keeps the target token as is. |
| 22 | C | *   **RND:** Replaces the target token with another random token. |
| 23 | C | *   **Fine-tune vs. Feature-based:** The text distinguishes between two evaluation methods |
| 24 | C | *   **Fine-tune:** Standard fine-tuning of the model parameters. |
| 25 | C | *   **Feature-based:** A method where features are extracted from the model without updati |
| 26 | C (says the values are scores but hedges their unit ('likely accuracy or F1')) | *   **Numerical Values:** The numbers in the table represent performance scores (likely ac |
| 28 | M | **Summary of Findings Presented** |
| 29 | M | The text accompanying the table highlights three key observations derived from the data: |
| 30 | P | 1.  Fine-tuning performance is robust across different masking strategies. |
| 31 | P | 2.  Using only the `MASK` strategy (100% probability) results in poor performance for the  |
| 32 | P | 3.  Using only the `RND` strategy performs significantly worse than the mixed strategy (80 |

#### The two units of the Descriptor split condition

Unit 1 (1537 characters, 323 tokens):

```markdown
The provided content describes an ablation study (Table 8) evaluating the impact of different masking strategies used during the Masked Language Model (MLM) pre-training phase of BERT. The objective is to assess how these strategies affect performance on downstream tasks, specifically Natural Language Inference (MNLI) and Named Entity Recognition (NER).

**Organization and Structure**
The content consists of a textual introduction explaining the study's purpose, followed by Table 8, which presents quantitative results, and a concluding paragraph interpreting those results.

**Table 8: Ablation over different masking strategies**
The table is divided into two main sections: "Masking Rates" (probabilities) and "Dev Set Results" (performance metrics).

*   **Masking Rates:** The left side of the table lists three columns representing the probability distribution used to select a masking strategy for each target token during pre-training.
    *   **MASK:** The probability of replacing a token with the `[MASK]` symbol.
    *   **SAME:** The probability of keeping the token unchanged.
    *   **RND:** The probability of replacing the token with a random token.
    *   The rows represent different combinations of these probabilities (e.g., 80%, 10%, 10%).

*   **Dev Set Results:** The right side of the table displays performance scores on development sets for two tasks:
    *   **MNLI:** Reported under a single column labeled "Fine-tune."
    *   **NER:** Reported under two sub-columns: "Fine-tune" and "Feature-based."
```

Unit 2 (1408 characters, 309 tokens):

```markdown
**Terms, Units, and Notation**
*   **Masking Strategies:** The text defines the specific operations corresponding to the table headers:
    *   **MASK:** Replaces the target token with the `[MASK]` symbol.
    *   **SAME:** Keeps the target token as is.
    *   **RND:** Replaces the target token with another random token.
*   **Fine-tune vs. Feature-based:** The text distinguishes between two evaluation methods for NER:
    *   **Fine-tune:** Standard fine-tuning of the model parameters.
    *   **Feature-based:** A method where features are extracted from the model without updating weights. Specifically, the text notes that for this approach, "the last 4 layers of BERT" are concatenated to form the features.
*   **Numerical Values:** The numbers in the table represent performance scores (likely accuracy or F1 score, though units are not explicitly defined in the snippet) on the respective development sets.

**Summary of Findings Presented**
The text accompanying the table highlights three key observations derived from the data:
1.  Fine-tuning performance is robust across different masking strategies.
2.  Using only the `MASK` strategy (100% probability) results in poor performance for the feature-based NER approach, attributed to the mismatch between pre-training and fine-tuning stages.
3.  Using only the `RND` strategy performs significantly worse than the mixed strategy (80/10/10).
```

