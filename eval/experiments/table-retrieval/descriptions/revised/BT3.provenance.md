Sentence 1 (SQuAD 2.0 QA results; extension allowing no short answer; BERT paper): caption; context (section 4.3 first paragraph; source line). The extension is kept because it defines the task the scores measure.
Sentence 2 (rows systems; EM and F1 on Dev and Test; one decimal): table header; table value format.
Sentence 3 (three row groups, labels and members; leaderboard date): table row-group labels and rows.
Sentence 4 (Single/Ensemble): table labels; meaning from general knowledge.
Sentence 5 (exclusion of BERT-component entries): caption; context.
Sentence 6 (dashes and one blank cell, meanings not stated): table (the provenance note confirms that the blank is as printed).

General-knowledge additions:
- EM = exact match: standard SQuAD metric name.
- Dev = development set: standard abbreviation.
- Single vs Ensemble = a single model vs an ensemble of models: standard ML terminology.

Assumptions and uncertainties:
- The meaning of the dashes and of the blank cell is not stated; no interpretation is given.
- The 0–100 scale of the scores is not stated; only the number format is described.
- Mentioning SQuAD 1.1 is part of the context's definition of SQuAD 2.0, not a reference to another table's content.

Changes from the draft:
- Removed the reading of a dash as "no score given"; dashes now described as having no stated meaning (decision 6, BT3).
- Leaderboard entries named as labelled ("Human" rather than "Human performance") (decision 6).
- Added an explicit sentence on the Single/Ensemble labels, listed as general knowledge (decision 1).
