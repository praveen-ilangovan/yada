Based on my investigation of the collection, I can report the following:

**The collection contains only one document:** `document-001.pdf`, which is the BERT paper ("BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"). This was published in late 2018 — before GPT-2 was released in February 2019. Therefore, **the collection does not contain specific GPT-2 results on SQuAD**.

However, the document does discuss **OpenAI GPT (essentially GPT-1)** and its performance compared to BERT:

### OpenAI GPT Results Mentioned in the Document

**GLUE Benchmark (Table 1, Section 4.1):**
| Task | Score |
|------|-------|
| MNLI-m | 82.1 |
| QQP (F1) | 70.3 |
| QNLI | 87.4 |
| SST-2 | 91.3 |
| CoLA | 45.4 |
| STS-B | 80.0 |
| MRPC (F1) | 82.3 |
| RTE | 56.0 |
| **Average** | **75.1** |

**SQuAD Comparison (Table 5, Section 5.1 - Ablation Studies):**
The paper includes a direct ablation comparing an LTR model (described as "directly comparable to OpenAI GPT") to BERTBASE:

| Model | SQuAD F1 |
|-------|----------|
| **BERTBASE** | **88.5** |
| LTR & No NSP (comparable to GPT) | **77.8** |
| LTR & No NSP + BiLSTM | 84.9 |

The document notes that the left-to-right model performed significantly worse on SQuAD because "it is intuitively clear that a LTR model will perform poorly at token predictions, since the token-level hidden states have no right-side context" [S26].

**GPT Training Details (Section A.4):**
- Trained on BooksCorpus only (800M words) vs. BERT's 3.3B words
- Batch size of 32,000 words per step vs. BERT's 128,000 words
- Single learning rate of 5e⁻⁵ for all fine-tuning tasks

**Conclusion:** The collection does not contain GPT-2 results on SQuAD because the document predates GPT-2's release. The closest available comparison is OpenAI GPT (GPT-1), which the paper uses as a benchmark to demonstrate the advantage of bidirectional pre-training in BERT.

Sources
  [S26] document-001.pdf > 5.1 Effect of Pre-training Tasks · p.8

Citations: valid

Session 2w7118l6g1j6mbx15buk1  (follow up: yada ask -s 2w7118l6g1j6mbx15buk1 "...")
