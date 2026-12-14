Based on **Table 6** in the document (S4), which reports ablation results over BERT model sizes, here are the two configurations with **6 layers**:

| Layers (#L) | Hidden Size (#H) | Attention Heads (#A) | MNLI-m Accuracy |
|-------------|------------------|---------------------|-----------------|
| 6           | 768              | 3                   | 80.6            |
| 6           | 768              | 12                  | 81.9            |

With 6 layers, **hidden size 768 with 12 attention heads** gave the better MNLI accuracy at **81.9**, compared to hidden size 768 with 3 attention heads at **80.6**.

Sources
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session k3a5huoxfkjmkr92nol3o  (follow up: yada ask -s k3a5huoxfkjmkr92nol3o "...")
