Based on Table 6 in the document, which shows ablation results over BERT model size, for models with **6 layers (#L=6)** and hidden size **#H=768**:

| #L | #H | #A | MNLI-m (Acc) |
|----|-----|-----|--------------|
| 6  | 768 | 3   | 80.6         |
| 6  | 768 | 12  | 81.9         |

With **6 layers and hidden size 768**, the model with **12 attention heads** gave better MNLI accuracy (**81.9**) compared to the model with **3 attention heads** (80.6). [S22]

Sources
  [S22] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session wp8sgd8talol556pfner8  (follow up: yada ask -s wp8sgd8talol556pfner8 "...")
