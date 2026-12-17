The two scores represent different things:

**80.5** is the score on the **official GLUE leaderboard**, as stated in the abstract ([S13]) and Section 4.1 GLUE ([S10]): *"On the official GLUE leaderboard, BERTLARGE obtains a score of 80.5."* This includes all tasks reported on the leaderboard, including WNLI (Winograd NLI).

**82.1** is the **average across 8 specific tasks** computed by the authors in Table 1 ([S8]), shown as the "Average" column for BERTLARGE. The footnote of that table explains why it differs:

> *"The 'Average' column is slightly different than the official GLUE score, since we exclude the problematic WNLI set."*

So:
- **80.5** = Official GLUE leaderboard score (includes WNLI)
- **82.1** = Authors' computed average across MNLI, QQP, QNLI, SST-2, CoLA, STS-B, MRPC, and RTE — *excluding* WNLI

The difference arises because the authors excluded WNLI from their own averaging (deeming it "problematic"), while the official leaderboard score includes it.

Sources
  [S13] document-001.pdf > Abstract · p.1
  [S10] document-001.pdf > 4.1 GLUE · p.6
  [S8] document-001.pdf > 4.1 GLUE · p.6

Citations: valid

Session x2vwx4oz4llho2qm2io7u  (follow up: yada ask -s x2vwx4oz4llho2qm2io7u "...")
