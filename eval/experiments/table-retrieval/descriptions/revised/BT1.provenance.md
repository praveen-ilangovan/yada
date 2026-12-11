Sentence 1 (GLUE test results scored by the evaluation server; GLUE as a collection of NLU tasks; BERT paper): caption; context (section 4.1 first paragraph, which expands GLUE and defines it; source line). Kept because it identifies the benchmark the scores belong to.
Sentence 2 (rows are systems, columns tasks plus Average): table.
Sentence 3 (system names; single-model single-task; exclusion of BERT-component entries): table rows; caption.
Sentence 4 (task names; MNLI m/mm pair): table header.
Sentence 5 (metric per task; one decimal place): caption; table value format.
Sentence 6 (training-example row with k suffix; dash under Average, meaning not stated): caption ("The number below each task denotes the number of training examples"); table.
Sentence 7 (Average differs from official GLUE score because WNLI is excluded): caption.

General-knowledge additions:
- SOTA = state of the art: standard ML abbreviation; the context also says "prior state of the art".
- BiLSTM = bidirectional LSTM; ELMo = a contextual embedding model; Attn = attention: standard names of these components.
- MNLI = Multi-Genre Natural Language Inference; m/mm = matched/mismatched: standard GLUE terminology.
- QQP = Quora Question Pairs: standard GLUE task name.
- QNLI = Question Natural Language Inference: standard GLUE task name.
- SST-2 = Stanford Sentiment Treebank, binary sentiment classification: standard GLUE task name and task type.
- CoLA = Corpus of Linguistic Acceptability: standard GLUE task name.
- STS-B = Semantic Textual Similarity Benchmark: standard GLUE task name.
- MRPC = Microsoft Research Paraphrase Corpus: standard GLUE task name.
- RTE = Recognizing Textual Entailment: standard GLUE task name.
- WNLI = Winograd Natural Language Inference: standard GLUE task name.
- "k" = thousands: standard numeric suffix (the caption confirms the row gives numbers of training examples).

Assumptions and uncertainties:
- How the Average column is computed is not stated; only its difference from the official GLUE score is described, as in the caption.
- The dash under Average in the training-size row has no stated meaning; described as such.
- The scale of the scores (e.g. percentages) is not stated; only the number format is described.

Changes from the draft:
- Removed "the mean over the listed tasks" for the Average column; now described as the caption does (decision 6, BT1).
- The dash under Average is now described as having no stated meaning (decision 6).
- "binary sentiment" expanded to "binary sentiment classification" and all expansions re-checked (decision 1).
- "official GLUE evaluation server" changed to "GLUE evaluation server", as in the caption (decision 6, no added qualification).
