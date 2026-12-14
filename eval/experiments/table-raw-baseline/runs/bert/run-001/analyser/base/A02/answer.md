Based on my investigation of the documents in the collection, **there are no specific GPT-2 results on SQuAD** contained here.

The collection holds only one document — *BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding* [D1] — which focuses on BERT's performance rather than GPT-2's.

What the document does mention regarding related models:

**OpenAI GPT (GPT-1, not GPT-2)** is referenced as a point of comparison for SQuAD and other tasks:

- The left-to-right model ("LTR & No NSP") is described as "directly comparable to OpenAI GPT, but using our larger training dataset, our input representation, and our fine-tuning scheme" [S2].
- For GLUE (a different benchmark), BERTLARGE scores 80.5 on the official leaderboard compared to OpenAI GPT's 72.8 [S8].

**BERT's SQuAD results** are provided in detail:
- **SQuAD v1.1 Test F1: 93.2** (a 1.5 point absolute improvement over prior state-of-the-art) [S4, S3]
- **SQuAD v2.0 Test F1: 83.1** (a 5.1 point absolute improvement) [S4]

The document explains that SQuAD v1.1 involves predicting answer text spans from Wikipedia passages given questions — a standard reading comprehension task [S3]. SQuAD v2.0 extends this by allowing cases where no answer exists in the passage [S1].

**In summary:** This collection does not contain GPT-2's results on SQuAD. The only prior work mentioned is OpenAI's GPT (GPT-1), which served as a baseline comparison for BERT's design. If you need GPT-2-specific SQuAD scores, they are not present in this document.

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.1 Effect of Pre-training Tasks · p.8
  [S8] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > Abstract · p.1
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.2 SQuAD v1.1 · p.6
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session qkza8sq8rgcsy48s6yosf  (follow up: yada ask -s qkza8sq8rgcsy48s6yosf "...")
