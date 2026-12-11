Sentence 1 (GLUE test results, evaluation server, collection of NLU tasks, BERT paper): caption; context (section 4.1 first paragraph and source line); GLUE expansion from context.
Sentence 2 (rows are systems, columns tasks plus Average): table.
Sentence 3 (system names; single-model single-task; exclusion of BERT-component entries): table rows; caption. Expansion of SOTA, BiLSTM, ELMo, Attn: general knowledge.
Sentence 4 (task names and MNLI m/mm pair): table header; expansions general knowledge.
Sentence 5 (metric per task; one decimal place): caption; table (value format).
Sentence 6 (training-example row, k suffix, dash under Average): caption ("number below each task denotes the number of training examples"); table.
Sentence 7 (Average excludes WNLI): caption; WNLI expansion general knowledge. "mean over the listed tasks" is the standard reading of "Average" (the caption calls it the Average column).

General-knowledge additions:
- SOTA = state of the art: standard ML abbreviation; context also says "prior state of the art".
- BiLSTM = bidirectional LSTM; ELMo = contextual embeddings model; Attn = attention: standard names of these components.
- MNLI = Multi-Genre Natural Language Inference; m/mm = matched/mismatched: standard GLUE terminology.
- QQP = Quora Question Pairs: standard GLUE task name.
- QNLI = Question Natural Language Inference: standard GLUE task name.
- SST-2 = Stanford Sentiment Treebank (binary sentiment): standard GLUE task name.
- CoLA = Corpus of Linguistic Acceptability: standard GLUE task name.
- STS-B = Semantic Textual Similarity Benchmark: standard GLUE task name.
- MRPC = Microsoft Research Paraphrase Corpus: standard GLUE task name.
- RTE = Recognizing Textual Entailment: standard GLUE task name.
- WNLI = Winograd Natural Language Inference: standard GLUE task name.
- "Average" as the mean over the listed tasks: ordinary meaning of the column name.
