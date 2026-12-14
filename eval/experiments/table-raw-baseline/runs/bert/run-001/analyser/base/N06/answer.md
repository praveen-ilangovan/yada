I've found the answer. The discrepancy between **80.5** and **82.1** for BERT-Large's GLUE score comes down to whether the **WNLI** dataset is included in the calculation:

## The Two Scores Explained

**80.5 — Official GLUE Leaderboard Score**  
In Section 4.1 (page 6), the paper states:  
> "On the official GLUE leaderboard, BERTLARGE obtains a score of **80.5**, compared to OpenAI GPT, which obtains 72.8 as of the date of writing."

This is the score reported by the actual GLUE evaluation server (https://gluebenchmark.com/leaderboard), which includes WNLI in its average calculation.

**82.1 — Authors' Own "Average" (Excluding WNLI)**  
In Table 1 (page 6, [S11]), the authors report BERTLARGE with an **Average of 82.1**. This value excludes WNLI for a critical reason:

From Section B.1 (WNLI description):
> "The GLUE webpage notes that there are issues with the construction of this dataset, and every trained system that's been submitted to GLUE has performed worse than the 65.1 baseline accuracy of predicting the majority class. We therefore exclude this set to be fair to OpenAI GPT."

The table footnote confirms:
> "The 'Average' column is slightly different than the official GLUE score, since we exclude the problematic WNLI set."

## Why This Matters

WNLI (Winograd NLI) was known to have construction issues. Every system performed *worse* than predicting the majority class (65.1 accuracy), meaning the dataset was effectively punishing models rather than measuring genuine understanding. The authors chose to report an average **without** WNLI (82.1) because including it would distort the comparison, while also acknowledging the official leaderboard score that includes WNLI (80.5).

Sources
  [S11] document-001.pdf > 4.1 GLUE · p.6

Citations: valid

Session eo16yi26s90fql99cljp1  (follow up: yada ask -s eo16yi26s90fql99cljp1 "...")
