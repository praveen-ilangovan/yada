Based on the provided documents, the largest model size tested—**BERTLARGE**, configured with **24 layers, a hidden size of 1024, and 16 attention heads (L=24, H=1024, A=16)**—gave the best MRPC accuracy.

In the ablation studies evaluating different model sizes [S1], this configuration achieved a **Dev Set accuracy of 87.8** on MRPC, outperforming all other tested sizes (the next highest was 86.9 with L=12, H=1024, A=16). The authors explicitly note that "larger models lead to a strict accuracy improvement across all four datasets, even for MRPC" [S2]. 

On the GLUE test set, BERTLARGE also achieved the highest score, obtaining an **F1 score of 89.3** compared to BERTBASE's 88.9 [S4]. (Note: The authors report F1 scores for MRPC rather than raw accuracy).

**Sources:**
- Dev Set ablation results: [S1]
- Discussion on model size scaling: [S2]
- GLUE Test set results: [S4]

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6

Citations: valid

Session o635zuuy2wps81uicwher  (follow up: yada ask -s o635zuuy2wps81uicwher "...")
