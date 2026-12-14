Based on Table 6 in the BERT paper (document-001.pdf), the language model perplexity of the 24-layer BERT model (BERTLARGE, which has L=24 layers, H=1024 hidden size, and A=16 attention heads) is **3.23**.

This value represents the masked LM perplexity on held-out training data [S25]. For comparison, the paper shows that increasing model size consistently reduces perplexity:

- 3 layers, 768 hidden: 5.84
- 6 layers, 768 hidden: 5.24
- 12 layers, 768 hidden (BERTBASE): 3.99
- 12 layers, 1024 hidden: 3.54
- **24 layers, 1024 hidden (BERTLARGE): 3.23** [S25]

Sources
  [S25] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session c6h2tcw1e8hwjsmm19xfv  (follow up: yada ask -s c6h2tcw1e8hwjsmm19xfv "...")
