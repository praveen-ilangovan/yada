Based on Table 7 in section 5.3 of document-001.pdf [S23], the feature-based layer combination that came closest to fine-tuning on CoNLL-2003 NER was **"Concat Last Four Hidden"** (concatenating token representations from the top four hidden layers of BERTBASE).

Here is the full comparison from the table:

| Approach | Dev F1 | Test F1 |
|----------|--------|---------|
| **Fine-tuning approach** |||
| BERTLARGE | 96.6 | 92.8 |
| BERTBASE | **96.4** | **92.4** |
| **Feature-based approach (BERTBASE)** |||
| Embeddings | 91.0 | - |
| Second-to-Last Hidden | 95.6 | - |
| Last Hidden | 94.9 | - |
| Weighted Sum Last Four Hidden | 95.9 | - |
| **Concat Last Four Hidden** | **96.1** | - |
| Weighted Sum All 12 Layers | 95.5 | - |

The "Concat Last Four Hidden" combination achieved a Dev F1 of **96.1**, which is only **0.3 behind** the fine-tuning approach (BERTBASE at 96.4) [S26]. This demonstrates that BERT's pre-trained representations, even without fine-tuning the entire model parameters, are highly effective for downstream NER tasks when the right layer combination is chosen.

Sources
  [S23] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S26] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session d66agnshn32165a771nix  (follow up: yada ask -s d66agnshn32165a771nix "...")
