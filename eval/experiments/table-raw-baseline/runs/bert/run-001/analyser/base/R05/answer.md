Based on Table 6 in the document [S11], the **BERTLARGE** model (L=24 layers, H=1024 hidden units, A=16 attention heads, 340M parameters) gave the best MRPC accuracy of **87.8**.

The table shows a progression of model sizes and their corresponding MRPC accuracy:

| Model | #L | #H | #A | MRPC Accuracy |
|-------|----|-----|-----|---------------|
| - | 3 | 768 | 12 | 79.8 |
| - | 6 | 768 | 3 | 82.2 |
| - | 6 | 768 | 12 | 84.8 |
| BERTBASE | 12 | 768 | 12 | 86.7 |
| - | 12 | 1024 | 16 | 86.9 |
| **BERTLARGE** | **24** | **1024** | **16** | **87.8** |

As the document states in Section 5.2, "larger models lead to a strict accuracy improvement across all four datasets, even for MRPC which only has 3,600 labeled training examples" [S24]. The largest model tested (BERTLARGE) achieved the highest score of 87.8 on MRPC dev set accuracy.

Sources
  [S11] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S24] document-001.pdf > 5.2 Effect of Model Size · p.8

Citations: valid

Session giph0y1guduu7wocj3gzd  (follow up: yada ask -s giph0y1guduu7wocj3gzd "...")
