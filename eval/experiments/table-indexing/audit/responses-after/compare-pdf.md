### 1. Semantic search

`search_collection` `{"query": "language model perplexity of the 24-layer BERT", "method": "semantic", "limit": 4}`

```text
search_collection "language model perplexity of the 24-layer BERT" (semantic): 1289 FEU(s) in all; part 1: 4 returned (1-4), 4 not returned before in this turn; more follow

[S1] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · Table · score 0.71
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.

[S2] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H4] 5.2 Effect of Model Size · p.8 · Text · score 0.60
5.2 Effect of Model Size

In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.

Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.

It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as machine translation and language modeling, which is demonstrated by the LM perplexity of held-out training data shown in Table 6. However, we believe that this is the ﬁrst work to demonstrate convinc- ingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufﬁ- ciently pre-trained. Peters et al. (2018b) presented

[S3] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H5] Abstract · p.1 · Text · score 0.60
Abstract

We introduce a new language representa- tion model called BERT, which stands for Bidirectional Encoder Representations from Transformers. Unlike recent language repre- sentation models (Peters et al., 2018a; Rad- ford et al., 2018), BERT is designed to pre- train deep bidirectional representations from unlabeled text by jointly conditioning on both left and right context in all layers. As a re- sult, the pre-trained BERT model can be ﬁne- tuned with just one additional output layer to create state-of-the-art models for a wide range of tasks, such as question answering and language inference, without substantial task- speciﬁc architecture modiﬁcations.

BERT is conceptually simple and empirically powerful. It obtains new state-of-the-art re- sults on eleven natural language processing tasks, including pushing the GLUE score to 80.5% (7.7% point absolute improvement), MultiNLI accuracy to 86.7% (4.6% absolute improvement), SQuAD v1.1 question answer- ing Test F1 to 93.2 (1.5 point absolute im- provement) and SQuAD v2.0 Test F1 to 83.1 (5.1 point absolute improvement).

[S4] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies · p.8 · Table · score 0.59
Dev Set Tasks MNLI-m QNLI MRPC SST-2 SQuAD
(Acc) (Acc) (Acc) (Acc) (F1)
BERTBASE 84.4 88.4 86.7 92.7 88.5 No NSP 83.9 84.9 86.5 92.6 87.9 LTR & No NSP 82.1 84.3 77.5 92.1 77.8 + BiLSTM 82.1 84.1 75.7 91.6 84.9
Table 5: Ablation over the pre-training tasks using the BERTBASE architecture. “No NSP” is trained without the next sentence prediction task. “LTR & No NSP” is trained as a left-to-right LM without the next sentence prediction, like OpenAI GPT. “+ BiLSTM” adds a ran- domly initialized BiLSTM on top of the “LTR + No NSP” model during ﬁne-tuning.

(more: search_collection with the same arguments and part 2)
```

### 2. Lexical search

`search_collection` `{"query": "perplexity", "method": "lexical", "limit": 5}`

```text
search_collection "perplexity" (lexical, match all, relevance): 2 FEU(s) in all; part 1: 2 returned (1-2), 0 not returned before in this turn; no more

[S1] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · Table · score 6.88 · 1 occurrence(s)
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.

[S2] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H4] 5.2 Effect of Model Size · p.8 · Text · score 4.46 · 1 occurrence(s)
5.2 Effect of Model Size

In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.

Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.

It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as machine translation and language modeling, which is demonstrated by the LM perplexity of held-out training data shown in Table 6. However, we believe that this is the ﬁrst work to demonstrate convinc- ingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufﬁ- ciently pre-trained. Peters et al. (2018b) presented
```

### TEXT 3. Block type and source block: read_document from the FEU

`read_document` `{"start": "S2", "chars": 700}`

```text
read_document [D1] document-001.pdf from [S2], part 1; more follow
(in [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies)
[H4] 5.2 Effect of Model Size
  [S5] body · p.8
In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.
  [S6] body · p.8 (part: characters 0-393 of 887, continues)
Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- 
(more: read_document with the same arguments and part 2)
```

### TEXT 4. navigate_document children

`navigate_document` `{"start": "S2", "to": "children"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[H4] section: 5.2 Effect of Model Size · p.8-9
```

### TEXT 5. navigate_document previous_block

