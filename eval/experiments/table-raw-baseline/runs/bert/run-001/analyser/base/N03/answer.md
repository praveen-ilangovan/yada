Based on Table 7 in section 5.3 of document-001.pdf (the BERT pre-training paper), the feature-based layer combination that came closest to fine-tuning on CoNLL-2003 NER was:

**Concatenating the last four hidden layers.**

The results from Table 7 ([S14]) show:

| Feature-based approach | Dev F1 |
|------------------------|--------|
| Fine-tuning (BERTBASE) | **96.4** |
| Concat Last Four Hidden | **96.1** |
| Weighted Sum All 12 Layers | 95.5 |
| Weighted Sum Last Four Hidden | 95.9 |
| Last Hidden | 94.9 |
| Second-to-Last Hidden | 95.6 |
| Embeddings | 91.0 |

As stated in section 5.3 ([S17]): *"The best performing method concatenates the token representations from the top four hidden layers of the pre-trained Transformer, which is only 0.3 F1 behind fine-tuning the entire model."*

Sources
  [S14] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S17] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session 3d0cv5f0v1qt6btfpqsg8  (follow up: yada ask -s 3d0cv5f0v1qt6btfpqsg8 "...")
