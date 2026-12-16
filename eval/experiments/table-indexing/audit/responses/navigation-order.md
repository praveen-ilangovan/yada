### O1. Find a multi-block text FEU (BERT 5.2: section heading + 3 body blocks)

`search_collection` `{"query": "Effect of Model Size", "method": "lexical", "match": "phrase", "limit": 1}`

```text
search_collection "Effect of Model Size" (lexical, match phrase, relevance): 2 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S1] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.2 Effect of Model Size · p.8 · score 6.73 · 2 occurrence(s)
5.2 Effect of Model Size

In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.

Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.

It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as machine translation and language modeling, which is demonstrated by the LM perplexity of held-out training data shown in Table 6. However, we believe that this is the ﬁrst work to demonstrate convinc- ingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufﬁ- ciently pre-trained. Peters et al. (2018b) presented

(more: search_collection with the same arguments and part 2)
```

### O2. From the FEU to its blocks: read_document from the FEU

`read_document` `{"start": "S1", "chars": 4000}`

```text
read_document [D1] document-001.pdf from [S1], part 1; more follow
(in [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies)
[H3] 5.2 Effect of Model Size
  [S2] body · p.8
In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models with a differing number of layers, hidden units, and attention heads, while otherwise using the same hyperparameters and training pro- cedure as described previously.
  [S3] body · p.8
Results on selected GLUE tasks are shown in Table 6. In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning. We can see that larger models lead to a strict ac- curacy improvement across all four datasets, even for MRPC which only has 3,600 labeled train- ing examples, and is substantially different from the pre-training tasks. It is also perhaps surpris- ing that we are able to achieve such signiﬁcant improvements on top of models which are al- ready quite large relative to the existing literature. For example, the largest Transformer explored in Vaswani et al. (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018). By contrast, BERTBASE contains 110M parameters and BERTLARGE con- tains 340M parameters.
  [S4] body · p.8
It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as machine translation and language modeling, which is demonstrated by the LM perplexity of held-out training data shown in Table 6. However, we believe that this is the ﬁrst work to demonstrate convinc- ingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufﬁ- ciently pre-trained. Peters et al. (2018b) presented
  [S5] body · p.9
mixed results on the downstream task impact of increasing the pre-trained bi-LM size from two to four layers and Melamud et al. (2016) men- tioned in passing that increasing hidden dimen- sion size from 200 to 600 helped, but increasing further to 1,000 did not bring further improve- ments. Both of these prior works used a feature- based approach — we hypothesize that when the model is ﬁne-tuned directly on the downstream tasks and uses only a very small number of ran- domly initialized additional parameters, the task- speciﬁc models can beneﬁt from the larger, more expressive pre-trained representations even when downstream task data is very small.
[H4] 5.3 Feature-based Approach with BERT
  [S6] body · p.9
All of the BERT results presented so far have used the ﬁne-tuning approach, where a simple classiﬁ- cation layer is added to the pre-trained model, and all parameters are jointly ﬁne-tuned on a down- stream task. However, the feature-based approach, where ﬁxed features are extracted from the pre- trained model, has certain advantages. First, not all tasks can be easily represented by a Trans- former encoder architecture, and therefore require a task-speciﬁc model architecture to be added. Second, there are major computational beneﬁts to pre-compute an expensive representation of the training data once and then run many experiments with cheaper models on top of this representation.
  [S7] body · p.9
In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003). In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data. Following standard practice, we for- mulate this as a tagging task but do not use a CRF
  [S8] table · p.9 (text/plain source)
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.
(more: read_document with the same arguments and part 2)
```

### O3. From B2 (the second body block) to previous_block

`navigate_document` `{"start": "S3", "to": "previous_block"}`

```text
navigate_document [S3] document-001.pdf > 5.2 Effect of Model Size to previous_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S2] body · p.8: In this section, we explore the effect of model size on ﬁne-tuning task accuracy. We trained a number of BERT models wi…
```

### O4. From B2 to next_block

`navigate_document` `{"start": "S3", "to": "next_block"}`

```text
navigate_document [S3] document-001.pdf > 5.2 Effect of Model Size to next_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S4] body · p.8: It has long been known that increasing the model size will lead to continual improvements on large-scale tasks such as …
```

### O5. From B2 to parent

`navigate_document` `{"start": "S3", "to": "parent"}`

```text
navigate_document [S3] document-001.pdf > 5.2 Effect of Model Size to parent: 1 block(s) in all; part 1: 1 returned (1-1); no more
[H3] section: 5.2 Effect of Model Size · p.8-9
```

### O6. From the FEU to previous_block

`navigate_document` `{"start": "S1", "to": "previous_block"}`

```text
navigate_document [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size to previous_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S9] body · p.8: We recognize that it would also be possible to train separate LTR and RTL models and represent each token as the concat…
```

### O7. From the FEU to next_block

`navigate_document` `{"start": "S1", "to": "next_block"}`

```text
navigate_document [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size to next_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S5] body · p.9: mixed results on the downstream task impact of increasing the pre-trained bi-LM size from two to four layers and Melamu…
```

### O8. From the FEU to previous_sibling

`navigate_document` `{"start": "S1", "to": "previous_sibling"}`

```text
navigate_document [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size to previous_sibling: 1 block(s) in all; part 1: 1 returned (1-1); no more
[H5] section: 5.1 Effect of Pre-training Tasks · p.8
```

### O9. From the FEU to next_sibling

`navigate_document` `{"start": "S1", "to": "next_sibling"}`

```text
navigate_document [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size to next_sibling: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S5] body · p.9: mixed results on the downstream task impact of increasing the pre-trained bi-LM size from two to four layers and Melamu…
```

### O10. From the FEU to parent

`navigate_document` `{"start": "S1", "to": "parent"}`

