The masking strategy used during pre-training affects fine-tuning and feature-based results in the following ways:

*   **Fine-tuning results:** Fine-tuning is "surprisingly robust" to different masking strategies [S1].
*   **Feature-based results:** The feature-based approach is more sensitive to the masking strategy because the model does not have the opportunity to adjust its representations during a fine-tuning stage [S4]. Specifically, using only the `[MASK]` strategy was found to be "problematic" when applying the feature-based approach to Named Entity Recognition (NER) [S1].
*   **Comparison of strategies:** While the mixed strategy (80% `[MASK]`, 10% same token, and 10% random token) is used to reduce the mismatch between pre-training and fine-tuning, using only the random token (`RND`) strategy performs significantly worse than the mixed strategy [S1, S5].

According to the ablation study results for MNLI and NER (Table 8), the mixed strategy (80% MASK, 10% SAME, 10% RND) achieves high performance across both fine-tuning and feature-based approaches, whereas a strategy using 100% `[MASK]` results in a drop in the NER feature-based score (94.0 compared to 94.9 for the mixed strategy) [S2].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S5] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 3 BERT > 3.1 Pre-training BERT · p.4
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session hw01dql03oj3yvsw57e5y  (follow up: yada ask -s hw01dql03oj3yvsw57e5y "...")
