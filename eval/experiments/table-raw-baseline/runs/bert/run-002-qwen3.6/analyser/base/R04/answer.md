Based on **Table 2** in the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding* [D1]), here are the SQuAD v1.1 Exact Match (EM) and F1 scores for both the **Dev** and **Test** sets:

### Top Leaderboard Systems (Test Set)
| System | Test EM | Test F1 |
| :--- | :---: | :---: |
| **Human Performance Reference** | 86.3 | 89.0 |
| #1 Ensemble (nlnet) | 84.5 | 90.5 |
| #2 Ensemble (QANet) | 82.3 | 91.2 |

### BERT Model Results
| System | Dev EM | Dev F1 | Test EM | Test F1 |
| :--- | :---: | :---: | :---: | :---: |
| **BERTBASE (Single)** | 80.8 | 88.5 | — | — |
| **BERTLARGE (Single)** | 84.1 | 90.9 | — | — |
| **BERTLARGE (Ensemble)** | 85.8 | 91.8 | — | — |
| **BERTLARGE (Sgl. + TriviaQA)** | 84.2 | 91.1 | **85.1** | **91.8** |
| **BERTLARGE (Ens. + TriviaQA)** | 86.2 | 92.2 | **87.4** | **93.2** |

*Note: The BERT ensemble score represents the average of 7 different systems trained with varying pre-training checkpoints and fine-tuning seeds [S12]. Models were evaluated on the dev set during training, but only the best-performing model's results (along with TriviaQA augmentation variants) were submitted to the test set.*

Sources
  [S12] document-001.pdf > 4.2 SQuAD v1.1 · p.7

Citations: valid

Session 4qjo0lynpobl27zd4e7f3  (follow up: yada ask -s 4qjo0lynpobl27zd4e7f3 "...")
