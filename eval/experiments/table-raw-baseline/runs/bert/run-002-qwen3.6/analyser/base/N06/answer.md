I found the answer directly within the BERT paper itself. The two scores come from **different sources**:

---

### 82.1 — Table 1's internal average
In Table 1 (section [S14]), the authors report their own computed average across GLUE tasks:

| System | Average |
|--------|---------|
| OpenAI GPT | 75.1 |
| BERTBASE | 79.6 |
| **BERTLARGE** | **82.1** |

### 80.5 — Official GLUE leaderboard score
In the body text (section [S16]), the authors state:

> *"On the official GLUE leaderboard, BERTLARGE obtains a score of **80.5**, compared to OpenAI GPT, which obtains 72.8 as of the date of writing."*

---

### Why the difference?
The footnote in Table 1 explains it directly:

> *"The 'Average' column is slightly different than the official GLUE score, since we exclude the problematic WNLI set."*

WNLI (Winograd NLI) was known to have construction issues — every system performed worse than the majority-class baseline of 65.1. By **excluding WNLI** from their own computation, the authors' average (82.1) is higher than what the official GLUE leaderboard reported (80.5), which included WNLI.

Citations: unverifiable
  - the answer cites no FEU or block keys (S#)

Session ihzfzs9o66c3nfg65jxg7  (follow up: yada ask -s ihzfzs9o66c3nfg65jxg7 "...")
