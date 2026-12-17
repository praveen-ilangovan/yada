The masking strategy used during pre-training significantly affects the results of feature-based approaches, whereas fine-tuning is relatively robust to these variations [S1].

### Pre-training Masking Strategy
To mitigate the mismatch between pre-training and fine-tuning—since the `[MASK]` symbol never appears during the fine-tuning stage—BERT employs a mixed masking strategy for the 15% of tokens chosen for prediction [S2, S3, S4]:
*   **80%** of the time, the token is replaced with the **`[MASK]`** symbol [S1, S4].
*   **10%** of the time, the token is replaced with a **random token (`RND`)** [S1, S4].
*   **10%** of the time, the token is kept **unchanged (`SAME`)** [S1, S4].

### Effect on Results
*   **Fine-tuning:** Results indicate that fine-tuning is "surprisingly robust" to different masking strategies [S1].
*   **Feature-based Approach:** This approach is more sensitive to the masking strategy because the model cannot adjust its representations during the feature extraction phase, which amplifies the mismatch between pre-training and downstream application [S3]. Specifically:
    *   Using **only the `MASK` strategy** is problematic when applying the feature-based approach to tasks like Named Entity Recognition (NER) [S1].
    *   Using **only the `RND` strategy** performs significantly worse than the mixed strategy [S1].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 3 BERT > 3.1 Pre-training BERT · p.4

Citations: valid

Session 14wwoag8274vmx1e7xfhq  (follow up: yada ask -s 14wwoag8274vmx1e7xfhq "...")
