The BERT model was fine-tuned on the SWAG dataset with a **learning rate of 2e-5** and a **batch size of 16**. 

This was done by constructing four input sequences per example (concatenating the prompt sentence with each of the four possible continuations) and fine-tuning for 3 epochs [S1].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.4 SWAG · p.7

Citations: valid

Session si5zqldrgpe58j6bp4osj  (follow up: yada ask -s si5zqldrgpe58j6bp4osj "...")
