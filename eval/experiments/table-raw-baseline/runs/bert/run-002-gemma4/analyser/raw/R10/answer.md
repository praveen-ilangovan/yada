Based on the ablation study provided in the documents, the terms refer to the following masking strategies and their effects during the pre-training of BERT:

### Masking Strategies and Rates
The "masking rates" refer to the probabilities with which target tokens are handled during the Masked Language Model (MLM) pre-training [S8]. There are three strategies [S7]:
*   **MASK**: The target token is replaced by the `[MASK]` symbol.
*   **SAME**: The target token is kept as it is.
*   **RND**: The target token is replaced by another random token.

The default BERT strategy uses a mix of these rates: **80% MASK, 10% SAME, and 10% RND** [S8].

### Impact on Fine-tuning vs. Feature-based Approaches
The purpose of using a mixed strategy (instead of only `[MASK]`) is to reduce the mismatch between pre-training and fine-tuning, as the `[MASK]` symbol never appears during the fine-tuning stage [S3, S5].

The ablation results (Table 8) show the following [S6, S9]:
*   **Fine-tuning**: This approach is "surprisingly robust" to different masking strategies across both MNLI and NER tasks.
*   **Feature-based approach**: This approach is more sensitive to the masking strategy because the model does not have the opportunity to adjust its representations during a fine-tuning phase [S5]. Specifically, using **only the MASK strategy** (100% MASK, 0% SAME, 0% RND) was found to be problematic for the feature-based approach to NER [S9].
*   **RND strategy**: Using only the RND strategy (0% MASK, 0% SAME, 100% RND) performed significantly worse than the default mixed BERT strategy [S9].

Sources
  [S8] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S7] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S5] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session qohvwrsca3pgcchlo3f4w  (follow up: yada ask -s qohvwrsca3pgcchlo3f4w "...")
