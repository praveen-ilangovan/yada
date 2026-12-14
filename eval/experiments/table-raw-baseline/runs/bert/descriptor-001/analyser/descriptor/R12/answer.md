Based on the provided document (the BERT paper), here is how question answering systems compare to human performance according to their experimental results:

### Human Baseline vs. AI Systems on SQuAD v1.1
The Stanford Question Answering Dataset (SQuAD) includes a **human baseline** as a reference point. In Table 2 of the document, human performance is listed with:
- **Exact Match (EM):** 82.3%
- **F1 Score:** 91.2% 

This represents the level at which humans typically answer questions from the SQuAD dataset.

### Comparison with Top AI Systems
At the time of publication (Dec 2018), the top question answering systems compared against this human baseline were:

| System | Dev EM / F1 | Test EM / F1 |
|--------|-------------|--------------|
| **Human Baseline** | - / - | 82.3 / **91.2** |
| #1 Leaderboard Ensemble (MIR-MRC) | - / - | 86.0 / **91.7** |
| #2 Leaderboard Ensemble (QANet) | - / - | 84.5 / **90.5** |

- The top leaderboard ensemble system slightly surpassed human performance on the test set (91.7 F1 vs. 91.2 F1).
- BiDAF+ELMo scored 85.8% EM / 85.8% F1, and R.M. Reader (Ensemble) scored 82.3% EM / 88.5% F1, both below human baseline.

### BERT's Performance on SQuAD v1.1
The proposed BERT model showed the following results:
- **BERT<sub>LARGE</sub> (Single):** 84.1% EM / 90.9% F1 — already very close to human baseline on Dev set [S11].
- **BERT<sub>LARGE</sub> (Ensemble with TriviaQA):** 86.2% EM / **92.2% F1** on Dev, and **87.4% EM / 93.2% F1** on Test — surpassing human performance [S11].

The paper highlights that the single BERT model outperformed the best *ensemble* system at the time [S10]. Furthermore, using data augmentation from the TriviaQA dataset yielded an additional improvement [S13].

### SQuAD v2.0
For the more challenging SQuAD 2.0 (which includes unanswerable questions), human baseline is:
- **Human:** EM = 86.9, F1 = 89.5 on Test set.

Top systems at the time scored around 74–78% F1. BERT<sub>LARGE</sub> achieved 80.0% EM and 83.1% F1, representing a +5.1 F1 improvement over the previous best system but still falling short of human performance [S12].

---

**Summary:**
- On SQuAD v1.1, an ensemble BERT model reached **93.2% F1**, exceeding the human baseline of **91.2%** by about 2 points.
- The top single leaderboard system at the time had already slightly surpassed humans (91.7% F1), and BERT's single model even outperformed that ensemble system.
- On SQuAD v2.0, which is harder due to unanswerable questions, no AI system had reached human levels yet—the best system (BERT) was at 83.1%, while humans were at 89.5%.

Sources
  [S11] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S10] document-001.pdf > 4.2 SQuAD v1.1 · p.6
  [S13] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S12] document-001.pdf > 4.2 SQuAD v1.1 · p.7

Citations: valid

Session ar0giaxfe3iq08mhmvhtf  (follow up: yada ask -s ar0giaxfe3iq08mhmvhtf "...")
