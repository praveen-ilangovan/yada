The discrepancy between **80.5** and **82.1** comes down to whether the paper includes or excludes a specific, notoriously noisy benchmark: **WNLI (Winograd NLI)**.

Here is exactly where each number appears and why they differ:

**1. The 80.5 Score (Official GLUE Leaderboard)**
In both the Abstract and Section 4.1, the authors state that BERT-Large achieves an official GLUE score of **80.5** on the benchmark's leaderboard `[S2, S3]`. This is calculated by the GLUE evaluation server and includes results across all tasks in the suite, including WNLI.

**2. The 82.1 Score (Average excluding WNLI)**
In Table 1 (Section 4.1), you will see an "Average" column showing **82.1** for BERT-Large `[S1]`. This is not the official leaderboard score; it is a custom average calculated by the authors across eight tasks (MNLI, QQP, QNLI, SST-2, CoLA, STS-B, MRPC, and RTE).

**Why are they different?**
The footnote in Table 1 explicitly explains the difference: *"The 'Average' column is slightly different than the official GLUE score, since we exclude the problematic WNLI set."* `[S1]` 

WNLI (Winograd NLI) is extremely small (only ~600 training examples) and highly volatile—the model's accuracy can swing significantly based on minor data shuffling or initialization differences. Because of this, the authors consider it an unreliable metric for measuring true language understanding progress. By excluding it, they present a more stable "82.1" average in their table, while acknowledging that the official leaderboard score (80.5) is dragged down by poor WNLI performance.

Sources
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > Abstract · p.1
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6

Citations: valid

Session nr9gi7k85fbl81eamo0xi  (follow up: yada ask -s nr9gi7k85fbl81eamo0xi "...")
