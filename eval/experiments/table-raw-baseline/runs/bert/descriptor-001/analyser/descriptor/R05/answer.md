Based on the ablation study in the document, **the largest tested model size gave the best MRPC accuracy**. 

Specifically, the configuration with **24 layers, 1024 hidden units, and 16 attention heads** achieved the highest Dev Set MRPC accuracy of **87.8** [S25]. This corresponds to the standard `BERTLARGE` architecture [S7]. 

The document notes a strict positive correlation between model scale and performance, stating that *"larger models lead to a strict accuracy improvement across all four datasets, even for MRPC which only has 3,600 labeled training examples"* [S7]. As the model scaled up from smaller variants (ranging from 3 layers/79.8% accuracy to BERTBASE's 12 layers/768 hidden units/86.7% accuracy) [S25], the largest configuration consistently yielded the peak results.

Sources
  [S25] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9
  [S7] document-001.pdf > 5.2 Effect of Model Size · p.8

Citations: valid

Session h98gu4vca8jnrwbke34io  (follow up: yada ask -s h98gu4vca8jnrwbke34io "...")
