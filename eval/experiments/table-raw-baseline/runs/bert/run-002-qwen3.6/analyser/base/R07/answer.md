Based on the ablation study in the BERT paper (document-001.pdf, Section C.2), the **mixed masking strategy** works best for feature-based NER:

**80% MASK / 10% SAME / 10% RND** achieves a dev set F1 score of **94.9** on CoNLL-2003 NER when using a feature-based approach (concatenating the last 4 layers of BERT as features).

Here's how different strategies compare for feature-based NER:

| Masking Strategy | NER Feature-based Score |
|---|---|
| **80% MASK, 10% SAME, 10% RND** (BERT standard) | **94.9** |
| 80% MASK, 20% SAME, 0% RND | 94.7 |
| 80% MASK, 0% SAME, 20% RND | 94.6 |
| 0% MASK, 20% SAME, 80% RND | 94.6 |
| **100% MASK** (only) | 94.0 |
| 0% MASK, 0% SAME, 100% RND (only) | 94.6 |

### Why the mixed strategy wins:
The mixing of strategies reduces the mismatch between pre-training and fine-tuning stages, since the `[MASK]` symbol never appears during fine-tuning [S7-S9]. 

- **Pure MASK** is problematic for feature-based NER because the model encounters a token it has never seen during inference, creating a distribution shift that the fixed features cannot adapt to [S13].
- **Pure RND** also underperforms relative to the mixed approach, likely because replacing tokens with arbitrary random values provides less meaningful context for the language modeling objective.

The fine-tuning approach is more robust to masking variations, but for feature-based NER—where features are pre-computed and fixed—the choice of masking strategy matters significantly [S9, S13]. The mixed strategy (80/10/10) provides the best balance by keeping most tokens masked (for meaningful prediction tasks), while occasionally revealing them or replacing them with random tokens to simulate the diversity of what appears during downstream use.

**Key sources:** [S6, S7, S9, S10, S13]

Sources
  [S7] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S8] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S10] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session cqte7qxqalebai4waj7ok  (follow up: yada ask -s cqte7qxqalebai4waj7ok "...")
