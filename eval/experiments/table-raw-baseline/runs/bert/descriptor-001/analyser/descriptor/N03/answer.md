Based on Table 7 from the BERT paper (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding*), here are the results on CoNLL-2003 NER comparing feature-based approaches (all using BERTBASE) against fine-tuning:

**Fine-tuning approach:**
| System | Dev F1 | Test F1 |
|---|---|---|
| BERTLARGE | 96.6 | 92.8 |
| BERTBASE | 96.4 | 92.4 |

**Feature-based approach (BERTBASE):**
| Combination | Dev F1 | Test F1 |
|---|---|---|
| Embeddings only | 91.0 | — |
| Second-to-Last Hidden | 95.6 | — |
| Last Hidden | 94.9 | — |
| Weighted Sum Last Four Hidden | 95.9 | — |
| **Concat Last Four Hidden** | **96.1** | — |
| Weighted Sum All 12 Layers | 95.5 | — |

The **concatenation of the last four hidden layers** came closest to fine-tuning, achieving a Dev F1 of **96.1**—only **0.3 points behind BERTBASE's 96.4** and **0.5 points behind BERTLARGE's 96.6**.

As the paper notes [S2, S12]: *"The best performing method concatenates the token representations from the top four hidden layers of the pre-trained Transformer, which is only 0.3 F1 behind fine-tuning the entire model."*

[S6–S12]

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9
  [S12] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S6] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S7] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S8] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S9] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S10] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S11] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session 7eu0lrwo8b6mfkwkkw5b3  (follow up: yada ask -s 7eu0lrwo8b6mfkwkkw5b3 "...")
