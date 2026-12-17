In the pre-training of BERT, three different masking strategies are used for the Masked Language Model (MLM) objective to reduce the mismatch between pre-training and fine-tuning (since the `[MASK]` symbol does not appear during fine-tuning) [S11]:

*   **MASK**: The target token is replaced with the `[MASK]` symbol [S1, S13].
*   **SAME**: The target token is kept as is [S1, S13].
*   **RND**: The target token is replaced with another random token [S1, S13].

**Masking Rates**
BERT's default pre-training uses a mixed strategy with the following probabilities: **80% MASK, 10% SAME, and 10% RND** [S1, S14].

**Impact on Fine-tuning vs. Feature-based Approaches**
The choice of masking strategy has different effects depending on how the model is used downstream:

*   **Fine-tuning**: This approach is "surprisingly robust" to different masking strategies [S1, S15].
*   **Feature-based approach**: The mismatch between pre-training and the feature-based approach is more pronounced because the model does not have the opportunity to adjust its representations during a fine-tuning stage [S11]. Consequently:
    *   Using **only the MASK strategy** (100% MASK) was found to be "problematic" when applying the feature-based approach to Named Entity Recognition (NER) [S1, S15].
    *   Using **only the RND strategy** (100% RND) performs "much worse" than the standard 80/10/10 strategy [S1, S15].

Sources
  [S11] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S14] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S15] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session k9g6cpt2nlpbhe1gbh1hd  (follow up: yada ask -s k9g6cpt2nlpbhe1gbh1hd "...")
