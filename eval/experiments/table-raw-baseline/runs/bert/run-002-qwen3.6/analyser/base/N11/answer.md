Based on Table 8 in the BERT paper (Section C.2 "Ablation for Different Masking Procedures"), when BERT was pre-trained using **only random token replacement (100% RND)**, it achieved a fine-tuned MNLI dev set accuracy of **83.6%**.

For comparison, the standard mixed masking strategy (80% MASK, 10% SAME, 10% RND) that BERT uses achieved **84.2%** on the same task. [S14]

The authors note that "using only the RND strategy performs much worse than our strategy," attributing this to the mismatch between pre-training and fine-tuning—the `[MASK]` symbol never appears during fine-tuning, so learning to predict masked tokens provides a better bridge.

Sources
  [S14] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session x4u75xi6tv0ud7as7j75v  (follow up: yada ask -s x4u75xi6tv0ud7as7j75v "...")
