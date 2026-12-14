Based on the documents, **larger BERT model sizes consistently yielded the best performance on MRPC**. Specifically:

* In the main benchmark comparisons, **BERTLARGE** achieved the highest test-set F1 score of **89.3**, outperforming BERTBASE (which scored 88.9) [S1].
* The ablation study tracking "Dev Set Accuracy" confirmed a strict improvement with scale. Moving from the base configuration (6 layers, hidden size 768) to BERTLARGE's core settings (12 layers, hidden size 768) raised accuracy from `84.8` to `86.7`. The study then tested even larger configurations, with the largest ablated model **(24 layers, hidden size 1024, and 16 attention heads)** achieving the highest dev accuracy of **`87.8`** [S2].

The authors explicitly conclude that "larger models lead to a strict accuracy improvement across all four datasets, even for MRPC" [S4]. Therefore, increasing the model size directly correlated with better MRPC accuracy, with the largest variants tested providing the best results.

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8

Citations: valid

Session uysglrkvy3d1rxrscwir5  (follow up: yada ask -s uysglrkvy3d1rxrscwir5 "...")
