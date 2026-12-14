Based on the provided BERT paper [D1], BERT's score on the WNLI task was **65.1%** (accuracy). 

The authors explicitly state in Section B.1 (Detailed Descriptions for the GLUE Benchmark Experiments) that they did not report a fine-tuned model score for this task:

> "WNLI Winograd NLI is a small natural language inference dataset (Levesque et al., 2011). The GLUE webpage notes that there are issues with the construction of this dataset, and every trained system that's been submitted to GLUE has performed worse than the **65.1 baseline accuracy of predicting the majority class**. We therefore exclude this set to be fair to OpenAI GPT. For our GLUE submission, we always predicted the majority class." [S4]

Therefore, rather than training or fine-tuning a separate classifier for WNLI, the authors simply submitted predictions matching the 65.1% majority-class baseline for that specific task in their GLUE benchmark results.

Sources
  [S4] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > B Detailed Experimental Setup > B.1 Detailed Descriptions for the GLUE Benchmark Experiments. · p.15

Citations: valid

Session jtf5yxypv8cwh4p3zmyso  (follow up: yada ask -s jtf5yxypv8cwh4p3zmyso "...")
