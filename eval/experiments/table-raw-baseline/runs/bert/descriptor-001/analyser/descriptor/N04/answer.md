Based on Table 7 in the document, the **embeddings-only** feature-based approach (using BERTBASE) achieved a **Dev F1 of 91.0** on the CoNLL-2003 Named Entity Recognition task [S12]. This is listed under the "Feature-based approach (BERTBASE)" section of the table, where only the word embeddings (i.e., from the first layer without using hidden layers or concatenating multiple layers) were extracted as features.

For reference, here's how the various feature-based approaches compare on Dev F1:

| Feature-based Method | Dev F1 |
|---|---|
| **Embeddings (only)** | **91.0** |
| Second-to-Last Hidden Layer | 95.6 |
| Last Hidden Layer | 94.9 |
| Weighted Sum Last Four Hidden Layers | 95.9 |
| Concat Last Four Hidden Layers | 96.1 |
| Weighted Sum All 12 Layers | 95.5 |

Sources
  [S12] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session pr233mz226yp7y4sjee7q  (follow up: yada ask -s pr233mz226yp7y4sjee7q "...")
