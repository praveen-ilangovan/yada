Based on the results reported in **Table 2** of the source document ([S11]), here are the Exact Match (EM) and F1 scores for the SQuAD v1.1 dev and test sets:

| System | Dev EM | Dev F1 | Test EM | Test F1 |
| :--- | :---: | :---: | :---: | :---: |
| **Human Performance** | 86.3 | 89.0 | 86.9 | 89.5 |
| R.M. Reader (Ensemble) | 81.2 | 87.9 | 82.3 | 88.5 |
| **Ours BERTBASE (Single)** | 80.8 | 88.5 | — | — |
| **Ours BERTLARGE (Single)** | 84.1 | 90.9 | — | — |
| **Ours BERTLARGE (Ensemble)** | 85.8 | 91.8 | — | — |
| **Ours BERTLARGE (Sgl.+TriviaQA)** | 84.2 | 91.1 | 85.1 | 91.8 |
| **Ours BERTLARGE (Ens.+TriviaQA)** | **86.2** | **92.2** | **87.4** | **93.2** |

*(Note: "Ens." refers to the 7-system ensemble, and "TriviaQA" indicates pre-fine-tuning on the TriviaQA dataset before SQuAD fine-tuning. Scores marked with `—` were not reported for those splits in this table.)*

Sources
  [S11] document-001.pdf > 4.2 SQuAD v1.1 · p.7

Citations: valid

Session nmdonkot53mwv6ckx77cc  (follow up: yada ask -s nmdonkot53mwv6ckx77cc "...")
