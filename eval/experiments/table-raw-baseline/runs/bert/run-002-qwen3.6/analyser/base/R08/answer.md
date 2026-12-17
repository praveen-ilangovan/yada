Based on the ablation studies in the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding*), the masking strategy used during Masked Language Model (MLM) pre-training has distinct effects on fine-tuning versus feature-based approaches:

**The Masking Strategy Explained**
To reduce the mismatch between pre-training and downstream tasks (since the `[MASK]` token never appears during fine-tuning), BERT uses a mixed masking strategy where 80% of masked tokens are replaced with `[MASK]`, 10% are kept as-is (`SAME`), and 10% are replaced with random tokens (`RND`) [S6]. 

**Impact on Fine-Tuning Results**
Fine-tuning performance is **surprisingly robust** to changes in the masking strategy [S8]. Across different masking combinations (e.g., using only `[MASK]`, only `RND`, or mixed strategies), downstream results on tasks like MNLI and NER vary minimally—typically within a range of ~0.5% [S5]. This is because during fine-tuning, the model adapts its representations to the downstream data, effectively smoothing out discrepancies introduced by the pre-training masking distribution.

**Impact on Feature-Based Results**
In contrast, feature-based approaches are **significantly more sensitive** to the choice of masking strategy [S8]. Because the feature-based method does not fine-tune the encoder—instead using fixed representations (e.g., concatenating the last 4 layers)—the pre-training/fine-tuning mismatch is amplified. Specifically:
*   Using only the `[MASK]` strategy results in a noticeable performance drop for feature-based NER (decreasing from **94.9** to **94.0**) because the model learns representations that heavily depend on the presence of masked tokens, which are absent when features are extracted [S5, S8].
*   Using only the `RND` (random token) strategy also performs much worse overall than BERT's mixed strategy (e.g., MNLI accuracy drops from **84.2** to **83.7**), indicating that a purely bidirectional context with masked tokens is essential for learning strong generalized representations [S5, S8].

**Summary**
While the specific masking ratios can be altered without heavily penalizing a model fine-tuned on downstream tasks, preserving the mixed 80% `[MASK]` / 10% `SAME` / 10% `RND` strategy is critical if the pre-trained features will be used in a feature-based manner. The `SAME` and `RND` tokens act as a smoothing mechanism that prevents the model from overfitting to the `[MASK]` symbol, ensuring its learned representations remain robust when used without task-specific adaptation.

Sources
  [S6] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S8] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S5] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session ord8kxthv30i6v7thgn3v  (follow up: yada ask -s ord8kxthv30i6v7thgn3v "...")
