Based on the ablation studies presented in the provided document *BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding* [D1], the masking strategy used during pre-training has distinct effects on fine-tuning versus feature-based performance:

### 1. Impact on Fine-Tuning Results
Fine-tuned models are **surprisingly robust** to different masking strategies. Because fine-tuning allows the model's representations to adjust specifically to the downstream task, it can easily compensate for discrepancies introduced during pre-training. 
*   **Evidence:** The dev set results vary minimally across strategies. For example, on the NER task, fine-tuned scores remain consistent between **94.8 and 95.4** regardless of whether the masking is 100% `[MASK]`, 100% random (`RND`), or the mixed strategy [S12].

### 2. Impact on Feature-Based Results
Feature-based approaches (which concatenate the final layers without further adjustment) are **highly sensitive** to the masking strategy. Since the model does not have the opportunity to adjust its representations during inference, any mismatch between pre-training and the actual input distribution is amplified [S11].
*   **The `[MASK]` Token Problem:** Using only the `MASK` strategy (replacing 100% of targeted tokens with the `[MASK]` symbol) is explicitly noted as problematic for feature-based methods. Because the `[MASK]` token does not appear during inference, it creates a distribution shift that hurts performance; for instance, NER feature-based scores drop from **94.9 to 94.0** in this scenario [S15].

### 3. Why the Mixed Strategy is Optimal
To mitigate these mismatches while maintaining language understanding, the standard strategy uses a mixed approach where 15% of tokens are targeted: 
*   **80% `MASK`:** Replaced with `[MASK]` to learn bidirectional context [S6].
*   **10% `RND`:** Replaced with a random word. This forces the model to maintain a distributional contextual representation for every token, as it cannot predict which words will be replaced [S6]. Relying solely on `RND` performs significantly worse than the mixed strategy [S15].
*   **10% `SAME`:** Left unchanged. This helps bias the representation toward the actual observed word, further reducing the pre-training/fine-tuning mismatch [S9].

In summary, while fine-tuned models can tolerate almost any masking scheme, feature-based results suffer when the pre-training signals do not accurately reflect the tokens present during deployment, necessitating the mixed strategy to preserve contextual fidelity.

Sources
  [S12] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S11] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S15] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > A Additional Details for BERT > A.1 Illustration of the Pre-training Tasks · p.12
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session c5ivykloz0wq8blmg0h7n  (follow up: yada ask -s c5ivykloz0wq8blmg0h7n "...")
