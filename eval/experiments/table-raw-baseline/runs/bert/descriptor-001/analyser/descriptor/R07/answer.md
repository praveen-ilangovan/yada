Based on the ablation study in the BERT paper (Table 8, Section C.2), **the mixed masking strategy (80% MASK, 10% SAME, 10% RND)** works best for feature-based NER.

Here are the specific results from the dev set:

| Masking Strategy | MASK | SAME | RND | Feature-based NER |
|---|---|---|---|---|
| **Mixed (BERT default)** | 80% | 10% | 10% | **94.9** ✓ |
| Only MASK | 100% | 0% | 0% | 94.0 |
| MASK + RND | 80% | 0% | 20% | 94.6 |
| MASK + SAME | 80% | 20% | 0% | 94.7 |
| SAME + RND | 0% | 20% | 80% | 94.6 |
| Only RND | 0% | 0% | 100% | 94.6 |

**Why this matters for feature-based NER:**

The feature-based approach (concatenating the last 4 layers of BERT as features) is particularly sensitive to masking strategy mismatches between pre-training and downstream tasks. Since the `[MASK]` token **never appears during fine-tuning**, using 100% MASK creates a distributional mismatch—the model sees masked tokens during pre-training but unmasked tokens during task execution, and it cannot adapt its representations since weights are frozen [S2, S3, S13]. This is why the feature-based approach drops to **94.9** (the mixed strategy) vs. **94.0** (all-MASK) on NER.

The inclusion of SAME and RND tokens helps reduce this mismatch by simulating the unmasked/unmodified tokens that will appear during downstream tasks [S7, S9].

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S7] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session oybmid65qjp5bviudm9fd  (follow up: yada ask -s oybmid65qjp5bviudm9fd "...")
