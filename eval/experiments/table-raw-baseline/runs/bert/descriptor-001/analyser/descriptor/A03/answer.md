Based on the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding*), **BERT does not have a specific performance score reported for the WNLI task.** 

The authors explicitly note why this is the case in two places:

1. **Table 1 Footnote ([S4]):** When presenting the GLUE benchmark results, the footnote states that the "Average" column used to evaluate BERT is *"slightly different than the official GLUE score, since we exclude the problematic WNLI set."*
2. **Appendix B.1 ([S20]):** The authors provide a detailed explanation for WNLI: *"The GLUE webpage notes that there are issues with the construction of this dataset, and every trained system that's been submitted to GLUE has performed worse than the 65.1 baseline accuracy of predicting the majority class. We therefore exclude this set to be fair to OpenAI GPT. For our GLUE submission, we always predicted the majority class."*

Because all models failed to learn a meaningful signal from the flawed WNLI dataset (performing worse than simply guessing the most common label 65.1% of the time), the authors' only action was to have their submission predict the majority class rather than report an actual learned accuracy score.

Sources
  [S4] document-001.pdf > 4.1 GLUE · p.6
  [S20] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > B Detailed Experimental Setup > B.1 Detailed Descriptions for the GLUE Benchmark Experiments. · p.15

Citations: valid

Session 0ho143nzqhvekewlvdqml  (follow up: yada ask -s 0ho143nzqhvekewlvdqml "...")
