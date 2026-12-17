Based on the **BERT paper** (Section C.2 "Ablation for Different Masking Procedures" and Table 8), here is the breakdown of the masking strategies ("MASK SAME RND"), their standard rates, and their impact on fine-tuning versus feature-based approaches:

### 1. Definition of Strategies
During pre-training (Masked Language Model), different masking procedures were tested to replace tokens for prediction:
*   **MASK**: The target token is replaced with the `[MASK]` symbol.
*   **SAME**: The target token is kept as is.
*   **RND**: The target token is replaced with another random token from the vocabulary.

### 2. Masking Rates and Results
The standard BERT configuration uses rates of **80% MASK, 10% SAME, and 10% RND**. Table 8 compares how different combinations of these strategies (and their rates) affect performance on downstream tasks (MNLI, NER fine-tuning, and Feature-based models).

| Masking Rates (MASK / SAME / RND) | MNLI (Dev) | NER Fine-tune | Feature-based |
| :--- | :--- | :--- | :--- |
| **80% / 10% / 10%** (Standard) | **84.2** | **95.4** | **94.9** |
| 100% / 0% / 0% | 84.3 | 94.9 | 94.0 |
| 80% / 0% / 20% | 84.1 | 95.2 | 94.6 |
| 80% / 20% / 0% | 84.4 | 95.2 | 94.7 |
| 0% / 20% / 80% | 83.7 | 94.8 | 94.6 |
| 0% / 0% / 100% | 83.6 | 94.9 | 94.6 |

### 3. Key Findings on Fine-tuning vs. Feature-Based
*   **Robustness of Fine-tuning:** The paper notes that fine-tuning is "surprisingly robust" to different masking strategies across the board, with only minor score variations depending on the rates used.
*   **Feature-based approach limitation:** While mostly consistent, the **feature-based approach** showed a notable drop when using the standard MLM mask exclusively (`100% MASK`). In this specific configuration (last column of Table 8), the feature-based score dropped to **94.0**, which the authors describe as problematic compared to the standard mix or pure random masking. This highlights that mixing masking strategies helps the model learn better contextual features than forcing it to predict a masked token every time.

[Sources: [S1], [S2]]

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session 0k3fii1o1ud00hz6zy2of  (follow up: yada ask -s 0k3fii1o1ud00hz6zy2of "...")
