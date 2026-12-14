Based on the document "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding" [D1], the comparison between question answering (QA) systems and human performance varies significantly depending on the complexity and nature of the task.

### 1. SQuAD v1.1 (Standard Reading Comprehension)
On standard text span extraction tasks, advanced QA systems were found to surpass human performance:
*   **Human Performance:** A "Human" entry in the leaderboard recorded a Test F1 score of **91.2** [S40].
*   **Machine Systems:** The BERTLARGE ensemble (BERTLARGE with TriviaQA fine-tuning) achieved a Test F1 of **93.2**, exceeding the human baseline [S40]. Even the single BERTLARGE model reached a Test F1 of 91.8, effectively closing or crossing the gap with human experts in this specific setup.

### 2. SQuAD v2.0 (Complex Question Answering)
When the task was extended to include questions where no answer exists in the text—making it more realistic and requiring "no-answer" detection—a substantial performance gap remained:
*   **Human Performance:** Human annotators achieved a Test F1 of **89.5** (Dev F1 of 89.0) [S2].
*   **Machine Systems:** The BERTLARGE single-model system achieved a Test F1 of **83.1**, demonstrating that while it outperformed previous top systems by +5.1 F1, machines had not yet matched human capability in this more demanding context [S10].

### 3. SWAG (Grounded Commonsense Inference)
The document compares performance on a grounded commonsense inference task where the goal is to choose the most plausible sentence continuation:
*   **Dev Set Comparison:** On the development set, the BERTLARGE model achieved an accuracy of **86.6%**, which was reported as exceeding the expert human score of **85.0%** on that specific subset [S1].
*   **Test Set Comparison:** On the full test set, humans (using 5 annotations to ensure reliability) scored **88.0%**, outperforming BERTLARGE’s Test accuracy of **86.3%** [S1].

### Conclusion
The document illustrates that while deep bidirectional models like BERT can reach and even exceed human-level performance on constrained, well-defined QA tasks (like SQuAD v1.1), a gap persists in more complex scenarios requiring commonsense reasoning or the ability to identify when a question cannot be answered (like SQuAD v2.0).

Sources
  [S40] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.2 SQuAD v1.1 · p.7
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.2 SQuAD v1.1 · p.7
  [S10] document-001.pdf > 4.3 SQuAD v2.0 · p.7
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session ffnscxutbf8dtswxxo6gf  (follow up: yada ask -s ffnscxutbf8dtswxxo6gf "...")
