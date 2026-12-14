Based on the BERT paper's ablation study for different masking procedures (Section C.2), the terms you mentioned refer to the probabilistic strategies used during Masked Language Model (MLM) pre-training and how they impact model evaluation:

### **The Masking Strategies & Rates**
BERT replaces a token with one of three possible outcomes during pre-training, governed by specific probabilities:
*   **MASK (typically 80%):** The target token is replaced with the special `[MASK]` symbol.
*   **SAME (typically 10%):** The target token is kept exactly as it is. 
*   **RND (typically 10%):** The target token is replaced with a random word from the vocabulary.

### **Fine-tune vs. Feature-based Findings**
The study evaluates how changing these masking rates affects two different downstream evaluation methods:

1.  **Fine-tuning:** Surprisingly, fine-tuning performance is **robust** across almost all tested masking strategies and rate distributions.
2.  **Feature-based:** This approach (where features are extracted from the last 4 layers of BERT without weight updates) is **highly sensitive** to the pre-training setup:
    *   **100% MASK:** Using only the `MASK` strategy results in poor performance for the feature-based task. Because the `[MASK]` symbol never appears in the actual fine-tuning input data, a severe "input mismatch" occurs.
    *   **Including SAME:** The 80/10/10 distribution was chosen specifically to include the `SAME` component. This biases the representation toward the actual observed words and mitigates the mismatch between pre-training and fine-tuning stages for feature-based models.
    *   **100% RND:** Using only the `RND` strategy also performs significantly worse than the mixed 80/10/10 strategy.

**Citations:** [S1, S2, S3, S4]

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session usp1ww2gdimklv69dkn2b  (follow up: yada ask -s usp1ww2gdimklv69dkn2b "...")
