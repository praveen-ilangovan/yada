For feature-based Named Entity Recognition (NER), the best-performing masking strategy is the mixed strategy used by BERT [S1]. 

This mixed strategy replaces target tokens during pre-training with the following probabilities:
*   **80%** are replaced with the **[MASK]** symbol [S1].
*   **10%** are replaced with a **random token (RND)** [S1].
*   **10%** are kept as the **same token (SAME)** [S1].

The document notes that while fine-tuning is relatively robust to different masking strategies, the feature-based approach is more sensitive; specifically, using only the MASK strategy is "problematic" and using only the RND strategy performs "much worse" than the mixed strategy [S1].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session is1i4yxriwf2nb8czxlk5  (follow up: yada ask -s is1i4yxriwf2nb8czxlk5 "...")
