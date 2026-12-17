Based on an analysis of **document-001.pdf** (the BERT paper), question answering systems are compared with human performance using three primary benchmarks: **SQuAD v1.1**, **SQuAD v2.0**, and **SWAG**. 

The document provides both tabulated data and textual comparisons to establish how machine reading comprehension performs relative to human baselines:

### 1. SQuAD v1.1 (Stanford Question Answering Dataset)
On this dataset, which requires predicting an answer text span from a Wikipedia passage, the system is compared against a listed human baseline in **Table 2** [S23]:
*   **Human Performance:** Listed with a Test F1 score of **91.2**.
*   **System Performance:** The **BERTLARGE (Ensemble)** achieved a Test F1 of **93.2**, technically surpassing the listed human benchmark.
*   **Context:** The authors note that their system outperforms top leaderboard systems by +1.5 F1 in ensembling and +1.3 F1 as a single model, stating: *"our single BERT model outperforms the top ensemble system in terms of F1 score"* [S22].

### 2. SQuAD v2.0
This version extends the task to include unanswerable questions, making it more realistic. The comparison is found in **Table 3** [S24]:
*   **Human Performance:** Humans achieved a Test F1 of **89.5** and an Exact Match (EM) of **86.9**.
*   **System Performance:** The **BERTLARGE (Single)** model achieved an EM of **80.0** and an F1 of **83.1**. While this did not yet match human-level performance, the text notes it represents a significant improvement over prior systems ("+5.1 F1 improvement over the previous best system") [S17].

### 3. SWAG (Situations With Adversarial Generations)
This benchmark tests grounded commonsense inference rather than strict reading comprehension. In **Table 4** [S1], the authors explicitly compare machine accuracy against human experts and groups:
*   **Human Performance:** 
    *   Human (expert): **85.0** test accuracy.
    *   Human (average of 5 annotations): **88.0** test accuracy. *(Note: The document specifies that human performance here is measured with 100 samples as reported in the original SWAG paper)* [S1].
*   **System Performance:** The **BERTLARGE** model achieved **86.3** test accuracy, successfully surpassing the single human expert score but falling slightly short of the average of five annotators.

### Summary of Findings
The document demonstrates that while large-scale pre-trained models (like BERT) could reach or exceed human-level performance on specific benchmarks such as SQuAD v1.1 and SWAG, they had not yet fully matched expert human capability on more complex tasks like SQuAD v2.0 at the time of publication. The comparisons rely on leaderboard baselines and established papers (e.g., the SWAG paper) to establish the "human" metric against which machine accuracy is measured.

Sources
  [S23] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S22] document-001.pdf > 4.2 SQuAD v1.1 · p.6
  [S24] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S17] document-001.pdf > 4.3 SQuAD v2.0 · p.7
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session 80ejk2sy6b0cd70lmw98w  (follow up: yada ask -s 80ejk2sy6b0cd70lmw98w "...")
