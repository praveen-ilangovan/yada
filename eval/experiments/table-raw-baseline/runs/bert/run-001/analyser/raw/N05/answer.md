Based on Table 5 in the BERT paper ([S7]), the accuracy drops for each task when next sentence prediction (NSP) is removed are:

| Task | BERTBASE | No NSP | Drop |
|------|----------|--------|------|
| MNLI-m | 84.4 | 83.9 | 0.5 |
| **QNLI** | **88.4** | **84.9** | **3.5** |
| MRPC | 86.7 | 86.5 | 0.2 |
| SST-2 | 92.7 | 92.6 | 0.1 |
| SQuAD | 88.5 | 87.9 | 0.6 |

**QNLI (Question-Answering Natural Language Inference)** experienced the largest accuracy drop of **3.5 points** when NSP was removed. 

This is consistent with the paper's explanation in [S12] and [S2]: NSP trains the model to understand relationships between two sentences, which directly benefits QA and NLI tasks like QNLI that require determining whether one sentence follows from or relates to another. As noted at [S2], removing NSP "hurts performance significantly on QNLI" — more than any other task in the ablation study.

Sources
  [S7] document-001.pdf > 5 Ablation Studies · p.8
  [S12] document-001.pdf > 5.1 Effect of Pre-training Tasks · p.8
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 3 BERT > 3.1 Pre-training BERT · p.4

Citations: valid

Session 5ywt104v757ehw90dcr3m  (follow up: yada ask -s 5ywt104v757ehw90dcr3m "...")
