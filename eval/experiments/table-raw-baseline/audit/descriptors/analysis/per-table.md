## T1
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

## T2
- **Context.** Correct (4.2 SQuAD v1.1).
- **About the table.** 39%, the most value-rich descriptor (18% V: every BERT row's scores and the human row).
- **The rest.** 47% is the SQuAD fine-tuning formulation and settings (X), which identify the task, not the table.
- **Retrieval.** Single improved on Split for R04 and N09 (7 → 5) but stays below Raw. The SQuAD 2.0 table's
  descriptor (T3) outranks it for N10, sharing the same SQuAD 1.1 method text.

## T3
- **Context.** Wrong: the parser places Table 3 (SQuAD 2.0) under "4.2 SQuAD v1.1", so its input is Table 2's
  section, word for word.
- **Neighbouring content.** 62% is that section's method and settings (N), presented as this table's. The settings
  are wrong for SQuAD 2.0.
- **What it lacks.** No value, and nothing about unanswerable questions, SQuAD 2.0's defining feature.
- **What still works.** The system list (D) and the subject sentence.
- **Retrieval.** First for R03 and R11 when split (a short first unit, 159 tokens, carrying the subject); fourth for
  both when whole.

## T4
- **Context.** Wrong: Table 4 (SWAG) sits under "4.3 SQuAD v2.0".
- **Subject.** The descriptor frames itself as "applying the BERT model to the SQuAD v2.0 reading comprehension task".
- **Neighbouring content.** 62% is SQuAD 2.0's method, settings and its "+5.1 F1" claim (N). The model noticed the
  mismatch ("the text also references 'Table 3' … though the table image provided is labeled Table 4").
- **What identifies it.** SWAG appears only through the caption, with BERT's values and the dagger note.
- **Retrieval.** N01 2, N02 2 (Single) against 1 and 1 (Raw).

## T5
- **Context.** Too wide: the block sits directly under "5 Ablation Studies", whose span holds 5.1, 5.2 and 5.3. Its
  input is the largest (7,799 characters, 2,040 tokens).
- **Neighbouring content.** 41% describes 5.2 (Table 6's subject) and 5.3 (Table 7's) (N).
- **What identifies it.** The definitions of its rows (No NSP, LTR & No NSP, + BiLSTM: C, 20%).
- **Findings.** Presented as "The table shows …", though they are the prose's.
- **Values.** None.
- **Retrieval.** Its descriptor outranks Table 6's for a model-size question (R05). For its own derived question (N05)
  it ranks 21 (Split) and 33 (Single), against Raw's 2.

## T6
- **Context.** Wrong (5.3; its own section 5.2 is in T5's input). See §3.
- **About the table.** 32%: the column definitions and two perplexity values.
- **Neighbouring content.** 65% is the NER study and Table 7's result.
- **Errors.** Six rows called five, and a trend derived from the table.
- **Retrieval.** Out of the top 5 for every question when whole.

## T7
- **Context.** Correct. See §3.
- **About the table.** 68%: the row groups (fine-tuning, feature-based) and all six feature-based methods by name,
  three values and the caption's note.
- **The rest.** Method (14%) and prose findings (14%).
- **Retrieval.** Best as a whole unit (2 and 3), still below Raw (1 and 1).

## T8
- **Context.** Correct and narrow (C.2).
- **About the table.** 75%, the highest: the two header groups, the probabilities, MNLI and NER with their
  sub-columns, and the definitions of MASK, SAME and RND (given twice: redundancy).
- **The rest.** Framing 13% and the prose's three findings (P 12%).
- **Values.** None. It hedges the unit of the scores.
- **Retrieval.** Stable at 2–3 in Split and Single for all four questions, where Raw ranks 1, 2, 1, 3.
