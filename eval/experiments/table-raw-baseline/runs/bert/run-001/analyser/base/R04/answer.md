Based on Table 2 in document-001.pdf (the BERT paper), here are the **SQuAD v1.1 dev and test EM/F1 scores** for BERT:

### Dev Set Results
| System | EM | F1 |
|--------|------|------|
| BERTBASE (Single) | 80.8 | 88.5 |
| BERTLARGE (Single) | 84.1 | 90.9 |
| BERTLARGE (Ensemble) | 85.8 | 91.8 |
| BERTLARGE (Sgl.+TriviaQA) | 84.2 | 91.1 |
| **BERTLARGE (Ens.+TriviaQA)** | **86.2** | **92.2** |

### Test Set Results
| System | EM | F1 |
|--------|------|------|
| BERTLARGE (Sgl.+TriviaQA) | 85.1 | 91.8 |
| **BERTLARGE (Ens.+TriviaQA)** | **87.4** | **93.2** |

### Comparison to Prior Best
The paper also reports the prior top leaderboard ensemble score on the test set as **86.0 EM / 91.7 F1** [S29], and states that BERT achieved a **+1.5 point absolute improvement in Test F1** (to 93.2) [S4].

### References
- Table with scores: [S29]
- Abstract stating 93.2 Test F1: [S4]

Sources
  [S29] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S4] document-001.pdf > Abstract · p.1

Citations: valid

Session qjn5z5qm9fvgl0290ugg6  (follow up: yada ask -s qjn5z5qm9fvgl0290ugg6 "...")
