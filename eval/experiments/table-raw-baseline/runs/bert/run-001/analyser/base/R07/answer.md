Based on the BERT paper's ablation study in section C.2 (Ablation for Different Masking Procedures), here is what works best for feature-based NER:

## Best Strategy: The Mixed Approach (80% MASK, 10% SAME, 10% RND)

The paper evaluates three masking strategies during MLM pre-training:
- **MASK**: Replace the target token with `[MASK]` symbol
- **SAME**: Keep the target token as is
- **RND**: Replace the target token with another random token

### Results for feature-based NER (Table 8, p.16):

| Strategy | Dev Accuracy |
|----------|-------------|
| **80% MASK + 10% SAME + 10% RND** (BERT's standard) | **94.9** |
| 100% MASK only | 94.0 |
| 80% MASK + 20% RND | 94.6 |
| 80% MASK + 20% SAME | 94.7 |
| 0% MASK + 20% SAME + 80% RND | 94.6 |

### Why the mixed strategy wins:

The paper notes that **fine-tuning is "surprisingly robust"** to different masking strategies because during fine-tuning, tokens can adapt to see the `[MASK]` symbol. However, for **feature-based approaches**, using only MASK was **"problematic"** [S13]. 

The reason is a pre-training vs. inference mismatch: *"the [MASK] symbol never appears during the fine-tuning stage"* [S9]. In feature-based NER, fixed features are extracted from pre-trained BERT and no further adjustment happens, so this mismatch is **"amplified"** [S2]. The mixed strategy reduces this problem by occasionally keeping tokens visible (SAME) or replacing them randomly (RND), giving the model more robust representations.

**Bottom line**: For feature-based NER, the mixed masking strategy (80/10/10) outperforms any single-strategy approach because it better aligns pre-training with inference conditions.

Sources
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session e4d57buxv6q67r88svyt8  (follow up: yada ask -s e4d57buxv6q67r88svyt8 "...")
