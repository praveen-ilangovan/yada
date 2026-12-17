Based on Table 5 in the BERT paper [S7], comparing BERTBASE to "No NSP" (trained without the next sentence prediction task), the accuracy drops for each task are:

| Task | BERTBASE | No NSP | Drop |
|------|----------|--------|------|
| MNLI-m | 84.4 | 83.9 | 0.5 |
| **QNLI** | **88.4** | **84.9** | **3.5** |
| MRPC | 86.7 | 86.5 | 0.2 |
| SST-2 | 92.7 | 92.6 | 0.1 |
| SQuAD | 88.5 | 87.9 | 0.6 |

**QNLI** had the largest accuracy drop of **3.5 points** (from 88.4 to 84.9) when next sentence prediction was removed [S7]. 

The paper explicitly highlights this, stating that "removing NSP hurts performance significantly on QNLI, MNLI, and SQuAD 1.1" [S12], with QNLI suffering the most substantial degradation. This makes sense because QNLI (Question-answering NLI) directly requires understanding sentence relationships—precisely what the NSP task was designed to train the model for.

Sources
  [S7] document-001.pdf > 5 Ablation Studies · p.8
  [S12] document-001.pdf > 5.1 Effect of Pre-training Tasks · p.8

Citations: valid

Session nxbissl86ywyggy2wy8fq  (follow up: yada ask -s nxbissl86ywyggy2wy8fq "...")
