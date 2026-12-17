Based on the results in the document, the feature-based layer combination that came closest to fine-tuning on the CoNLL-2003 NER task was **concatenating the token representations from the last four hidden layers** of BERT (specifically BERTBASE).

From Table 7 [S9]:
| Approach | Dev F1 |
|---|---|
| Fine-tuning approach (BERTBASE) | **96.4** |
| Feature-based — Concat Last Four Hidden | **96.1** |

This combination achieved a Dev F1 of 96.1, which is only **0.3 F1 behind fine-tuning the entire model**. The text explicitly notes this result in Section 5.3 [S12]: *"The best performing method concatenates the token representations from the top four hidden layers of the pre-trained Transformer, which is only 0.3 F1 behind fine-tuning the entire model."*

For context, other feature-based combinations tested on CoNLL-2003 NER included:
- Embeddings only: 91.0
- Last Hidden layer only: 94.9
- Second-to-Last Hidden layer only: 95.6
- Weighted Sum Last Four Hidden: 95.9
- Weighted Sum All 12 Layers: 95.5

Thus, the "Concat Last Four Hidden" feature-based approach significantly outperformed all other single-layer or weighted-sum combinations and came closest to the full fine-tuning baseline.

Sources
  [S9] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S12] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session 4bmnagmglhq971dl16xx6  (follow up: yada ask -s 4bmnagmglhq971dl16xx6 "...")
