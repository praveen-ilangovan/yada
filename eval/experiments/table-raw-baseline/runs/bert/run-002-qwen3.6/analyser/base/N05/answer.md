Based on Table 5 in the BERT paper ([S17]), here are the accuracy drops when Next Sentence Prediction (NSP) was removed ("No NSP" vs "BERTBASE"):

| Task | BERTBASE | No NSP | Drop |
|------|----------|--------|------|
| MNLI-m | 84.4 | 83.9 | **0.5** |
| QNLI | 88.4 | 84.9 | **3.5** |
| MRPC | 86.7 | 86.5 | **0.2** |
| SST-2 | 92.7 | 92.6 | **0.1** |
| SQuAD | 88.5 | 87.9 | **0.6** |

**QNLI (Question NLI)** had the largest accuracy drop at **3.5 percentage points** (from 88.4 to 84.9) when NSP was removed.

This significant drop aligns with the paper's explanation that "many important downstream tasks such as Question Answering (QA) and Natural Language Inference (NLI) are based on understanding the relationship between two sentences, which is not directly captured by language modeling" — exactly what NSP trains the model to do [S2].

Sources
  [S17] document-001.pdf > 5 Ablation Studies · p.8
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 3 BERT > 3.1 Pre-training BERT · p.4

Citations: valid

Session fv9ocpssx75r8x261awfn  (follow up: yada ask -s fv9ocpssx75r8x261awfn "...")
