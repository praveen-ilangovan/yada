Based on the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding*), specifically **Table 8: Ablation over different masking strategies** [S2], the masking rates (MASK, SAME, RND) and their corresponding results for the **Fine-tune Feature-based** approach are as follows:

| Masking Rates | | | Dev Set Results (Fine-tune Feature-based) |
| :--- | :--- | :--- | :--- |
| **MASK** | **SAME** | **RND** | **MNLI / NER Fine-tune** |
| 80% | 10% | 10% | 94.9 (95.4) |
| 100% | 0% | 0% | 94.0 (94.9) |
| 80% | 0% | 20% | 94.6 (95.2) |
| 80% | 20% | 0% | 94.7 (95.2) |
| 0% | 20% | 80% | 94.6 (94.8) |
| 0% | 0% | 100% | 94.6 (94.9) |

### Key Findings regarding the Feature-based Approach:
*   **Standard Strategy (80/10/10):** The standard masking strategy (80% MASK, 10% SAME, 10% RND) yields a score of **94.9** on the MNLI dataset [S2].
*   **Using only MASK:** Replacing all target tokens with the `[MASK]` symbol (100% MASK, 0% SAME, 0% RND) results in a slightly lower score of **94.0**, indicating that the "SAME" and "RND" strategies provide a minor benefit to feature-based fine-tuning [S2].
*   **Using only RND:** Interestingly, using *only* the RND strategy (0% MASK, 0% SAME, 100% RND) performs significantly worse on standard fine-tuning but yields a competitive **94.6** score for the feature-based approach [S1]. 
*   **Robustness:** The text notes that while fine-tuning is generally robust to different masking strategies, "using only the MASK strategy was problematic when applying the feature-based approach," specifically highlighted as problematic for NER but also affecting MNLI scores [S1].

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session t6c72vxm39k9plvoda6qy  (follow up: yada ask -s t6c72vxm39k9plvoda6qy "...")
