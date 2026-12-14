Based on **Table 5** in the document [S7], when next sentence prediction (NSP) was removed ("No NSP" model compared to "BERTBASE"), the task with the largest accuracy drop was **QNLI**:

| Task | BERTBASE Accuracy | No NSP Accuracy | Drop |
|------|-------------------|-----------------|------|
| MNLI-m | 84.4 | 83.9 | -0.5 |
| **QNLI** | **88.4** | **84.9** | **-3.5** |
| MRPC | 86.7 | 86.5 | -0.2 |
| SST-2 | 92.7 | 92.6 | -0.1 |
| SQuAD | 88.5 | 87.9 | -0.6 |

**QNLI** experienced the most significant drop in accuracy (3.5 percentage points), falling from 88.4 to 84.9 when the NSP task was removed. This is consistent with the text's statement that removing NSP "hurts performance significantly on QNLI, MNLI, and SQuAD 1.1" [S12].

Sources
  [S7] document-001.pdf > 5 Ablation Studies · p.8
  [S12] document-001.pdf > 5.1 Effect of Pre-training Tasks · p.8

Citations: valid

Session gwi7rolxkpna9p1ud708y  (follow up: yada ask -s gwi7rolxkpna9p1ud708y "...")
