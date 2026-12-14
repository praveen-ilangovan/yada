Based on **document-001.pdf** ("BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"), BERT classifies sentences with an accuracy of **93.5%** using the `BERTBASE` model and **94.9%** using the `BERTLARGE` model.

These results were achieved on the **SST-2** (Stanford Sentiment Treebank), which is described as a binary single-sentence classification task consisting of sentences extracted from movie reviews [S12, S16]. 

Key details regarding this accuracy include:
*   **Context:** The performance was recorded as part of the GLUE benchmark evaluation [S19, S23].
*   **Comparison:** Both BERT variants outperformed previous state-of-the-art systems by a substantial margin. For instance, the prior best system on SST-2 (BiLSTM+ELMo+Attn) achieved an accuracy of 90.4%, which BERT improved upon by more than 3% [S21].
*   **Methodology:** The classification is performed by taking the final hidden state of the special `[CLS]` token and passing it through a task-specific output layer (a single feed-forward network) before fine-tuning all parameters end-to-end [S20, S24].

Sources
  [S12] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > B Detailed Experimental Setup > B.1 Detailed Descriptions for the GLUE Benchmark Experiments. · p.14
  [S16] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies · p.8
  [S19] document-001.pdf > 4.1 GLUE · p.5
  [S23] document-001.pdf > 4.1 GLUE · p.6
  [S21] document-001.pdf > 4.1 GLUE · p.6
  [S20] document-001.pdf > 4.1 GLUE · p.5
  [S24] document-001.pdf > 4.1 GLUE · p.6

Citations: valid

Session xkgh2h2f72bl7cdsa4wlj  (follow up: yada ask -s xkgh2h2f72bl7cdsa4wlj "...")
