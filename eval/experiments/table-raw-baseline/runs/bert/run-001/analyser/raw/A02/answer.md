Based on my investigation of the document in the collection, here are the findings regarding GPT-2 results on SQuAD:

## No Direct Information About GPT-2 Results on SQuAD

The document in the collection is **"BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"** (D1), which was published before GPT-2 (February 2019). As such, it does not contain specific results for GPT-2 on SQuAD.

However, the document does report results for **OpenAI GPT** (the original GPT model from January 2018) in a few places:

### OpenAI GPT Results Found in the Document:

1. **GLUE Benchmark** (Table 1, [S5]):
   - Average score: **75.1** across MNLI, QQP, QNLI, SST-2, CoLA, STS-B, MRPC, and RTE

2. **SWAG Dataset** (Table 4, [S8]):
   - Test accuracy: **78.0%**

3. **Ablation Study Comparison** (Table 5, [S6]):
   - The document compares BERTBASE to a model similar to OpenAI GPT ("LTR & No NSP" — left-to-right language model without NSP), which achieved **77.8 F1 on SQuAD** dev set.

### Key Context:
The paper explicitly notes that its primary comparison is with OpenAI GPT (not GPT-2). The ablation study in Section 5.1 ([S6]) shows the "LTR & No NSP" model (trained like OpenAI GPT) achieved **77.8 F1** on SQuAD, compared to BERTBASE's **88.5 F1**.

### Conclusion:
This document does not contain results for **GPT-2** specifically on SQuAD. The results available are for the original **OpenAI GPT** model, which is a different architecture (unidirectional left-to-right Transformer without bidirectional masking). If you need GPT-2 specific results on SQuAD, those would need to be found in other documents or sources that cover GPT-2's evaluation.

Sources
  [S5] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S8] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.3 SQuAD v2.0 · p.7
  [S6] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies · p.8

Citations: valid

Session b8ylo006poivc1netj1vy  (follow up: yada ask -s b8ylo006poivc1netj1vy "...")
