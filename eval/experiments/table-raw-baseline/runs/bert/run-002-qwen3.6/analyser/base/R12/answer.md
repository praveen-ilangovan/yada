Based on the provided document (*BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding* [D1]), the comparison between question answering (QA) systems and human performance varies significantly depending on the benchmark used:

**1. SQuAD v1.1: Machine Systems Surpass Human Performance**
In Table 2 ([S19]), the paper compares machine QA models against a "Human" baseline on the test set. The document highlights that BERT achieved state-of-the-art results, exceeding human performance on this specific dataset:
*   **Human Performance:** 82.3 Exact Match (EM) and 91.2 F1 score [S19].
*   **Machine Performance:** The top BERT model (*BERTLARGE* with an ensemble and TriviaQA fine-tuning) achieved **87.4 EM** and **93.2 F1**, outperforming the human baseline by roughly 5 points in exact match and over 2 points in F1 [S19].

**2. SQuAD v2.0: Machine Systems Fall Short of Human Performance**
In Table 3 ([S20]), the authors compare systems on the extended SQuAD v2.0 dataset, which introduces "unanswerable questions" (questions where no short answer exists in the provided text) to make the task more realistic [S24]. Here, machine performance did not reach human levels:
*   **Human Performance:** **86.9 EM** and **89.5 F1** on the test set [S20].
*   **Machine Performance:** The top BERT model (*BERTLARGE* single) achieved **80.0 EM** and **83.1 F1**, showing a clear gap between machine systems and human capabilities when the task requires determining whether an answer is absent [S20].

**Summary of Findings**
The document demonstrates that while QA systems could surpass human performance on standard, extractive reading comprehension tasks (SQuAD v1.1), they lagged behind humans on more complex, realistic benchmarks requiring logical reasoning about unanswerable questions (SQuAD v2.0) [S24, S28]. This contrast illustrates the boundary where machine learning systems transition from excelling at pattern matching to struggling with nuanced semantic and commonsense reasoning.

Sources
  [S19] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S20] document-001.pdf > 4.2 SQuAD v1.1 · p.7
  [S24] document-001.pdf > 4.3 SQuAD v2.0 · p.7
  [S28] document-001.pdf > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session chpzcr8ha7e07zcqse3y2  (follow up: yada ask -s chpzcr8ha7e07zcqse3y2 "...")
