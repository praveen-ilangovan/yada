Based on the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding*), increasing the number of transformer layers and attention heads (along with hidden units) has a strictly positive effect on accuracy across multiple datasets. 

This is detailed in **Section 5.2: Effect of Model Size** and **Table 6**, where the authors explore how scaling model parameters affects fine-tuning task performance [S1, S2].

### Key Findings on Layers and Attention Heads

**1. Larger models strictly improve accuracy:** 
The study found that scaling to larger model sizes leads to continuous improvements in Dev Set accuracy across all evaluated GLUE tasks (MNLI-m, MRPC, SST-2), as well as lowering the language modeling (LM) perplexity [S1]. This improvement holds true even for small-scale tasks like MRPC, which only contains 3,600 labeled training examples.

**2. Impact of increasing layers (#L):**
Increasing the number of transformer blocks significantly boosts performance. For example, keeping the hidden size and attention heads constant at `#H=768` and `#A=12`:
*   **6 Layers:** MNLI-m accuracy is **80.6%** (for #L=3) and **81.9%** (for #L=6).
*   **12 Layers (#BERTBASE):** Accuracy increases to **84.4%**. 
*   **24 Layers (#BERTLARGE):** Accuracy further increases to **85.7%** (when hidden size is also scaled up to 1024 and heads to 16) [S2].

**3. Impact of increasing attention heads (#A) and hidden units (#H):**
Increasing the width of the model (hidden size) and the number of attention heads works synergistically with depth:
*   Increasing heads from **3 to 12** (at `#L=6, #H=768`) raises MNLI-m accuracy from **80.6%** to **81.9%**.
*   Scaling up further to the largest configuration explored (**`#L=24`, `#H=1024`, `#A=16`**) achieves peak performance, yielding an MNLI-m accuracy of **86.6%**, MRPC accuracy of **87.8%**, and SST-2 accuracy of **93.7%** [S2].

### Summary
There is a monotonic relationship between model size (defined by layers, hidden units, and attention heads) and task accuracy: 
*   **BERTBASE** (`L=12`, `H=768`, `A=12`) achieves respectable results (84.4% MNLI-m).
*   **BERTLARGE** (`L=24`, `H=1024`, `A=16`) provides substantial further gains (86.6% MNLI-m), demonstrating that scaling to "extreme model sizes" yields significant improvements provided the model has been sufficiently pre-trained [S1]. 

*(Citations: Table 6 and Section 5.2 in document-001.pdf)*

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session 0i80t8yy1qwzac52ehrxr  (follow up: yada ask -s 0i80t8yy1qwzac52ehrxr "...")
