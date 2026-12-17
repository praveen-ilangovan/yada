Based on the provided document (the original BERT paper), the **masked LM perplexity of the 24-layer BERT** is **3.23**.

This value comes from **Table 6: Ablation over BERT model size** (Section 5.2), which reports the average masked language modeling perplexity on held-out training data for different model architectures. The row corresponding to the largest model configuration—24 layers, hidden size of 1024, and 16 attention heads (known as **BERTLARGE**—shows an LM perplexity of **3.23** `[S1]`.

As noted in the paper, increasing the number of layers (from 2 to 24) consistently lowered the perplexity, reflecting the model's improved language modeling capability as it scales `[S3]`.

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size · p.8

Citations: valid

Session jz3ddxsi8dv7rvcbvw3wp  (follow up: yada ask -s jz3ddxsi8dv7rvcbvw3wp "...")
