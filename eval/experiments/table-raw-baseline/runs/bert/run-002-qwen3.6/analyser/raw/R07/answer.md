Based on the BERT paper's ablation study on different masking strategies, here is what works best for feature-based NER:

## Best Strategy: Mixed Masking (80/10/10)

The mixed strategy used by standard BERT pre-training — **80% MASK, 10% SAME, 10% RND** — performs best for feature-based NER, achieving **94.9 on the NER dev set**.

### Results from Table 8:

| Strategy | Feature-based NER Score |
|----------|------------------------|
| Mixed (80/10/10) | **94.9** ✓ |
| Only SAME (0/100/0) | 94.6 |
| Only RND (0/20/80) | 94.6 |
| Only MASK (100/0/0) | **94.0** ✗ |

### Why this matters for feature-based NER:

The paper explains that with a **feature-based approach**, the mismatch between pre-training and downstream tasks is amplified because the model cannot adjust its representations during fine-tuning — it only uses fixed features [S13]. 

- **Only MASK strategy** was "problematic" for feature-based NER [S13] because the `[MASK]` symbol never appears during inference, creating a distribution shift the fixed features cannot adapt to.
- **Only RND strategy** also performs worse than the mixed approach [S13].
- Fine-tuning is more robust to different masking strategies because it can learn to handle the mismatch, but feature-based approaches lack this ability [S10, S13].

### Conclusion:

For feature-based NER (where pre-computed features are extracted and fed into a separate classifier), the **mixed masking strategy** is superior. It reduces the pre-training/inference distribution shift by occasionally keeping tokens visible (SAME) and occasionally replacing them with random tokens (RND), rather than always using the special `[MASK]` symbol that never appears during actual inference.

Sources
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S10] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session t0xs2qxbosyf6h98qpqh7  (follow up: yada ask -s t0xs2qxbosyf6h98qpqh7 "...")
