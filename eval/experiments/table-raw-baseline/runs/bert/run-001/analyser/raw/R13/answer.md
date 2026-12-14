Based on the provided documents, BERT demonstrates highly accurate performance in classifying the sentiment of sentences, primarily evaluated using the **Stanford Sentiment Treebank (SST-2)**, which is a binary single-sentence classification task consisting of sentences extracted from movie reviews [S12].

According to the GLUE benchmark test results in the documents:
*   **BERTLARGE** achieved an accuracy of **94.9%** on SST-2 [S9].
*   **BERTBASE** achieved an accuracy of **93.5%** on SST-2 [S9].

Further ablation studies on dev sets indicate that standard BERTBASE achieves a dev accuracy of **92.7%**, while scaling the model (e.g., increasing layers to 24) can push this up to **93.7%** [S3, S11]. These results represented state-of-the-art performance at the time, significantly outperforming previous architectures such as OpenAI GPT (91.3%) and BiLSTM+ELMo+Attn (90.4%) on this specific task [S9].

Sources
  [S12] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > B Detailed Experimental Setup > B.1 Detailed Descriptions for the GLUE Benchmark Experiments. · p.14
  [S9] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies · p.8
  [S11] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session 0jioifvnqknjpte1ribo1  (follow up: yada ask -s 0jioifvnqknjpte1ribo1 "...")