`navigate_document` `{"start": "S2", "to": "previous_block"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[H4] section: 5.2 Effect of Model Size · p.8-9
```

### TEXT 6. navigate_document next_block

`navigate_document` `{"start": "S2", "to": "next_block"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[H4] section: 5.2 Effect of Model Size · p.8-9
```

### TEXT 7. navigate_document previous_sibling

`navigate_document` `{"start": "S2", "to": "previous_sibling"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[H4] section: 5.2 Effect of Model Size · p.8-9
```

### TEXT 8. navigate_document next_sibling

`navigate_document` `{"start": "S2", "to": "next_sibling"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[H4] section: 5.2 Effect of Model Size · p.8-9
```

### TEXT 9. navigate_document parent

`navigate_document` `{"start": "S2", "to": "parent"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[H4] section: 5.2 Effect of Model Size · p.8-9
```

### TEXT 10. read_section from the FEU

`read_section` `{"section": "S2", "chars": 1500}`

```text
read_section [H4] 5.2 Effect of Model Size ([D1] document-001.pdf), the section of [S2], part 1; more follow
[H4] 5.2 Effect of Model Size
  [S5] body · p.8
In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.
  [S6] body · p.8
Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.
(more: read_section with the same arguments and part 2)
```

### TEXT 11. The FEU again: list_feus over its section

`list_feus` `{"scope": "H4", "limit": 6}`

```text
list_feus [H4] 5.2 Effect of Model Size: 2 FEU(s) in all; part 1: 2 returned (1-2), 1 not returned before in this turn; no more

[S2] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H4] 5.2 Effect of Model Size · p.8 · Text
5.2 Effect of Model Size

In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.

Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.

It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as machine translation and language modeling, which is demonstrated by the LM perplexity of held-out training data shown in Table 6. However, we believe that this is the ﬁrst work to demonstrate convinc- ingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufﬁ- ciently pre-trained. Peters et al. (2018b) presented

[S7] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H4] 5.2 Effect of Model Size · p.9 · Text
mixed results on the downstream task impact of increasing the pre-trained bi-LM size from two to four layers and Melamud et al. (2016) men- tioned in passing that increasing hidden dimen- sion size from 200 to 600 helped, but increasing further to 1,000 did not bring further improve- ments. Both of these prior works used a feature- based approach — we hypothesize that when the model is ﬁne-tuned directly on the downstream tasks and uses only a very small number of ran- domly initialized additional parameters, the task- speciﬁc models can beneﬁt from the larger, more expressive pre-trained representations even when downstream task data is very small.
```

### TABLE 3. Block type and source block: read_document from the FEU

`read_document` `{"start": "S1", "chars": 700}`

```text
read_document [D1] document-001.pdf from [S1], part 1; more follow
(in [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT)
[S8] table · p.9 (text/plain source)
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.
(more: read_document with the same arguments and part 2)
```

### TABLE 4. navigate_document children

`navigate_document` `{"start": "S1", "to": "children"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S8] table · p.9: Hyperparams Dev Set Accuracy #L #H #A LM (ppl) MNLI-m MRPC SST-2 3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90…
```

### TABLE 5. navigate_document previous_block

`navigate_document` `{"start": "S1", "to": "previous_block"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S8] table · p.9: Hyperparams Dev Set Accuracy #L #H #A LM (ppl) MNLI-m MRPC SST-2 3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90…
```

### TABLE 6. navigate_document next_block

`navigate_document` `{"start": "S1", "to": "next_block"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S8] table · p.9: Hyperparams Dev Set Accuracy #L #H #A LM (ppl) MNLI-m MRPC SST-2 3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90…
```

### TABLE 7. navigate_document previous_sibling

`navigate_document` `{"start": "S1", "to": "previous_sibling"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S8] table · p.9: Hyperparams Dev Set Accuracy #L #H #A LM (ppl) MNLI-m MRPC SST-2 3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90…
```

### TABLE 8. navigate_document next_sibling

`navigate_document` `{"start": "S1", "to": "next_sibling"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S8] table · p.9: Hyperparams Dev Set Accuracy #L #H #A LM (ppl) MNLI-m MRPC SST-2 3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90…
```

### TABLE 9. navigate_document parent

