Based on Table 2 in the document, single BERT-Large's SQuAD 1.1 dev F1 score:

| Configuration | Dev F1 |
|---|---|
| BERTLARGE (Single) | **90.9** |
| BERTLARGE (Sgl.+TriviaQA) | **91.1** |

TriviaQA fine-tuning added **+0.2 F1** to single BERT-Large's SQuAD 1.1 dev score [S11].

This is confirmed in the text which states: "Without TriviaQA fine-tuning data, we only lose 0.1-0.4 F1" [S10, S13], consistent with the 0.2-point drop seen when comparing the two single BERT-Large results.

Sources
  [S11] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S10] document-001.pdf > 4.2 SQuAD v1.1 · p.6
  [S13] document-001.pdf > 4.2 SQuAD v1.1 · p.7

Citations: valid

Session xsoad9c5ltg5d36kimihz  (follow up: yada ask -s xsoad9c5ltg5d36kimihz "...")
