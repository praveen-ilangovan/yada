Based on the results reported in **Table 2** of the collection (the original BERT paper), here are the Exact Match (EM) and F1 scores for SQuAD v1.1:

| Model | Dev EM | Dev F1 | Test EM | Test F1 |
|---|---|---|---|---|
| **BERTBASE** (Single) | 80.8 | 88.5 | — | — |
| **BERTLARGE** (Single) | 84.1 | 90.9 | — | — |
| **BERTLARGE** (Ensemble) | 85.8 | 91.8 | — | — |
| **BERTLARGE** (Sgl.+TriviaQA) | 84.2 | 91.1 | 85.1 | 91.8 |
| **BERTLARGE** (Ens.+TriviaQA) | 86.2 | 92.2 | 87.4 | 93.2 |

*Note: The BERTBASE and single/ensemble BERTLARGE models without external data were only evaluated on the development set. The top-performing ensemble model with TriviaQA achieved **87.4 EM / 93.2 F1** on the test set, outperforming previous leaderboard entries.* [S2]

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.2 SQuAD v1.1 · p.7

Citations: valid

Session 2jmg1nbqkdf5wt99wn2ll  (follow up: yada ask -s 2jmg1nbqkdf5wt99wn2ll "...")
