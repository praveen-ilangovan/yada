Based on the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding*), the effect of scaling transformer layers, hidden size, and attention heads on accuracy is a subject of extensive analysis in **Section 5.2 (Effect of Model Size)**. 

The primary finding is that **scaling model size leads to strict, continual accuracy improvements across all evaluated downstream tasks**, provided the model is sufficiently pre-trained `[S20, S21]`. 

Here is the detailed breakdown of how these parameters affect accuracy:

### 1. Effect of Increasing Transformer Layers
Increasing the number of layers (`#L`) directly improves task accuracy, even when the hidden size and attention heads are held constant:
*   **3 to 6 layers:** Accuracy jumps significantly (e.g., MNLI-m from 77.9% to 80.6%, SST-2 from 88.4% to 90.7%).
*   **6 to 12 layers:** Performance continues to climb (MNLI-m increases from 81.9% to 84.4%; SST-2 from 91.3% to 92.9%) `[S2, S26]`.
*   **Scaling depth broadly:** Moving from `L=12` to `L=24` (while also scaling hidden size/heads) yields further gains (MNLI-m: 85.7% → 86.6%) `[S26]`.

### 2. Effect of Increasing Hidden Size and Attention Heads
The document ablates the simultaneous increase of hidden units (`#H`) and attention heads (`#A`). Moving from `(H=768, A=12)` to `(H=1024, A=16)` on a 12-layer model results in consistent accuracy gains across all datasets:
*   **MNLI-m:** Improves from **81.9%** to **85.7%**.
*   **MRPC:** Improves from **84.8%** to **86.9%**.
*   **SST-2:** Improves from **91.3%** to **93.3%** `[S2, S26]`.

### 3. Key Insights & Conclusions
*   **Consistency Across Tasks:** The improvements are "strict" and observed across all four datasets tested (MNLI, QNLI, MRPC, SST-2), as well as in language modeling perplexity `[S1, S21]`.
*   **Small-Scale Task Benefits:** Crucially, the authors note that this scaling helps even on very small-scale tasks like MRPC (which only has 3,600 labeled training examples). This suggests that larger, more expressive pre-trained representations transfer effectively to low-resource downstream tasks `[S21]`.
*   **Language Modeling Correlation:** The accuracy gains on downstream tasks align with a drop in masked language modeling perplexity (`LM ppl`), confirming that deeper/larger models learn fundamentally stronger linguistic representations `[S26]`.

In summary, the document demonstrates a clear monotonic relationship: adding more layers and increasing attention head capacity systematically boosts fine-tuning accuracy.

Sources
  [S20] document-001.pdf > 5.2 Effect of Model Size · p.8
  [S21] document-001.pdf > 5.2 Effect of Model Size · p.8
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9
  [S26] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8

Citations: valid

Session b3lmzrrpgxxb3ttfm0y76  (follow up: yada ask -s b3lmzrrpgxxb3ttfm0y76 "...")
