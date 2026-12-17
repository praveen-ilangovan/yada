Based on Table 2 of the provided document, the EM (Exact Match) and F1 scores for the SQuAD v1.1 dataset across different BERT configurations are as follows:

| System | Dev EM | Dev F1 | Test EM | Test F1 |
| :--- | :---: | :---: | :---: | :---: |
| **$\text{BERT}_{\text{BASE}}$ (Single)** | 80.8 | 88.5 | - | - |
| **$\text{BERT}_{\text{LARGE}}$ (Single)** | 84.1 | 90.9 | - | - |
| **$\text{BERT}_{\text{LARGE}}$ (Ensemble)** | 85.8 | 91.8 | - | - |
| **$\text{BERT}_{\text{LARGE}}$ (Single + TriviaQA)** | 84.2 | 91.1 | 85.1 | 91.8 |
| **$\text{BERT}_{\text{LARGE}}$ (Ensemble + TriviaQA)** | **86.2** | **92.2** | **87.4** | **93.2** |

[S9]

The best performing system ($\text{BERT}_{\text{LARGE}}$ Ensemble + TriviaQA) achieved a **Test F1 score of 93.2** [S3, S9].

Sources
  [S9] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > Abstract · p.1

Citations: valid

Session 6mfqz4xxmml8w2wa3nu6w  (follow up: yada ask -s 6mfqz4xxmml8w2wa3nu6w "...")
