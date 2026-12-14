Based on Table 6 in the document (page 9), for models with **6 layers**:

| #L | #H (hidden size) | #A (attention heads) | MNLI-m Accuracy |
|----|------------------|----------------------|-----------------|
| 6  | 768              | 3                    | 80.6            |
| 6  | 768              | 12                   | **81.9**        |

With 6 layers, the configuration with **hidden size 768 and 12 attention heads** gave the better MNLI accuracy (**81.9**) compared to hidden size 768 with only 3 attention heads (80.6). [S11]

Sources
  [S11] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session 97h4zqz84jk2uf0niiojx  (follow up: yada ask -s 97h4zqz84jk2uf0niiojx "...")
