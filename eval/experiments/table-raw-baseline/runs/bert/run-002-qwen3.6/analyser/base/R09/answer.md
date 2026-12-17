Based on the ablation studies presented in **document-001.pdf** (specifically section **5.2 Effect of Model Size**), increasing the number of transformer layers and attention heads consistently leads to improvements in fine-tuning task accuracy across all evaluated datasets (MNLI, MRPC, SST-2, and SQuAD).

The specific effects are detailed in **Table 6** **[S21]**:

*   **Effect of Increasing Layers:** When keeping hidden units and attention heads constant (at 768 and 12 respectively), increasing the number of layers strictly improves accuracy. For example, scaling from 3 to 6 to 12 layers improved the MNLI-m Dev accuracy from **77.9% to 81.9%**, and the SST-2 Dev accuracy from **88.4% to 92.9%** **[S21]**.
*   **Effect of Increasing Attention Heads:** Increasing the number of attention heads improves performance when the model depth is held constant. Raising the head count from **3 to 12** (with 6 layers and a hidden size of 768) increased MNLI-m Dev accuracy from **80.6% to 81.9%** **[S21]**.
*   **Overall Scaling:** The study demonstrates that larger models—combining more layers, larger hidden sizes, and more attention heads—yield the best results. The largest model tested (**BERTLARGE** with 24 layers, 1024 hidden units, and 16 heads) achieved the highest accuracies (e.g., **86.6%** on MNLI-m and **93.7%** on SST-2) compared to smaller baselines like BERTBASE **[S21]**.

As stated in the document, "larger models lead to a strict accuracy improvement across all four datasets," highlighting that scaling these architectural components is directly beneficial for downstream task performance, even on tasks with relatively small amounts of labeled data **[S7]**.

Sources
  [S21] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S7] document-001.pdf > 5.2 Effect of Model Size · p.8

Citations: valid

Session q3yt4mw5y3k2f5zmdrfz1  (follow up: yada ask -s q3yt4mw5y3k2f5zmdrfz1 "...")
