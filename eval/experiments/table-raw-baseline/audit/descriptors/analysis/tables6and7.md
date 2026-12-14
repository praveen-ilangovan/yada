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
