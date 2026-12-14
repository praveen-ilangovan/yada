Based on the BERT paper (document-001.pdf), here are the SQuAD v1.1 scores reported in **Table 2** [S9]:

## BERT Results on SQuAD v1.1

| System | Dev EM | Dev F1 | Test EM | Test F1 |
|--------|--------|--------|---------|---------|
| **BERT-LARGE (Single)** | 84.1 | 90.9 | — | — |
| **BERT-LARGE (Sgl.+TriviaQA)** | 84.2 | 91.1 | 85.1 | 91.8 |
| **BERT-LARGE (Ensemble)** | 85.8 | 91.8 | — | — |
| **BERT-LARGE (Ens.+TriviaQA)** | 86.2 | 92.2 | 87.4 | **93.2** |

The key findings from the abstract [S3] highlight:

- **Test F1 of 93.2** with BERT-LARGE ensemble + TriviaQA fine-tuning (1.5 point absolute improvement)
- The best single system achieved **85.1 EM and 91.8 F1 on the test set** [S9]

### Reference Scores for Context
- **Human performance**: Dev EM 86.3, Dev F1 89.0, Test EM 86.9, Test F1 89.5
- Top prior leaderboard system (Dec 2018) had Test F1 around 91.7 [S9]

The full Table 2 [S9] is on page 7 of the document. The scores show that BERT-LARGE ensemble with TriviaQA pre-training fine-tuning achieved state-of-the-art results, surpassing human performance on the test set for the first time (Test F1: 87.4 EM, 93.2 F1 vs. Human: 86.9 EM, 89.5 F1).

Sources
  [S9] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > Abstract · p.1

Citations: valid

Session mttmjs05g5w0avkcq13nq  (follow up: yada ask -s mttmjs05g5w0avkcq13nq "...")
