Based on the BERT paper (*"BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"*), these keywords correspond to **Appendix C.2: "Ablation for Different Masking Procedures"**. 

Here is what the document states regarding your query:

### 1. Definitions of MASK, SAME, and RND
During Masked Language Model (MLM) pre-training, BERT randomly masks 15% of input tokens. To avoid the model simply predicting `[MASK]` or getting stuck in a loop where it only sees its own outputs, it uses a mixed strategy:
* **MASK**: Replace the target token with the special `[MASK]` symbol (e.g., `my dog is hairy → my dog is [MASK]`). **(Default rate: 80%)**
* **SAME**: Keep the target token completely unchanged (e.g., `my dog is hairy → my dog is hairy`). This biases the representation toward the actual observed word. **(Default rate: 10%)**
* **RND**: Replace the target token with a random, unrelated word from the vocabulary (e.g., `my dog is hairy → my dog is apple`). **(Default rate: 10%)**

### 2. Impact on Fine-tuning vs. Feature-based Approaches
The ablation study investigates how varying these masking rates affects downstream performance on the NER task using two different inference methods:

* **Fine-tuning:** The authors found that fine-tuning is **"surprisingly robust to different masking strategies."** Adjusting the rates (e.g., changing from 80/10/10 to 100/0/0) resulted in very stable Dev set scores across all tested combinations.
* **Feature-based Approach:** This approach performs fixed feature extraction without adjusting the pre-trained BERT weights for the downstream task. It is highly sensitive to masking rates because it cannot adapt to the `[MASK]` tokens it encounters during evaluation (since `[MASK]` never appears in real fine-tuning data). 
  * Using **100% MASK** was found to be **"problematic"** for the feature-based approach on NER, as the pre-training/fine-tuning mismatch is amplified when the model cannot adjust its representations.
  * Conversely, using **100% RND** performed significantly worse than BERT's mixed strategy.

### Summary of Findings (Table 8 in D1)
| Masking Strategy | Rationale | Fine-tune Impact | Feature-based Impact |
| :--- | :--- | :--- | :--- |
| **Mixed (80% MASK / 10% SAME / 10% RND)** | Reduces pre-training/fine-tuning mismatch; prevents trivial predictions. | Highly stable & robust to changes. | Suffers if only MASK is used. Best performance when combined with others. |
| **Only MASK (100%)** | Maximizes the [MASK] signal. | Still works well (robust). | Problematic due to distribution shift mismatch. |
| **Only RND (100%)** | Introduces maximal noise/contextual dependency. | Works, but suboptimal. | Performs much worse than the mixed strategy. |

The paper concludes that while fine-tuning can forgive imperfect masking strategies, using a mix of all three (80/10/10) is crucial for stabilizing training and achieving optimal performance across both fine-tuned and feature-based pipelines [S2, S6, S13, S17].

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S6] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S17] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session 0nrdc5kwqj0plnj69t1l3  (follow up: yada ask -s 0nrdc5kwqj0plnj69t1l3 "...")
