Based on the **BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding** document, increasing both the number of transformer layers and the number of attention heads leads to strict accuracy improvements across both pre-training objectives (masked language modeling) and downstream fine-tuning tasks.

### 1. Effect of Transformer Layers (`#L`)
The ablation studies demonstrate that depth is a primary driver of performance gains:
*   **Increasing from 3 to 6 layers:** Results in substantial jumps in accuracy. For instance, on the MNLI matched set (MNLI-m), accuracy improved by roughly **2.7 to 4.0 percentage points** just by moving from 3 to 6 layers [S24].
*   **Increasing from 6 to 12 layers:** This yields a further significant improvement (e.g., an additional **+2.5 points** on MNLI-m). The 12-layer model with 768 hidden units and 12 heads (BERTBASE) serves as the standard baseline [S24].
*   **Increasing from 12 to 24 layers:** Scaling the depth all the way to 24 layers (BERTLARGE) continues to push performance higher, achieving a peak of **86.6% on MNLI-m**, **+0.9 points** over the 12-layer variant [S24].

### 2. Effect of Attention Heads (`#A`) and Hidden Size (`#H`)
While layers provide the bulk of the gains, increasing the number of self-attention heads alongside hidden dimensions contributes to further refinement:
*   Comparing models with 6 layers, increasing the number of attention heads helps narrow the gap to deeper architectures (e.g., reaching **81.9% on MNLI-m** at 6 layers when `#A=12`) [S24].
*   Combining increased depth with a higher head count and larger hidden size (scaling to **`#H=1024`** and **`#A=16`**) provides an incremental but consistent boost in accuracy across all tested datasets (MRPC, SST-2, etc.) [S17, S24].

### 3. Summary of Scaling Benefits
The document concludes that scaling to larger model sizes via more layers and heads yields **strict accuracy improvements on very small-scale downstream tasks** (like MRPC with only 3,600 training examples), provided the model is sufficiently pre-trained [S17]. This scaling also reduces the Masked Language Modeling (MLM) perplexity on held-out data from **5.84 to 3.23**, indicating that deeper, wider models capture more expressive representations [S24].

**Sources:**
*   Ablation Study on Model Size: [S16], [S17]
*   Table 6 (Ablation over BERT model size): [S24]

Sources
  [S24] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S17] document-001.pdf > 5.2 Effect of Model Size · p.8
  [S16] document-001.pdf > 5.2 Effect of Model Size · p.8

Citations: valid

Session d61z5p4lxzk9dh3nwhb4v  (follow up: yada ask -s d61z5p4lxzk9dh3nwhb4v "...")
