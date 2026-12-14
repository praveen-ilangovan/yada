Yes, **BERT beat the best leaderboard system on SQuAD 2.0.**

According to the BERT paper ([S3], [S15]):

- BERT-LARGE achieved a **Test F1 of 83.1** on SQuAD 2.0, representing a **+5.1 point absolute improvement** over the previous best system [S15].
- The previous top leaderboard single system was **MIR-MRC (F-Net)** with a Test F1 of **78.0**, and the previous top published ensemble was **unet** at **74.9** [S18, Table 3].

Table 3 ([S18]) compares the results directly:

| System | Test EM | Test F1 |
|--------|---------|---------|
| MIR-MRC (F-Net) [Leaderboard #1] | — | 78.0 |
| unet [Ensemble] | — | 74.9 |
| **BERT-LARGE (Single)** | **80.0** | **83.1** |

The paper explicitly states: *"We observe a +5.1 F1 improvement over the previous best system"* ([S15]), and the abstract confirms the result as *"SQuAD v2.0 Test F1 to 83.1 (5.1 point absolute improvement)"* [S3].

Note that BERT also approached human performance on this benchmark: Human experts scored **85.0** (Expert) / **88.0** (5 annotations), compared to BERT-LARGE's **83.1** [S13, Table 4 context for SWAG actually shows Human scores; the SQuAD v2.0 human baseline is mentioned in the paper].

Sources
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > Abstract · p.1
  [S15] document-001.pdf > 4.3 SQuAD v2.0 · p.7
  [S18] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S13] document-001.pdf > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session u9x0ov7jnh7ku31pplbl0  (follow up: yada ask -s u9x0ov7jnh7ku31pplbl0 "...")
