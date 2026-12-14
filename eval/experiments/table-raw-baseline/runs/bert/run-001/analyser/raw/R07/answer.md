Based on the ablation study in the document, **the mixed masking strategy (80% MASK, 10% SAME, 10% RND) works best for feature-based NER**.

## Key Findings

The three masking strategies evaluated are:
- **MASK**: Replace token with `[MASK]` symbol
- **SAME**: Keep the token as-is  
- **RND**: Replace with a random token

## Results for Feature-Based NER (Table 8)

| Masking Strategy | Feature-Based NER Score |
|-----------------|------------------------|
| **80% MASK / 10% SAME / 10% RND** | **94.9** ✓ Best |
| 80% / 20% / 0% | 94.7 |
| 80% / 0% / 20% | 94.6 |
| 0% / 20% / 80% | 94.6 |
| 0% / 0% / 100% (all RND) | 94.6 |
| **100% MASK** (pure MASK) | **94.0** ✗ Worst |

## Why the Mixed Strategy Works Best

The mixed strategy is effective because it reduces the **pre-training/fine-tuning mismatch**: during fine-tuning, `[MASK]` tokens never appear, so using only the MASK strategy creates a distribution gap that hurts feature-based NER performance [S10]. Pure RND also performs worse than the mixed approach [S10].

The mixed strategy (BERT's default) provides the best balance: the 80% masking ensures sufficient learning objectives while the 10%/10% SAME/RND components help bridge the pre-training/fine-tuning gap, especially critical for feature-based approaches that cannot adjust representations during fine-tuning [S6].

Sources
  [S10] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session so6jrmwo8cujilphfwva2  (follow up: yada ask -s so6jrmwo8cujilphfwva2 "...")
