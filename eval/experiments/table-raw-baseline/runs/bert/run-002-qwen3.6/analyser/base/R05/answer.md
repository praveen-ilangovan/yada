Based on the provided document, the largest BERT model configuration tested achieved the best MRPC accuracy. Specifically:

* **Model Size:** The configuration with **24 layers, 1024 hidden units, and 16 attention heads** (referred to in the paper as **BERTLARGE**, containing 340M parameters)
* **Accuracy:** It achieved a Dev Set accuracy of **87.8%** on MRPC [S17].

The authors note in Section 5.2 that increasing the model size led to a "strict accuracy improvement" across all evaluated datasets, highlighting that this scaling benefit holds even for small downstream tasks like MRPC which only contains 3,600 labeled training examples [S2, S7]. For comparison, the standard BERTBASE model (12 layers, 768 hidden units) scored 86.7% on the same task [S17].

**Source:** Table 6 and Section 5.2 "Effect of Model Size" [S17]

Sources
  [S17] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8
  [S7] document-001.pdf > 5.2 Effect of Model Size · p.8

Citations: valid

Session 3pg0i3aw4d8gl6pwc0m42  (follow up: yada ask -s 3pg0i3aw4d8gl6pwc0m42 "...")
