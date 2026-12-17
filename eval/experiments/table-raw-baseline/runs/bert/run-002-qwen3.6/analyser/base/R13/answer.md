Based on the BERT research paper, the accuracy of BERT for classifying the sentiment of sentences can be measured using the **SST-2** (Stanford Sentiment Treebank) task from the GLUE benchmark. 

SST-2 is a binary classification task designed to determine whether sentences extracted from movie reviews are positive or negative. The paper reports the following test set accuracy results on this specific sentiment classification task:

* **BERTBASE:** 93.5% accuracy
* **BERTLARGE:** 94.9% accuracy 

Compared to prior state-of-the-art systems at the time, BERT significantly outperformed them on this task (e.g., OpenAI GPT achieved 91.3%, while the pre-OpenAI SOTA was 93.2%).

These figures represent the performance of a single model fine-tuned for the specific task without extensive ensembling or data augmentation [S24].

Sources
  [S24] document-001.pdf > 4.1 GLUE · p.6

Citations: valid

Session r8wxe005fn1uvn1425495  (follow up: yada ask -s r8wxe005fn1uvn1425495 "...")
