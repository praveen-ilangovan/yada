In the provided document *BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding* ([D1]), the author explicitly compares several state-of-the-art question answering and reading comprehension systems against human performance baselines across multiple datasets.

These comparisons reveal different stages of system maturity relative to human capability:

**1. Surpassing Human Performance on Standard QA (SQuAD v1.1)**
On the Stanford Question Answering Dataset (v1.1), which consists of questions with a clear short answer present in the text, systems eventually surpassed human-level accuracy:
*   **Human Baseline:** A human crowd-worker baseline was established at 82.3% Exact Match (EM) and 91.2% F1 score [S21].
*   **System Performance:** Prior to BERT, top ensemble leaderboard systems had already exceeded this baseline (reaching roughly 86.0% EM / 91.7% F1). The paper demonstrates that a single BERT system achieves parity with earlier ensembles, and a BERTLARGE ensemble achieves an even higher score of 87.4% EM and 93.2% F1 [S21].

**2. The Gap in Realistic QA (SQuAD v2.0)**
The document compares systems on SQuAD 2.0, which introduces "unanswerable questions" to simulate more realistic reading comprehension where the answer might not be present in the context:
*   **Human Baseline:** Human experts achieved a test accuracy of 86.9% EM and 89.5% F1 [S22].
*   **System Performance:** Prior systems lagged significantly behind humans on this harder task (e.g., MIR-MRC scored roughly 74.8% EM). The BERT system improved the previous best by +5.1 F1 but still fell short of the human baseline, achieving 80.0% EM and 83.1% F1 [S22].

**3. Grounded Commonsense Inference (SWAG Dataset)**
The document also compares systems on Situations With Adversarial Generations (SWAG), a dataset testing grounded commonsense inference (choosing the most plausible text continuation):
*   **Human Baseline:** Expert human performance was measured at 85.0% accuracy, while the average of 5 human annotators per sample reached 88.0% [S26].
*   **System Performance:** The BERTLARGE model achieved 86.3% accuracy on the test set. This places the system very close to expert human performance and only slightly below the average multi-annotator human score [S26].

**Summary of Comparison**
The document shows that as question answering tasks move from straightforward factual lookup (SQuAD v1.1) to realistic inference with unanswerable contexts (SQuAD v2.0), a distinct performance gap between AI systems and humans re-emerges. Conversely, in grounded commonsense inference (SWAG), BERT's performance is nearly equivalent to that of human experts.

Sources
  [S21] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S22] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S26] document-001.pdf > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session 747mz0vurwnuoidhxl01b  (follow up: yada ask -s 747mz0vurwnuoidhxl01b "...")
