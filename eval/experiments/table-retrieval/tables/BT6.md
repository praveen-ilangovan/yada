<!-- source: eval/corpus/pdf/files/document-001.pdf (BERT), page 9; licence CC-BY-4.0. Transcribed by hand from the page image; every value checked against the PDF's text layer. Two header levels ("Hyperparams" over #L, #H, #A; "Dev Set Accuracy" over MNLI-m, MRPC, SST-2) are joined into the leaf headers. -->

**Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of attention heads. "LM (ppl)" is the masked LM perplexity of held-out training data.**

| Hyperparams #L | Hyperparams #H | Hyperparams #A | LM (ppl) | Dev Set Accuracy MNLI-m | Dev Set Accuracy MRPC | Dev Set Accuracy SST-2 |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 768 | 12 | 5.84 | 77.9 | 79.8 | 88.4 |
| 6 | 768 | 3 | 5.24 | 80.6 | 82.2 | 90.7 |
| 6 | 768 | 12 | 4.68 | 81.9 | 84.8 | 91.3 |
| 12 | 768 | 12 | 3.99 | 84.4 | 86.7 | 92.9 |
| 12 | 1024 | 16 | 3.54 | 85.7 | 86.9 | 93.3 |
| 24 | 1024 | 16 | 3.23 | 86.6 | 87.8 | 93.7 |
