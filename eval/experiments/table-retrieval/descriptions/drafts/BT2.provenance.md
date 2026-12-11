Sentence 1 (SQuAD 1.1 QA results; dataset description; BERT paper): caption; context (section 4.2 first paragraph, source line).
Sentence 2 (rows systems; EM and F1 on Dev and Test; one decimal): table header; table values. EM = exact match: general knowledge.
Sentence 3 (three row groups and their members, date of leaderboard): table row-group labels and rows.
Sentence 4 (Single/Ensemble, Sgl./Ens.; BERT ensemble of 7 systems with different checkpoints and seeds): table; caption. Meaning of single vs ensemble: general knowledge.
Sentence 5 (+TriviaQA meaning): context ("first fine-tuning on TriviaQA before fine-tuning on SQuAD", "modest data augmentation").
Sentence 6 (dash means no score given): table; meaning not stated explicitly, inferred as absence of a reported score. The example (leaderboard rows lack Dev scores) is visible in the table structure and defines its coverage.

General-knowledge additions:
- EM = exact match: standard SQuAD metric name.
- Dev = development set: standard abbreviation.
- Single vs Ensemble = one model vs a combination of models: standard ML terminology.
- Sgl./Ens. as abbreviations of Single/Ensemble: evident from the parallel rows.
- Dash as "no score given": not stated in the table; the ordinary reading of a dash in a results table.
