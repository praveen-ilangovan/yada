Based on the BERT paper ([D1] document-001.pdf), specifically **Table 6** which shows the ablation over BERT model size [S26], the language model perplexity of the 24-layer BERT (BERTLARGE) is:

**3.23** (masked LM perplexity on held-out training data)

For context, this is the best result shown in Table 6, demonstrating that increasing model size leads to improved perplexity:
- 3 layers: 5.84
- 6 layers (BERTBASE): 3.99
- 12 layers, H=768: 3.54
- 24 layers, H=1024 (BERTLARGE): **3.23** [S26]

Sources
  [S26] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session hsq89a4mpmzfa8dc3nij1  (follow up: yada ask -s hsq89a4mpmzfa8dc3nij1 "...")
