Based on Table 5 in the BERT paper ([S7]), here are the accuracy results comparing BERTBASE (with NSP) vs No NSP:

| Task | BERTBASE | No NSP | Drop |
|------|----------|--------|------|
| MNLI-m | 84.4 | 83.9 | 0.5 |
| **QNLI** | **88.4** | **84.9** | **3.5** |
| MRPC | 86.7 | 86.5 | 0.2 |
| SST-2 | 92.7 | 92.6 | 0.1 |
| SQuAD (F1) | 88.5 | 87.9 | 0.6 |

**QNLI** experienced the largest accuracy drop when next sentence prediction was removed, falling from **88.4 to 84.9** — a decrease of **3.5 points**.

This aligns with the paper's observation in [S12] that "removing NSP hurts performance significantly on QNLI, MNLI, and SQuAD 1.1." The large impact on QNLI makes intuitive sense because QNLI (Question-answering NLI) is a sentence-pair task that benefits directly from the inter-sentence understanding capabilities that NSP trains.

**Answer: QNLI** [S7]

Sources
  [S7] document-001.pdf > 5 Ablation Studies · p.8
  [S12] document-001.pdf > 5.1 Effect of Pre-training Tasks · p.8

Citations: valid

Session d9x8b4s6gga4qy0lp3lil  (follow up: yada ask -s d9x8b4s6gga4qy0lp3lil "...")
