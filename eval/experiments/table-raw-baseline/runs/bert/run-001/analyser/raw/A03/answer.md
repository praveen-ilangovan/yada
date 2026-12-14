Based on the BERT paper ([D1]), **BERT's actual performance on the WNLI task is not reported**. Here's why:

**The authors excluded WNLI from their GLUE submission.** In section B.1, they explain that WNLI (Winograd NLI) is a small natural language inference dataset with documented construction issues [S14]. According to the GLUE webpage, every trained system submitted to GLUE has performed worse than the **65.1% baseline accuracy** of simply predicting the majority class [S14].

To be fair in comparison with OpenAI GPT (whose submission also excluded WNLI), the BERT authors wrote:
> "We therefore exclude this set to be fair to OpenAI GPT. For our GLUE submission, we always predicted the majority class." [S14]

The caption for Table 1 further clarifies:
> "The 'Average' column is slightly different than the official GLUE score, since we exclude the problematic WNLI set." [S2]

**In practice, this means BERT received approximately 65.1% accuracy on WNLI** (by design—always predicting the majority class), rather than a genuine evaluated score from their trained model.

Sources
  [S14] document-001.pdf > B.1 Detailed Descriptions for the GLUE Benchmark Experiments. · p.15
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6

Citations: valid

Session gqq8lhg7w3t5p3bsdgo3k  (follow up: yada ask -s gqq8lhg7w3t5p3bsdgo3k "...")
