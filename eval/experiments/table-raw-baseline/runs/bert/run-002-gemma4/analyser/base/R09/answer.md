Based on the provided document, increasing the number of transformer layers and attention heads generally leads to a strict improvement in accuracy across the tasks tested [S3]. 

Specific evidence from the ablation study (Table 6) shows the following:

*   **Effect of Transformer Layers (#L):** Increasing the number of layers while keeping other hyperparameters constant leads to higher accuracy. For example, with a hidden size of 768 and 12 attention heads, accuracy on the MNLI-m task improved from **77.9%** (3 layers) to **81.9%** (6 layers) and further to **84.4%** (12 layers) [S8]. Similar upward trends were observed for the MRPC and SST-2 datasets [S8].
*   **Effect of Attention Heads (#A):** Increasing the number of attention heads also improves performance. When comparing models with 6 layers and a hidden size of 768, increasing the number of attention heads from **3 to 12** resulted in accuracy gains across all reported tasks:
    *   **MNLI-m:** 80.6% $\rightarrow$ 81.9% [S8]
    *   **MRPC:** 82.2% $\rightarrow$ 84.8% [S8]
    *   **SST-2:** 90.7% $\rightarrow$ 91.3% [S8]

Overall, the authors conclude that scaling to larger model sizes—including more layers and attention heads—results in significant improvements even on very small-scale tasks, provided the model has been sufficiently pre-trained [S3, S4].

Sources
  [S3] document-001.pdf > 5.2 Effect of Model Size · p.8
  [S8] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S4] document-001.pdf > 5.2 Effect of Model Size · p.8

Citations: valid

Session sddh9m97mb3d6gf51yda2  (follow up: yada ask -s sddh9m97mb3d6gf51yda2 "...")
