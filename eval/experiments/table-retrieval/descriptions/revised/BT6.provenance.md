Sentence 1 (ablation over model size; perplexity and accuracy on selected GLUE tasks; BERT paper): caption; context (section 5.2, "Results on selected GLUE tasks are shown in Table 6"); source line.
Sentence 2 (row = configuration; differing layers, hidden units, heads; otherwise same hyperparameters and procedure): table; context (section 5.2 first paragraph). Kept because it defines what varies between rows.
Sentence 3 (#L, #H, #A): caption.
Sentence 4 (LM (ppl) = masked LM perplexity of held-out training data): caption.
Sentence 5 (Dev Set accuracy on MNLI-m, MRPC, SST-2): table header.
Sentence 6 (average over 5 random restarts; one decimal): context ("we report the average Dev Set accuracy from 5 random restarts of fine-tuning"); table value format.

General-knowledge additions:
- GLUE = General Language Understanding Evaluation: standard benchmark name.
- LM = language model: standard abbreviation (the context uses "LM perplexity").
- ppl = perplexity: given in the caption itself; listed for completeness.
- MNLI-m = Multi-Genre Natural Language Inference, matched: standard GLUE terminology.
- MRPC = Microsoft Research Paraphrase Corpus: standard GLUE task name.
- SST-2 = Stanford Sentiment Treebank, binary sentiment classification: standard GLUE task name and task type.

Assumptions and uncertainties:
- The context speaks of "all four datasets", but the table has three accuracy columns; only the three present are described.
- How to read perplexity values (e.g. whether lower is better) is not stated in the table, caption or context, so no reading is given.

Changes from the draft:
- Removed "where lower perplexity means the model predicts the held-out text better" (decision 6: explanation of what a value means, not supported by the table or context).
- Removed "(number of hidden units)" as a gloss on #H, keeping the caption's "hidden size"; "hidden units" now appears only in the context-based sentence about what varies (decision 6).
- Datasets limited to those in the table, as before (decision 7).
- "binary sentiment" expanded to "binary sentiment classification" (decision 1).
