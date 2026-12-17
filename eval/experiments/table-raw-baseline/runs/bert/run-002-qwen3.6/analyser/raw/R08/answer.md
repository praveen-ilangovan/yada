Based on the provided documents (specifically the ablation studies on BERT), the masking strategy used during Masked Language Model (MLM) pre-training has different impacts depending on the downstream approach:

### 1. Impact on Fine-Tuning Results
Fine-tuning is **surprisingly robust** to variations in the masking strategy used during pre-training. 

The paper evaluates three specific masking strategies for target tokens:
*   **MASK:** Replacing the word with a `[MASK]` token (80%).
*   **SAME:** Keeping the target word exactly as it is (10%).
*   **RND:** Replacing the word with a completely random token (10%).

When shifting from the standard mixed strategy to pure variants of these, downstream fine-tuning performance remains relatively stable. For example, on the MNLI dataset, fine-tuning scores only dropped slightly from **84.2** (standard mix) to **83.6** when using a pure RND strategy [S1, S3].

### 2. Impact on Feature-Based Results
In contrast to fine-tuning, feature-based approaches (concatenating the last layers of the model) are **significantly more sensitive** to the pre-training masking strategy:

*   **Pure MASK Strategy:** Using exclusively the `[MASK]` token was problematic for specific tasks. On Named Entity Recognition (NER), relying solely on this strategy caused the feature-based score to drop from **95.4** (standard mix) down to **94.0** [S1, S3].
*   **Pure RND Strategy:** Conversely, using only the random replacement strategy performed "much worse" than the standard mixed approach, as it likely fails to provide the necessary strong signal for the model to learn context-dependent predictions [S1, S3].

The mixed strategy (80% MASK / 10% SAME / 10% RND) provides a balance that mitigates the "Mismatch between Pre-training and Fine-tuning" while ensuring the model learns robust contextual representations suitable for feature-based extraction [S2, S6].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > A Additional Details for BERT > A.2 Pre-training Procedure · p.13

Citations: valid

Session iyegtn15hgipj5l7c578c  (follow up: yada ask -s iyegtn15hgipj5l7c578c "...")
