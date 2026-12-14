For fine-tuning on the GLUE benchmark, the paper states that they used a **batch size of 32** and fine-tuned for **3 epochs** over the data for all GLUE tasks [S1, S3]. 

Additionally, in Appendix A.3 (Fine-tuning Procedure), it is noted that while most hyperparameters were kept similar to pre-training, the following ranges were explored for fine-tuning across different tasks:
* **Batch size:** 16 or 32
* **Number of epochs:** 2, 3, or 4

The specific values chosen for the reported GLUE results (batch size 32 and 3 epochs) are explicitly confirmed in Section 4.1 [S1].

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6

Citations: valid

Session tpooqe3glvm85q8rhkzhq  (follow up: yada ask -s tpooqe3glvm85q8rhkzhq "...")
