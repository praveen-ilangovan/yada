Sentence 1 (ablation over masking strategies; MLM objective in pre-training; BERT paper): caption; context (section C.2 first paragraph); source line.
Sentence 2 (row = strategy; MASK, SAME, RND as percentage rates for target tokens): table header ("Masking Rates") and value format; definitions of MASK, SAME and RND from the context.
Sentence 3 (Dev Set results on MNLI fine-tune, NER fine-tune, NER feature-based; one decimal): table header; table value format.
Sentence 4 (metric not stated): observation on the table, caption and context.

General-knowledge additions:
- MNLI = Multi-Genre Natural Language Inference: standard GLUE task name.
- NER = named entity recognition: standard NLP abbreviation.

Assumptions and uncertainties:
- The metric for the Dev Set results is not stated; none is inferred.
- What "Fine-tune" and "Feature-based" mean in detail is not explained in the context of this table; they are reported as named, without explanation.
- The percentages are read as shares of target tokens given each treatment, following the context's definitions; the table does not state what proportion of tokens are targets, and none is given.

Changes from the draft:
- Removed "selected for prediction" from the description of target tokens (decision 6: not stated in the context).
- "with a feature-based approach" changed to "feature-based", as headed (decision 6).
- MASK, SAME and RND are now phrased directly as the context defines them (decision 6).