`navigate_document` `{"start": "S1", "to": "parent"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S8] table · p.9: Hyperparams Dev Set Accuracy #L #H #A LM (ppl) MNLI-m MRPC SST-2 3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90…
```

### TABLE 10. read_section from the FEU

`read_section` `{"section": "S1", "chars": 1500}`

```text
read_section [H3] 5.3 Feature-based Approach with BERT ([D1] document-001.pdf), the section of [S1], part 1; more follow
[H3] 5.3 Feature-based Approach with BERT
  [S9] body · p.9
All of the BERT results presented so far have used the ﬁne-tuning approach, where a simple classiﬁ- cation layer is added to the pre-trained model, and all parameters are jointly ﬁne-tuned on a down- stream task. However, the feature-based approach, where ﬁxed features are extracted from the pre- trained model, has certain advantages. First, not all tasks can be easily represented by a Trans- former encoder architecture, and therefore require a task-speciﬁc model architecture to be added. Second, there are major computational beneﬁts to pre-compute an expensive representation of the training data once and then run many experiments with cheaper models on top of this representation.
  [S10] body · p.9
In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003). In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data. Following standard practice, we for- mulate this as a tagging task but do not use a CRF
(more: read_section with the same arguments and part 2)
```

### TABLE 11. The FEU again: list_feus over its section

`list_feus` `{"scope": "H3", "limit": 6}`

```text
list_feus [H3] 5.3 Feature-based Approach with BERT: 4 FEU(s) in all; part 1: 4 returned (1-4), 3 not returned before in this turn; no more

[S11] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · Text
5.3 Feature-based Approach with BERT

All of the BERT results presented so far have used the ﬁne-tuning approach, where a simple classiﬁ- cation layer is added to the pre-trained model, and all parameters are jointly ﬁne-tuned on a down- stream task. However, the feature-based approach, where ﬁxed features are extracted from the pre- trained model, has certain advantages. First, not all tasks can be easily represented by a Trans- former encoder architecture, and therefore require a task-speciﬁc model architecture to be added. Second, there are major computational beneﬁts to pre-compute an expensive representation of the training data once and then run many experiments with cheaper models on top of this representation.

In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003). In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data. Following standard practice, we for- mulate this as a tagging task but do not use a CRF

[S1] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · Table
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.

[S12] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · Table
System Dev F1 Test F1
ELMo (Peters et al., 2018a) 95.7 92.2 CVT (Clark et al., 2018) - 92.6 CSE (Akbik et al., 2018) - 93.1
Fine-tuning approach
BERTLARGE 96.6 92.8 BERTBASE 96.4 92.4
Feature-based approach (BERTBASE)
Embeddings 91.0 - Second-to-Last Hidden 95.6 - Last Hidden 94.9 - Weighted Sum Last Four Hidden 95.9 - Concat Last Four Hidden 96.1 - Weighted Sum All 12 Layers 95.5 -
Table 7: CoNLL-2003 Named Entity Recognition re- sults. Hyperparameters were selected using the Dev set. The reported Dev and Test scores are averaged over 5 random restarts using those hyperparameters.

[S13] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · Text
layer in the output. We use the representation of the ﬁrst sub-token as the input to the token-level classiﬁer over the NER label set.

To ablate the ﬁne-tuning approach, we apply the feature-based approach by extracting the activa- tions from one or more layers without ﬁne-tuning any parameters of BERT. These contextual em- beddings are used as input to a randomly initial- ized two-layer 768-dimensional BiLSTM before the classiﬁcation layer.

Results are presented in Table 7. BERTLARGE performs competitively with state-of-the-art meth- ods. The best performing method concatenates the token representations from the top four hidden lay- ers of the pre-trained Transformer, which is only 0.3 F1 behind ﬁne-tuning the entire model. This demonstrates that BERT is effective for both ﬁne- tuning and feature-based approaches.
```

### 12. The document: read_document_info

`read_document_info` `{"document": "D1"}`

```text
read_document_info [D1] document-001.pdf
file type pdf; source file; added 2026-12-15
16 page(s); 239 block(s): 33 section, 193 body, 8 table, 4 image, 1 chart
61 FEU(s) of up to 512 tokens: 53 Text, 8 Table
lexical search: available; semantic search: available
collections: All docs
```
