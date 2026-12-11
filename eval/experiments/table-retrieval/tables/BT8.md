<!-- source: eval/corpus/pdf/files/document-001.pdf (BERT), page 16 (appendix C.2); licence CC-BY-4.0. Transcribed by hand from the page image; every value checked against the PDF's text layer. Header levels ("Masking Rates" over MASK, SAME, RND; "Dev Set Results" over MNLI Fine-tune and NER Fine-tune, NER Feature-based) are joined into the leaf headers; small capitals written in capitals. The caption is below the table in the PDF. -->

**Table 8: Ablation over different masking strategies.**

| Masking Rates MASK | Masking Rates SAME | Masking Rates RND | Dev Set Results MNLI Fine-tune | Dev Set Results NER Fine-tune | Dev Set Results NER Feature-based |
| --- | --- | --- | --- | --- | --- |
| 80% | 10% | 10% | 84.2 | 95.4 | 94.9 |
| 100% | 0% | 0% | 84.3 | 94.9 | 94.0 |
| 80% | 0% | 20% | 84.1 | 95.2 | 94.6 |
| 80% | 20% | 0% | 84.4 | 95.2 | 94.7 |
| 0% | 20% | 80% | 83.7 | 94.8 | 94.6 |
| 0% | 0% | 100% | 83.6 | 94.9 | 94.6 |
