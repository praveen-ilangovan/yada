Based on Table 8 in section C.2 "Ablation for Different Masking Procedures" [S11], when BERT used **only random tokens** for masking (0% MASK, 0% SAME, 100% RND), the fine-tuned MNLI Dev accuracy was **83.6**.

This is notably worse than BERT's standard mixed strategy of 80% MASK / 10% SAME / 10% RND, which achieved 84.2 accuracy [S11], and also worse than using only the MASK strategy (100% MASK / 0% SAME / 0% RND), which got 84.3 [S11].

Sources
  [S11] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session i4lt3czq12awe1lv081km  (follow up: yada ask -s i4lt3czq12awe1lv081km "...")
