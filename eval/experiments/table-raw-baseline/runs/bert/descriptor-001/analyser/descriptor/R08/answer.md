Based on the analysis of the provided document (the BERT paper), specifically the ablation studies in **Section C.2**, the masking strategy used during pre-training has a fundamentally different impact on fine-tuning versus feature-based approaches:

### 1. Fine-Tuning is Surprisingly Robust
When the model parameters are updated during the downstream task (standard fine-tuning), the specific masking strategy used during pre-training has very little effect on performance. The scores remain consistently high regardless of the mix of masking strategies applied [S1], [S13].

*   **Evidence:** In Table 8, the NER Fine-tune score stays between **94.9 and 95.4** across almost all masking combinations (e.g., 80/10/10, 100% MASK, etc.) [S10].

### 2. Feature-Based Results are Highly Sensitive to Masking
When using the pre-trained model as a frozen feature extractor (specifically by concatenating the last 4 layers without updating weights), the masking strategy becomes critical. The primary culprit is the **pre-training/inference mismatch**:

*   **The `[MASK]` Token Mismatch:** If `100% MASK` is used during pre-training, the model learns representations heavily conditioned on the presence of a `[MASK]` token. Since this token never appears in fine-tuning or feature-based inference stages, it causes a severe distribution shift [S3], [S4].
*   **Amplified Mismatch:** Because feature-based methods do not have the "chance to adjust the representations" during downstream tasks, they cannot adapt to this mismatch, leading to significantly degraded performance (described as "problematic") for tasks like Named Entity Recognition (NER) [S9], [S13].

### 3. The Necessity of Mixed Strategies
To mitigate this mismatch while still maintaining strong predictive capabilities, a mixed masking strategy is required:

*   **Optimal Mix:** BERT employs a mix of **80% MASK**, **10% SAME** (keep token), and **10% RND** (replace with random token) [S1], [S12]. 
*   **Why it works:** The non-masked tokens (`SAME` and `RND`) ensure the model learns robust contextual representations that do not rely exclusively on the `[MASK]` symbol. This allows the frozen features to remain useful even when the downstream task contains no masked inputs [S3], [S4].

### 4. Why Pure Random (RND) Fails
Interestingly, using a strategy of **100% RND** (replacing every target token with random noise) performs much worse than the mixed strategy. While it avoids the `[MASK]` mismatch entirely, pure random replacement fails to teach the model how to reconstruct corrupted context effectively compared to predicting masked tokens [S2], [S13].

### Summary
*   **Fine-Tuning:** Insensitive to the choice of masking strategy; performance remains stable across variants.
*   **Feature-Based:** Highly sensitive to masking. Pure masking strategies cause severe performance drops due to token distribution mismatches, which can be resolved by using a mixed strategy (e.g., 80/10/10) to ensure representations are robust to both masked and unmasked contexts.

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S10] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S12] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session qww8ifny0cabqhehauv8a  (follow up: yada ask -s qww8ifny0cabqhehauv8a "...")
