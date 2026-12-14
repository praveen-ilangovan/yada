Based on the provided document (the original BERT paper: *BERT: Pre-training of Deep Bidirectional Encoder Representations from Transformers for Language Understanding* [D1]), **BERT does not have an accuracy score on ImageNet image classification because it is a natural language processing (NLP) model, not a computer vision model.**

Here are the key details from the document that explain why:

1. **Architecture & Purpose:** BERT stands for **Bidirectional Encoder Representations from Transformers**. It is explicitly designed to learn "deep bidirectional representations from unlabeled text" by conditioning on both left and right context in all layers [S1]. It processes sequences of tokens (words/sub-words), not pixel data.
2. **Evaluation Tasks:** The paper exclusively evaluates BERT's performance on standard NLP benchmarks, achieving state-of-the-art results on tasks such as:
   - Question Answering (SQuAD v1.1 Test F1: 93.2) [S1]
   - Language Inference (MultiNLI accuracy: 86.7%) [S1]
   - GLUE benchmark (score: 80.5) [S3]
   - Named Entity Recognition, Paraphrase Identification (MRPC), and Sentiment Analysis (SST-2) [S2]
3. **Mention of ImageNet:** The only mention of "ImageNet" in the document appears when discussing transfer learning paradigms in computer vision. It notes that vision research uses fine-tuning models pre-trained on ImageNet as an effective recipe to motivate doing the same for NLP data [S6]. However, this is a conceptual comparison; BERT itself was never applied to images.

**Conclusion:** Asking for "BERT accuracy on ImageNet image classification" represents a category mismatch. BERT is strictly a text-based representation model and cannot process or classify images. If you are looking for Transformer-based models that achieve high accuracy on ImageNet image classification, you would need to look into Vision Transformers (ViTs) or hybrid architectures like ViLBERT/LXMERT, which were developed later.

Sources
  [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > Abstract · p.1
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.1 GLUE · p.6
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies · p.8
  [S6] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 2 Related Work > 2.3 Transfer Learning from Supervised Data · p.3

Citations: valid

Session qdivkew22ko8ckia46nae  (follow up: yada ask -s qdivkew22ko8ckia46nae "...")
