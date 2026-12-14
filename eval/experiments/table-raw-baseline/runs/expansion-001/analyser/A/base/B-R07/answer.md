Based on the BERT paper (document-001.pdf), I can provide a clear answer about masking strategies for feature-based NER.

## Best Masking Strategy for Feature-Based NER

The **mixed masking strategy** (BERT's default: 80% MASK, 10% SAME, 10% RND) works best for feature-based NER, achieving an F1 score of **94.9** on the CoNLL-2003 NER task [S10].

### Detailed Comparison (Feature-based NER Results)

| Masking Strategy | NER Feature-based Score |
|------------------|------------------------|
| 80% MASK, 10% SAME, 10% RND **(BERT default)** | **94.9** ✅ Best |
| 80% MASK, 20% SAME | 94.7 |
| 80% MASK, 20% RND | 94.6 |
| 20% SAME, 80% RND | 94.6 |
| 100% RND | 94.6 |
| **100% MASK** | **94.0** ❌ Worst |

### Key Findings

1. **Using only the MASK strategy (100% MASK) is problematic for feature-based NER**, dropping to 94.0 F1 [S13]. This happens because during feature-based extraction, the model receives real tokens (not masked ones) but was trained with heavy masking—creating a distribution mismatch that the feature-based approach cannot correct since the representations are fixed and not fine-tuned [S9, S13].

2. **Using only the RND strategy also performs worse** than the mixed strategy [S13]. Replacing tokens with random ones 100% of the time degrades the quality of learned representations for NER tasks.

3. **Fine-tuning is surprisingly robust** to different masking strategies, but feature-based approaches are more sensitive because they cannot adjust their representations to compensate for pre-training/fine-tuning mismatch [S9, S13].

### Why the Mixed Strategy Works Best

The mixed strategy (80% MASK, 10% SAME, 10% RND) reduces the pre-training/fine-tuning mismatch by:
- **MASK (80%)**: Teaches contextual understanding by having the model predict masked tokens
- **SAME (10%)**: Keeps some tokens visible, helping bridge the gap to downstream tasks where no [MASK] symbol appears
- **RND (10%)**: Adds noise for robustness

The 10% SAME masking is especially important for feature-based NER, as it allows the model to see original tokens during pre-training, making its fixed representations more compatible with unmasked inputs in downstream tasks [S6, S9].

Sources
  [S10] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S9] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session dkwjxc8dacw5pxtwcnbq3  (follow up: yada ask -s dkwjxc8dacw5pxtwcnbq3 "...")
