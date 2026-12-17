Based on the provided documentation, increasing the number of transformer layers and attention heads leads to a strict improvement in accuracy across various tasks [S1].

The evidence from the ablation studies on BERT model size (Table 6) demonstrates the following:

*   **Number of Layers (#L):** Increasing the number of layers leads to higher accuracy. For example, with a constant hidden size of 768 and 12 attention heads, increasing the layers from 3 to 6 and then to 12 resulted in accuracy gains across tasks such as MNLI-m, MRPC, and SST-2 [S2].
*   **Attention Heads (#A):** Increasing the number of attention heads also improves performance. Comparing two models with 6 layers and a hidden size of 768 shows that increasing the number of attention heads from 3 to 12 improved accuracy on all tested datasets [S2].

Overall, the authors note that scaling to extreme model sizes leads to large improvements even on very small-scale tasks, provided the model has been sufficiently pre-trained [S1].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session iumfbsiz3kwgse0tkhf5u  (follow up: yada ask -s iumfbsiz3kwgse0tkhf5u "...")
