The two scores represent **different versions of the GLUE average**, distinguished by whether the WNLI (Winograd NLI) task is included:

**80.5** — This is BERT-Large's score on the **official GLUE leaderboard** at the time of writing, which includes all tasks including WNLI in its official calculation [S13].

**82.1** — This is the average reported in **Table 1 of the paper** (BERTBASE: Pre-training of Deep Bidirectional Transformers for Language Understanding), which explicitly excludes WNLI from the average [S11]. The table caption states: *"The 'Average' column is slightly different than the official GLUE score, since we exclude the problematic WNLI set."*

### Why was WNLI excluded?

The authors gave a clear rationale in Appendix B.1 [S2]:

> "The GLUE webpage notes that there are issues with the construction of this dataset, and every trained system that's been submitted to GLUE has performed worse than the 65.1 baseline accuracy of predicting the majority class."

In other words, WNLI is widely considered broken — even a simple majority-class predictor outperforms all submitted systems. The authors excluded it "to be fair to OpenAI GPT," since they wanted to compare fairly with prior work that also didn't report meaningful results on WNLI.

### Summary

- **82.1** = BERT-Large's average across 8 tasks (excluding WNLI), as reported in the paper's Table 1
- **80.5** = BERT-Large's official score including WNLI, as submitted to the GLUE leaderboard at the time

The ~1.6-point difference comes entirely from the exclusion of WNLI's poor scores from the average.

Sources
  [S13] document-001.pdf > 4.1 GLUE · p.6
  [S11] document-001.pdf > 4.1 GLUE · p.6
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > B Detailed Experimental Setup > B.1 Detailed Descriptions for the GLUE Benchmark Experiments. · p.15

Citations: valid

Session k6gzl2r6ps93kcpzlvu1b  (follow up: yada ask -s k6gzl2r6ps93kcpzlvu1b "...")
