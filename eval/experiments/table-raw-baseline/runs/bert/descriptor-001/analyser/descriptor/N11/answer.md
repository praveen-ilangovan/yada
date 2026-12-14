Based on Table 8 in Appendix C.2 of the BERT paper, when using **only the RND (random token) masking strategy** (i.e., 100% RND, 0% MASK, 0% SAME), BERT achieved a fine-tuned MNLI accuracy of **83.6**.

This is lower than BERT's standard mixed strategy (80% MASK, 10% SAME, 10% RND), which scored **84.2** on the same task [S10]. The authors note that "using only the RND strategy performs much worse than our strategy as well" [S13], likely because random replacement without the [MASK] token doesn't provide a clear prediction target for the model during pre-training.

Sources
  [S10] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S13] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session g02zbzbqla2pm0s6n8ggo  (follow up: yada ask -s g02zbzbqla2pm0s6n8ggo "...")
