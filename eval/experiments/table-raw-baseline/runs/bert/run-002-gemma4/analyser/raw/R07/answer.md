For feature-based Named Entity Recognition (NER), the best masking strategy is the mixed strategy used by BERT, which consists of the following probabilities during MLM pre-training:
*   **80%**: The target token is replaced with the `[MASK]` symbol.
*   **10%**: The target token is kept as is (`SAME`).
*   **10%**: The target token is replaced with another random token (`RND`) [S1, S2].

According to the ablation study in Table 8, this mixed strategy achieved the highest result for the feature-based approach to NER (94.9), compared to strategies using only `[MASK]` (94.0) or only `RND` (94.6) [S1]. The authors note that while fine-tuning is robust to different masking strategies, using only the `[MASK]` strategy was "problematic" for the feature-based approach, and using only the `RND` strategy performed significantly worse than the mixed strategy [S2].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session xpru9151z2ouddhydkpc1  (follow up: yada ask -s xpru9151z2ouddhydkpc1 "...")