```text
navigate_document [S1] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 5 Ablation Studies > 5.2 Effect of Model Size to parent: 1 block(s) in all; part 1: 1 returned (1-1); no more
[H2] section: 5 Ablation Studies · p.7-9
```

### O11. From the FEU to children

`navigate_document` `{"start": "S1", "to": "children"}`

```text
error: S1 spans several blocks, so it has no children
```

### O12. Fragments of one split body block (wellbeing p.44): list_feus over its section

`search_collection` `{"query": "Monetised benefit of improved employment opportunities", "method": "lexical", "match": "phrase", "limit": 1}`

```text
search_collection "Monetised benefit of improved employment opportunities" (lexical, match phrase, relevance): 1 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; no more

[S10] [D2] document-006.pdf > [H6] 4. Wellbeing in shortlist appraisal > [H7] 4.6 Wellbeing in appraisal: wider considerations > [H8] Box 11: Full illustrative example: provision of a specific youth programme aiming to increase employment chances and reduce crime > [H9] ii. Improved employment opportunities · p.44 · score 6.47 · 1 occurrence(s)
Monetised benefit of improved employment opportunities after the programme: 10,000 young people x 2% in employment compared to counterfactual x total benefit (£31,074) = £6,214,800 per year (range on wellbeing value impact and value: £5,778,800 - £6,714,800. Additional sensitivity would be applied any other key assumptions such as % in employment) Note, the saving to government of Universal Credit payments should also be included in the appraisal as a benefit (cost saving) to government, calculated as follows: 10,000 young people x 2% in employment compared to counterfactual x saved UC payments (£6,600) = £1,320,000. Total Benefit = £6,214,800 + £1,320,000 = £7,534,800 (central value) Without distributional weights this would be: Total Benefit = 10,000 x 0.02 x (£10,456 + £6,600 + £5,980) = £4,607,200. For the families of those taking part in the programme, the estimated benefits include:
i. Reduction in stress and better social relations
```

### O13. read_document from the second fragment

`read_document` `{"start": "S10", "chars": 400}`

```text
read_document [D2] document-006.pdf from [S10], part 1; more follow
(in [H6] 4. Wellbeing in shortlist appraisal > [H7] 4.6 Wellbeing in appraisal: wider considerations > [H8] Box 11: Full illustrative example: provision of a specific youth programme aiming to increase employment chances and reduce crime > [H9] ii. Improved employment opportunities)
[S11] body · p.44 (part: characters 0-400 of 2420, continues)
taking part in the programme. The benefits of increased employment opportunities are estimated as: • Additional income, monetised based on hourly wage. Assuming the minimum wage, with hourly salary of £8.20 for a 21-24 year-old working 40 hrs a week, gives an annual salary of £17,056. Deducting average Universal Credit payment for a single person of £550 per month (£6,600 per year) gives a net inc
(more: read_document with the same arguments and part 2)
```

### O14. The block's neighbours: previous_block from the block

`navigate_document` `{"start": "S11", "to": "previous_block"}`

```text
navigate_document [S11] document-006.pdf > ii. Improved employment opportunities to previous_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S12] image · p.43: (no text available)
```

### O15. next_block from the block

`navigate_document` `{"start": "S11", "to": "next_block"}`

```text
navigate_document [S11] document-006.pdf > ii. Improved employment opportunities to next_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S13] table · p.45: Wellbeing evidence in Australia has shown that when the mental health of an individual improves, there is a ‘spillover’…
```

### O16. A split table: the PGS table's second fragment (rows 6-7)

`search_collection` `{"query": "Defence Force disclosure of personal information for peacekeeping or disaster relief outside Australia", "method": "semantic", "limit": 1}`

```text
search_collection "Defence Force disclosure of personal information for peacekeeping or disaster relief outside Australia" (semantic): 1289 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S14] [D3] document-004.docx > [H10] Part III—Information privacy > [H11] Division 2—Australian Privacy Principles > [H12] 16A Permitted general situations in relation to the collection, use or disclosure of personal information · score 0.83
<table><tbody><tr><td>6</td><td>Agency</td><td>Personal information</td><td>The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities.</td></tr><tr><td>7</td><td>Defence Force</td><td>Personal information</td><td><p>The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories:</p>
<p>(a) war or warlike operations;</p>
<p>(b) peacekeeping or peace enforcement;</p>
<p>(c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief.</p></td></tr></tbody></table>

(more: search_collection with the same arguments and part 2)
```

### O17. read_document from the table fragment, 1 block before

`read_document` `{"start": "S14", "before": 1, "chars": 800}`

```text
read_document [D3] document-004.docx from [S14], starting 1 block(s) before it, part 1; more follow
(in [H10] Part III—Information privacy > [H11] Division 2—Australian Privacy Principles > [H12] 16A Permitted general situations in relation to the collection, use or disclosure of personal information)
[S15] body
(c) such conditions as are specified in the item in column 3 of the table are satisfied.
[S16] table (part: characters 0-712 of 19725, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblInd w:w="113" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="2" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders><w:tblLayout w:type="fixed"/><w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="0"/></w:tblPr><w:tblGrid><w:gridCol w:w="714"/><w:gridCol w:w="1408"/><w:gridCol w:w="1559"/><w:gridCol w:w="3405"/></w:tblGrid><w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="58146DA4" w14:textId="77777777" w:rsidTr="00D875AA"><w:trPr><w:tblHeader/></w:trPr><w:tc><
(more: read_document with the same arguments and part 2)
```

### O18. From the table block to next_block

`navigate_document` `{"start": "S16", "to": "next_block"}`

```text
navigate_document [S16] document-004.docx > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to next_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S17] body: (2) The Commissioner may, by legislative instrument, make rules relating to the collection, use or disclosure of person…
```
