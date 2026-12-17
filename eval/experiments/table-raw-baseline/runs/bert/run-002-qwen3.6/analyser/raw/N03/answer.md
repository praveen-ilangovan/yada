Based on the ablation studies in the BERT paper ([S2], [S3]), the feature-based layer combination that came closest to full fine-tuning on CoNLL-2003 NER was **concatenating the token representations from the top four hidden layers**.

According to Table 7 and the accompanying text:
* Full **fine-tuning** with BERT-BASE achieved a Dev F1 of **96.4** (Test F1: 92.4) [S2].
* The best **feature-based approach**, which concatenated the last four hidden layers, achieved a Dev F1 of **96.1** — only **0.3 F1 behind full fine-tuning** [S3].

All other feature-based combinations (e.g., using just the last layer at 94.9, second-to-last layer at 95.6, or weighted sums of layers) performed notably worse than this four-layer concatenation approach.

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session r37z7th0vzbkw90ocu2n5  (follow up: yada ask -s r37z7th0vzbkw90ocu2n5 "...")
