Sentence 1 (SQuAD 1.1 QA results; dataset as crowd-sourced question/answer pairs; BERT paper): caption; context (section 4.2 first paragraph; source line).
Sentence 2 (rows systems; EM and F1 on Dev and Test; one decimal): table header; table value format.
Sentence 3 (three row groups, their labels and members; leaderboard date): table row-group labels and rows.
Sentence 4 (Single/Ensemble and Sgl./Ens.; BERT ensemble of 7 systems with different checkpoints and seeds): table; caption.
Sentence 5 (+TriviaQA meaning): context ("modest data augmentation ... first fine-tuning on TriviaQA before fine-tuning on SQuAD"). Kept because it is needed to interpret the "+TriviaQA" rows.
Sentence 6 (dashes, meaning not stated): table.

General-knowledge additions:
- EM = exact match: standard SQuAD metric name.
- Dev = development set: standard abbreviation.
- Single vs Ensemble = a single model vs an ensemble of models: standard ML terminology.
- Sgl./Ens. as abbreviations of Single/Ensemble: evident from the parallel row labels.

Assumptions and uncertainties:
- The meaning of the dashes is not stated; no interpretation is given.
- The 0–100 scale of the scores is not stated; only the number format is described.
- "#1" and "#2" are kept as labels; the table does not state the ranking basis.

Changes from the draft:
- Removed the reading of a dash as "no score given" and the example about leaderboard entries lacking development scores (decision 6, BT2).
- Leaderboard entries now named as labelled in the table ("Human" rather than "Human performance") (decision 6, no added interpretation).
- Dropped "over passages" from the dataset description, which relied on a truncated context sentence (decision 3).
- Added "as modest data augmentation", from the context, to the +TriviaQA explanation (decision 3: needed for interpretation).
