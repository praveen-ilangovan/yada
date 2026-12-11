# Validation 006: the 15 real tables (prompt describe-v4, qwen3.6:35b-a3b)

## BT1

### Original table

**Table 1: GLUE Test results, scored by the evaluation server (https://gluebenchmark.com/leaderboard). The number below each task denotes the number of training examples. The "Average" column is slightly different than the official GLUE score, since we exclude the problematic WNLI set. BERT and OpenAI GPT are single-model, single task. F1 scores are reported for QQP and MRPC, Spearman correlations are reported for STS-B, and accuracy scores are reported for the other tasks. We exclude entries that use BERT as one of their components.**

| System | MNLI-(m/mm) | QQP | QNLI | SST-2 | CoLA | STS-B | MRPC | RTE | Average |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|  | 392k | 363k | 108k | 67k | 8.5k | 5.7k | 3.5k | 2.5k | - |
| Pre-OpenAI SOTA | 80.6/80.1 | 66.1 | 82.3 | 93.2 | 35.0 | 81.0 | 86.0 | 61.7 | 74.0 |
| BiLSTM+ELMo+Attn | 76.4/76.1 | 64.8 | 79.8 | 90.4 | 36.0 | 73.3 | 84.9 | 56.8 | 71.0 |
| OpenAI GPT | 82.1/81.4 | 70.3 | 87.4 | 91.3 | 45.4 | 80.0 | 82.3 | 56.0 | 75.1 |
| BERT BASE | 84.6/83.4 | 71.2 | 90.5 | 93.5 | 52.1 | 85.8 | 88.9 | 66.4 | 79.6 |
| BERT LARGE | 86.7/85.9 | 72.1 | 92.7 | 94.9 | 60.5 | 86.5 | 89.3 | 70.1 | 82.1 |

### Description

The content presents the performance evaluation of BERT models on the General Language Understanding Evaluation (GLUE) benchmark, a collection of diverse natural language understanding tasks. It consists of a textual summary of results and a corresponding data table comparing these results against previous state-of-the-art systems.

**Content Overview and Organization**
The text reports that both BERTBASE and BERTLARGE models outperform all prior systems on all GLUE tasks by substantial margins, citing average accuracy improvements of 4.5% and 7.0%, respectively, over the previous state of the art. It notes that BERTBASE and OpenAI GPT share nearly identical architectures except for attention masking. Specifically regarding the MNLI task, BERT achieved a 4.6% absolute accuracy improvement. The text also highlights that BERTLARGE significantly outperforms BERTBASE across all tasks, particularly those with limited training data, and provides specific scores from the official GLUE leaderboard: BERTLARGE scored 80.5 compared to OpenAI GPT’s 72.8.

The accompanying table (Table 1) displays GLUE test results scored by an external evaluation server. It compares five systems: "Pre-OpenAI SOTA," "BiLSTM+ELMo+Attn," "OpenAI GPT," "BERT BASE," and "BERT LARGE." The columns represent specific tasks: MNLI-(m/mm), QQP, QNLI, SST-2, CoLA, STS-B, MRPC, RTE, and an "Average" score. A sub-row beneath the task headers indicates the number of training examples for each dataset (e.g., 392k for MNLI, 67k for SST-2).

**Terms, Units, and Notation**
*   **Systems:** The rows list specific models or approaches being evaluated. Entries using BERT as a component are excluded from the table.
*   **Tasks:**
    *   **MNLI-(m/mm):** Refers to the Multi-Genre Natural Language Inference task, with two scores provided (likely for matched and mismatched genres).
    *   **QQP, QNLI, SST-2, CoLA, MRPC, RTE:** Other specific natural language understanding tasks included in the benchmark.
    *   **STS-B:** Semantic Textual Similarity Benchmark.
*   **Metrics:** The table caption specifies that different metrics are used for different tasks:
    *   **F1 scores** are reported for QQP and MRPC.
    *   **Spearman correlations** are reported for STS-B.
    *   **Accuracy scores** are reported for all other tasks (MNLI, QNLI, SST-2, CoLA, RTE).
*   **Average Column:** The "Average" column represents a composite score that differs slightly from the official GLUE score because the WNLI dataset is excluded due to being problematic.
*   **Data Scale:** Numbers in parentheses under task headers denote the size of the training sets (e.g., 392k = 392,000 examples).

---

## BT2

### Original table

**Table 2: SQuAD 1.1 results. The BERT ensemble is 7x systems which use different pre-training checkpoints and fine-tuning seeds.**

| System | Dev EM | Dev F1 | Test EM | Test F1 |
| --- | --- | --- | --- | --- |
| Top Leaderboard Systems (Dec 10th, 2018) |  |  |  |  |
| Human | - | - | 82.3 | 91.2 |
| #1 Ensemble - nlnet | - | - | 86.0 | 91.7 |
| #2 Ensemble - QANet | - | - | 84.5 | 90.5 |
| Published |  |  |  |  |
| BiDAF+ELMo (Single) | - | 85.6 | - | 85.8 |
| R.M. Reader (Ensemble) | 81.2 | 87.9 | 82.3 | 88.5 |
| Ours |  |  |  |  |
| BERT BASE (Single) | 80.8 | 88.5 | - | - |
| BERT LARGE (Single) | 84.1 | 90.9 | - | - |
| BERT LARGE (Ensemble) | 85.8 | 91.8 | - | - |
| BERT LARGE (Sgl.+TriviaQA) | 84.2 | 91.1 | 85.1 | 91.8 |
| BERT LARGE (Ens.+TriviaQA) | 86.2 | 92.2 | 87.4 | 93.2 |

### Description

The content presents performance results for the Stanford Question Answering Dataset version 1.1 (SQuAD v1.1), a dataset comprising 100,000 crowd-sourced question and answer pairs derived from Wikipedia passages. The text introduces Table 2, which compares the BERT model against top leaderboard entries and other published systems.

The table is organized into two main categories: "Top Leaderboard Systems" (as of December 10th, 2018) and "Published" systems. It lists specific models or approaches in rows and provides their performance metrics in columns labeled "Dev EM," "Dev F1," "Test EM," and "Test F1."

The metrics used are Exact Match (EM) and F1 score, evaluated on both development (Dev) and test sets. The table includes results for human performance, top ensemble systems from the SQuAD leaderboard (such as nlnet and QANet), and previously published systems like BiDAF+ELMo and R.M. Reader.

The content details the performance of various BERT configurations:
*   **BERT BASE (Single)** and **BERT LARGE (Single)**: Reported only on the Dev set.
*   **BERT LARGE (Ensemble)**: An ensemble of 7 systems using different pre-training checkpoints and fine-tuning seeds, reported only on the Dev set.
*   **BERT LARGE (Sgl.+TriviaQA)** and **BERT LARGE (Ens.+TriviaQA)**: These configurations involve fine-tuning on TriviaQA before SQuAD to perform modest data augmentation. The "Sgl." variant refers to a single system, while "Ens." refers to an ensemble. Both are reported on the Dev set and the Test set.

The text notes that top leaderboard results do not have up-to-date public system descriptions available and are permitted to use any public data for training. In contrast, the BERT results utilize modest data augmentation via TriviaQA pre-fine-tuning. The table caption clarifies that the BERT ensemble consists of 7 systems utilizing different pre-training checkpoints and fine-tuning seeds.

---

## BT3

### Original table

**Table 3: SQuAD 2.0 results. We exclude entries that use BERT as one of their components.**

| System | Dev EM | Dev F1 | Test EM | Test F1 |
| --- | --- | --- | --- | --- |
| Top Leaderboard Systems (Dec 10th, 2018) |  |  |  |  |
| Human | 86.3 | 89.0 | 86.9 | 89.5 |
| #1 Single - MIR-MRC (F-Net) | - | - | 74.8 | 78.0 |
| #2 Single - nlnet | - | - | 74.2 | 77.1 |
| Published |  |  |  |  |
| unet (Ensemble) | - | - | 71.4 | 74.9 |
| SLQA+ (Single) | - |  | 71.4 | 74.4 |
| Ours |  |  |  |  |
| BERT LARGE (Single) | 78.7 | 81.9 | 80.0 | 83.1 |

### Description

The content presents the performance results of the BERT model on the SQuAD 2.0 dataset, specifically within Section 4.3 of the document "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding." It begins by defining the SQuAD 2.0 task as an extension of SQuAD 1.1 that allows for the possibility that no short answer exists in the provided paragraph.

The core information is contained in Table 3, which compares the results of the BERT system against prior leaderboard entries and top published work. The table explicitly excludes systems that use BERT as one of their components. It lists performance metrics for three categories: "Human," "Top Leaderboard Systems (Dec 10th, 2018)," and "Published" systems, alongside the authors' own results under the category "Ours."

The table columns report two specific evaluation metrics:
*   **Dev EM** and **Dev F1**: Exact Match and F1 scores on the development set.
*   **Test EM** and **Test F1**: Exact Match and F1 scores on the test set.

The rows list specific systems, including:
*   **Human**: Baseline human performance.
*   **Top Leaderboard Systems**: Specifically "#1 Single - MIR-MRC (F-Net)" and "#2 Single - nlnet."
*   **Published Systems**: Specifically "unet (Ensemble)" and "SLQA+ (Single)."
*   **Ours**: Specifically "BERT LARGE (Single)."

The data shows that BERT LARGE (Single) achieved a Dev EM of 78.7, Dev F1 of 81.9, Test EM of 80.0, and Test F1 of 83.1. The accompanying text notes that these results represent a +5.1 F1 improvement over the previous best system listed in the table (which had a Test F1 of 78.0).

---

## BT6

### Original table

**Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of attention heads. "LM (ppl)" is the masked LM perplexity of held-out training data.**

| Hyperparams #L | Hyperparams #H | Hyperparams #A | LM (ppl) | Dev Set Accuracy MNLI-m | Dev Set Accuracy MRPC | Dev Set Accuracy SST-2 |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 768 | 12 | 5.84 | 77.9 | 79.8 | 88.4 |
| 6 | 768 | 3 | 5.24 | 80.6 | 82.2 | 90.7 |
| 6 | 768 | 12 | 4.68 | 81.9 | 84.8 | 91.3 |
| 12 | 768 | 12 | 3.99 | 84.4 | 86.7 | 92.9 |
| 12 | 1024 | 16 | 3.54 | 85.7 | 86.9 | 93.3 |
| 24 | 1024 | 16 | 3.23 | 86.6 | 87.8 | 93.7 |

### Description

The content presents an analysis of how model size impacts the accuracy of fine-tuned BERT models on specific tasks, supported by textual explanation and a data table.

**Subject and Scope**
The text investigates the relationship between the architectural dimensions of BERT models (number of layers, hidden units, and attention heads) and their performance on downstream tasks. It specifically addresses whether scaling up model size improves accuracy on both large-scale and small-scale datasets, noting that improvements persist even for tasks with limited training data (such as MRPC, which has 3,600 labeled examples). The text compares the parameter counts of BERT variants to previous Transformer models in existing literature.

**Organization and Structure**
The content is organized into two main components:
1.  **Explanatory Text:** Three paragraphs that introduce the experiment, summarize the findings regarding accuracy improvements with larger models, compare BERT’s scale to prior work (Vaswani et al., 2017; Al-Rfou et al., 2018), and discuss the novelty of demonstrating significant gains on small-scale tasks through pre-training.
2.  **Data Table (Table 6):** A markdown table titled "Ablation over BERT model size" that provides quantitative results for six different model configurations.

**Terms, Units, and Notation**
*   **Hyperparams #L:** The number of layers in the model.
*   **Hyperparams #H:** The hidden size (number of hidden units).
*   **Hyperparams #A:** The number of attention heads.
*   **LM (ppl):** Masked Language Model perplexity calculated on held-out training data. Lower values indicate better language modeling performance.
*   **Dev Set Accuracy:** The average accuracy from 5 random restarts of fine-tuning, reported for three specific GLUE benchmark tasks:
    *   **MNLI-m:** Multi-Genre Natural Language Inference (matched).
    *   **MRPC:** Microsoft Research Paraphrase Corpus.
    *   **SST-2:** Stanford Sentiment Treebank (binary).

**Data Content**
Table 6 lists six rows of data corresponding to different model configurations:
1.  L=3, H=768, A=12
2.  L=6, H=768, A=3
3.  L=6, H=768, A=12
4.  L=12, H=768, A=12
5.  L=12, H=1024, A=16
6.  L=24, H=1024, A=16

For each configuration, the table provides the LM perplexity and the Dev Set Accuracy for MNLI-m, MRPC, and SST-2. The data shows a general trend where increased model size (particularly in layers and hidden units) correlates with lower LM perplexity and higher accuracy across all three tasks. For instance, the smallest listed model (L=3) has an LM perplexity of 5.84 and accuracies of 77.9 (MNLI-m), 79.8 (MRPC), and 88.4 (SST-2), while the largest listed model (L=24) has an LM perplexity of 3.23 and accuracies of 86.6, 87.8, and 93.7 respectively.

---

## BT8

### Original table

**Table 8: Ablation over different masking strategies.**

| Masking Rates MASK | Masking Rates SAME | Masking Rates RND | Dev Set Results MNLI Fine-tune | Dev Set Results NER Fine-tune | Dev Set Results NER Feature-based |
| --- | --- | --- | --- | --- | --- |
| 80% | 10% | 10% | 84.2 | 95.4 | 94.9 |
| 100% | 0% | 0% | 84.3 | 94.9 | 94.0 |
| 80% | 0% | 20% | 84.1 | 95.2 | 94.6 |
| 80% | 20% | 0% | 84.4 | 95.2 | 94.7 |
| 0% | 20% | 80% | 83.7 | 94.8 | 94.6 |
| 0% | 0% | 100% | 83.6 | 94.9 | 94.6 |

### Description

The content presents an ablation study evaluating the impact of different token masking strategies used during the pre-training of BERT with the Masked Language Model (MLM) objective. It consists of a textual explanation of the methodology and Table 8, which reports quantitative results across various configurations.

**Content Overview and Terminology**
The text defines three specific masking procedures applied to target tokens:
*   **MASK**: The target token is replaced with the `[MASK]` symbol.
*   **SAME**: The target token is kept unchanged.
*   **RND**: The target token is replaced with a random token.

**Table 8 Structure and Data**
Table 8, titled "Ablation over different masking strategies," organizes experimental results by varying the percentage rates at which each of the three masking procedures (MASK, SAME, RND) is applied. The table contains six rows, each representing a unique combination of these masking rates that sum to 100% or less in specific contexts (though the columns represent independent rate settings for each strategy type within that row's configuration).

The columns are organized as follows:
1.  **Masking Rates MASK**: The percentage of tokens masked using the `[MASK]` symbol.
2.  **Masking Rates SAME**: The percentage of tokens kept the same.
3.  **Masking Rates RND**: The percentage of tokens replaced with random tokens.
4.  **Dev Set Results MNLI Fine-tune**: Performance metrics on the Multi-Genre Natural Language Inference (MNLI) dataset using fine-tuning.
5.  **Dev Set Results NER Fine-tune**: Performance metrics on Named Entity Recognition (NER) tasks using fine-tuning.
6.  **Dev Set Results NER Feature-based**: Performance metrics on Named Entity Recognition (NER) tasks using a feature-based approach.

**Data Values**
The table lists the following specific configurations and their corresponding results:
*   **80% MASK, 10% SAME, 10% RND**: MNLI Fine-tune = 84.2; NER Fine-tune = 95.4; NER Feature-based = 94.9.
*   **100% MASK, 0% SAME, 0% RND**: MNLI Fine-tune = 84.3; NER Fine-tune = 94.9; NER Feature-based = 94.0.
*   **80% MASK, 0% SAME, 20% RND**: MNLI Fine-tune = 84.1; NER Fine-tune = 95.2; NER Feature-based = 94.6.
*   **80% MASK, 20% SAME, 0% RND**: MNLI Fine-tune = 84.4; NER Fine-tune = 95.2; NER Feature-based = 94.7.
*   **0% MASK, 20% SAME, 80% RND**: MNLI Fine-tune = 83.7; NER Fine-tune = 94.8; NER Feature-based = 94.6.
*   **0% MASK, 0% SAME, 100% RND**: MNLI Fine-tune = 83.6; NER Fine-tune = 94.9; NER Feature-based = 94.6.

---

## WF1

### Original table

**Estimated impact on wellbeing of flooding incidents**

| Incident type | Water flooding (internal) | Internal sewer flooding (domestic) | External sewer flooding |
| --- | --- | --- | --- |
| Wellbeing coefficient estimate ß2 | -0.273 (3 months duration) | -0.508 (6 months duration) | -0.041 |

From Table 5, page 21.

### Description

The content presents an applied example from Box 8 of the "Wellbeing guidance for appraisal: supplementary Green Book guidance" (HM Treasury, July 2021), illustrating how to arrive at robust estimates of monetised wellbeing impacts. It specifically details a study commissioned by Anglian Water for the 2019 Price Review, titled *Valuation of the impact of roadworks and flooding using the Wellbeing Valuation method* (2018).

The text describes the methodology used to estimate the impact of flooding and roadworks on customers' subjective wellbeing. This involved merging data from the Office for National Statistics (ONS) Annual Population Survey with records of actual flooding and roadwork incidents experienced by Anglian Water customers. A multivariate ordinary least squares regression was conducted to compare the wellbeing of affected customers against a control group that did not experience these incidents. The results indicated that all types of flooding incidents had a negative impact on wellbeing, with internal sewer flooding causing the largest negative effect.

The content explains that these wellbeing impacts were converted into monetary values using a three-stage approach (referencing Fujiwara, 2013), which utilized estimates of the impact of income changes on wellbeing. The text notes that further steps, as outlined in the Anglian Water paper, are required to convert these estimates into per-property values.

A table titled "Estimated impact on wellbeing of flooding incidents" provides specific quantitative data derived from Table 5, page 21 of the source study. It lists wellbeing coefficient estimates ($\beta_2$) for three types of water flooding incidents:
*   **Water flooding (internal):** A coefficient of -0.273, associated with a 3-month duration.
*   **Internal sewer flooding (domestic):** A coefficient of -0.508, associated with a 6-month duration.
*   **External sewer flooding:** A coefficient of -0.041.

---

## WF2

### Original table

**Estimated impact of flooding impacts in monetary terms (per property)**

| Incident type | Water flooding (internal) | Internal sewer flooding (domestic) | External sewer flooding |
| --- | --- | --- | --- |
| Estimated impact on wellbeing using WELLBY | £42,172 | £145,220 | £16,375 |
| Low – High range of WELLBY | (£33k-£52k) | (£112k-£179k) | (£13k-£20k) |
| Estimated impact on wellbeing using compensating surplus [1] | £47,226 | £180,501 | £17,751 |

Calculated using the life satisfaction effects from Table 5, page 21, and the monetisation approaches suggested in this guide

[1] additional sensitivity analysis for top end of range, demonstrating difference in approaches. Only recommended where life satisfaction coefficients are >0.5, i.e. only for Internal sewer flooding

### Description

This content presents an applied example from a 2018 study commissioned by Anglian Water for the 2019 Price Review, illustrating how to arrive at robust estimates of monetised wellbeing impacts related to flooding and roadworks. The text explains that the study used the Wellbeing Valuation approach to generate these estimates and employed a three-stage approach (referencing Fujiwara, 2013) to convert income change impacts into monetary values for flooding incidents.

The content addresses the methodological validity of the analysis, noting that while confounding factors may exist, the use of a 'natural experiment' focusing on specific geographic areas and timeframes provides greater confidence in causality than straightforward cross-sectional regression, particularly where randomised control trials are not feasible.

A table titled "Estimated impact of flooding impacts in monetary terms (per property)" details these financial estimates for three specific incident types:
*   **Water flooding (internal)**
*   **Internal sewer flooding (domestic)**
*   **External sewer flooding**

For each incident type, the table provides two primary metrics:
1.  **Estimated impact on wellbeing using WELLBY**: This includes a central estimate and a low-to-high range (e.g., for Internal sewer flooding, the range is £112k–£179k).
2.  **Estimated impact on wellbeing using compensating surplus**: A single monetary value per property.

A footnote clarifies that these calculations are based on life satisfaction effects from a referenced Table 5 (page 21) and monetisation approaches suggested in the guide. It further specifies that the compensating surplus figure for Internal sewer flooding includes an additional sensitivity analysis for the top end of the range, noting this approach is only recommended where life satisfaction coefficients exceed 0.5.

---

## WA1

### Original table

**Table A1.1: ONS4 - the national measures for subjective wellbeing in the UK**

| Next I would like to ask you four questions about your feelings on aspects of your life There are no right or wrong answers. For each of these questions I'd like you to give an answer on a scale of 0 to 10, where 0 is "not at all" and 10 is "completely". |  |
| --- | --- |
| Measure | Question |
| Life satisfaction | Overall, how satisfied are you with your life nowadays? |
| Worthwhile | Overall, to what extent do you feel that the things that you do in your life are worthwhile? |
| Happiness | Overall, how happy did you feel yesterday? |
| Anxiety | On a scale where 0 is "not at all anxious" and 10 is "completely anxious", overall how anxious did you feel yesterday? |

Source: ONS. Personal wellbeing frequently asked questions.

### Description

The provided text outlines methods for measuring adult wellbeing, specifically focusing on subjective measures as defined by the Office for National Statistics (ONS). It explains that combining different measurement approaches offers a more comprehensive understanding of wellbeing at individual, community, and national levels than using any single approach in isolation.

The content details the ONS’s concept of "personal wellbeing," which involves individuals evaluating their own lives. This evaluation covers three main areas: overall life satisfaction, the sense of meaning and purpose in one's life, and emotional states during a specific period.

To operationalize these concepts, the text presents **Table A1.1**, titled "ONS4 - the national measures for subjective wellbeing in the UK." This table lists four specific questions used to assess subjective wellbeing. For each question, respondents are asked to provide an answer on a scale of 0 to 10, where 0 represents "not at all" and 10 represents "completely." The four measures and their corresponding questions are:

1.  **Life satisfaction**: "Overall, how satisfied are you with your life nowadays?"
2.  **Worthwhile**: "Overall, to what extent do you feel that the things that you do in your life are worthwhile?"
3.  **Happiness**: "Overall, how happy did you feel yesterday?"
4.  **Anxiety**: "On a scale where 0 is 'not at all anxious' and 10 is 'completely anxious', overall how anxious did you feel yesterday?"

The source for these measures is cited as the ONS publication "Personal wellbeing frequently asked questions."

---

## CB2

### Original table

**Table B-2 Compressive strength results of concretes made by OPC 350kg/m3**

| S. No. | Ages of Concrete | Slump (mm) | Weigh t (g) | Unit Weight average kg/m3 | Crushing Load (KN) | Correction in KN | Corrected Crushing Load (KN) | Compressive Strength (N/mm2) | Average Compressive Strength (N/mm2) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 days | 65 | 8367 | 2479 | 483.13 | 15.82 | 499.0 | 22.2 | 20.7 |
| 2 |  |  | 8454 |  | 415.95 | 15.82 | 431.8 | 19.2 |  |
| 3 |  |  | 8364 |  | 447.62 | 15.82 | 463.4 | 20.6 |  |
| 1 | 7 days |  | 8489 | 2515 | 612.59 | 18.47 | 631.1 | 28.0 | 28.7 |
| 2 |  |  | 8495 |  | 672.12 | 18.47 | 690.6 | 30.7 |  |
| 3 |  |  | 8341 |  | 594.86 | 18.47 | 613.3 | 27.3 |  |
| 1 | 28 days |  | 8472 | 2510 | 858.58 | 29.47 | 888.1 | 39.5 | 38.1 |
| 2 |  |  | 8459 |  | 807.01 | 24.87 | 831.9 | 37.0 |  |
| 3 |  |  | 8436 |  | 824.95 | 24.87 | 849.8 | 37.8 |  |

### Description

The content presents **Table B-2**, titled "Compressive strength results of concretes made by OPC 350kg/m3," which is part of Appendix B concerning concrete ingredient proportions and compression test results. The table records experimental data for concrete specimens cured at three specific ages: 3 days, 7 days, and 28 days.

**Structure and Organization**
The table is organized into ten columns. For each curing age, data is provided for three individual specimens (listed under "S. No." as 1, 2, and 3). Several rows use `rowspan` attributes to indicate that certain values are constant across the three specimens within a specific age group:
*   **Slump:** The slump value is listed as 65 mm for all nine specimens.
*   **Unit Weight:** Average unit weights are provided for each age group (2479 kg/m³ for 3 days, 2515 kg/m³ for 7 days, and 2510 kg/m³ for 28 days).
*   **Average Compressive Strength:** A single average value is calculated for the three specimens within each age group.

**Columns and Data Meaning**
The columns contain the following information:
1.  **S. No.:** The serial number of the specific test specimen (1, 2, or 3).
2.  **Ages of Concrete:** The curing duration of the concrete sample (3 days, 7 days, or 28 days).
3.  **Slump (mm):** A measure of consistency, recorded as 65 mm for all samples.
4.  **Weight (g):** The mass of the individual concrete specimen in grams.
5.  **Unit Weight average kg/m³:** The calculated density of the concrete for that age group in kilograms per cubic meter.
6.  **Crushing Load (KN):** The initial load applied during the compression test, measured in kilonewtons.
7.  **Correction in KN:** A correction factor applied to the crushing load, measured in kilonewtons.
8.  **Corrected Crushing Load (KN):** The adjusted load value after applying the correction, measured in kilonewtons.
9.  **Compressive Strength (N/mm²):** The calculated compressive strength for each individual specimen, expressed in Newtons per square millimeter.
10. **Average Compressive Strength (N/mm²):** The mean compressive strength derived from the three specimens for that specific age group.

**Specific Data Points**
*   **3 Days:** The average compressive strength is 20.7 N/mm². Individual strengths range from 19.2 to 22.2 N/mm².
*   **7 Days:** The average compressive strength is 28.7 N/mm². Individual strengths range from 27.3 to 30.7 N/mm².
*   **28 Days:** The average compressive strength is 38.1 N/mm². Individual strengths range from 37.0 to 39.5 N/mm².

The title indicates that the Ordinary Portland Cement (OPC) content used in these concrete mixes was 350 kg/m³.

---

## CB3

### Original table

**Table B-3 Compressive strength results of concretes made by OPC 400kg/m3**

| S. No. | Ages Of Concrete | Slump (mm) | Weight (g) | Unit Weight average kg/m3 | Crushing Load (KN) | Correction in KN | Corrected Crushing Load (KN) | Compressive Strength (N/mm2) | Average Compressive Strength (N/mm2) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 days | 77 | 8439 | 2500 | 545.22 | 18.47 | 563.7 | 25.1 | 24.6 |
| 2 |  |  | 8409 |  | 541.01 | 18.47 | 559.5 | 24.9 |  |
| 3 |  |  | 8407 |  | 520.25 | 15.82 | 536.1 | 23.8 |  |
| 1 | 7 days |  | 8477 | 2512 | 799.90 | 32.10 | 832.0 | 37.0 | 36.3 |
| 2 |  |  | 8397 |  | 807.71 | 24.87 | 832.6 | 37.0 |  |
| 3 |  |  | 8444 |  | 760.87 | 24.87 | 785.7 | 34.9 |  |
| 1 | 28 days |  | 8433 | 2499 | 1030.49 | 32.10 | 1062.6 | 47.2 | 46.3 |
| 2 |  |  | 8417 |  | 959.46 | 32.97 | 992.4 | 44.1 |  |
| 3 |  |  | 8448 |  | 1035.34 | 32.97 | 1068.3 | 47.5 |  |

### Description

The content presents **Table B-3**, titled "Compressive strength results of concretes made by OPC 400kg/m3," which is part of Appendix B concerning concrete ingredient proportions and compression test results. The table records experimental data for concrete specimens cured with Ordinary Portland Cement (OPC) at a dosage of 400 kg per cubic meter.

The data is organized into three main sections based on the **Ages Of Concrete**: 3 days, 7 days, and 28 days. For each age, three individual test samples are listed (identified by S. No. 1, 2, and 3). The table includes the following columns for each sample:

*   **Slump (mm):** A measure of concrete consistency. The value is constant at 77 mm across all tested ages.
*   **Weight (g):** The mass of the individual concrete specimen in grams.
*   **Unit Weight average kg/m3:** The calculated density of the concrete in kilograms per cubic meter. This value varies slightly by age group: approximately 2500 for 3 days, 2512 for 7 days, and 2499 for 28 days.
*   **Crushing Load (KN):** The initial load applied during the compression test in kilonewtons.
*   **Correction in KN:** A correction factor applied to the crushing load in kilonewtons.
*   **Corrected Crushing Load (KN):** The adjusted load value after applying the correction, expressed in kilonewtons.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for each individual specimen in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm2):** The mean compressive strength for the three samples within each age group.

The table shows that as the curing age increases from 3 days to 28 days, both the Corrected Crushing Load and the Average Compressive Strength increase. Specifically, the average compressive strength rises from 24.6 N/mm² at 3 days, to 36.3 N/mm² at 7 days, and finally to 46.3 N/mm² at 28 days.

---

## CB5

### Original table

**Table B-5 Compressive strength results concretes made by PPC 350kg/m3 with Superplasticizer 1.3%**

| S. No. | Ages of Concrete | Slump (mm) | Weight (g) | Unit Weight average in kg/m3 | Crushing Load (KN) | Correction in KN | Corrected Crushing Load (KN) | Compressive Strength (N/mm2) | Average Compressive Strength (N/mm2) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 days | 75 | 8335 | 2470 | 498.24 | 15.82 | 514.1 | 22.8 | 22.0 |
| 2 |  |  | 8355 |  | 506.21 | 15.82 | 522.0 | 23.2 |  |
| 3 |  |  | 8435 |  | 433.82 | 15.82 | 449.6 | 20.0 |  |
| 1 | 7 days |  | 8374 | 2481 | 748.20 | 24.87 | 773.1 | 34.4 | 33.6 |
| 2 |  |  | 8314 |  | 716.00 | 24.87 | 740.9 | 32.9 |  |
| 3 |  |  | 8346 |  | 726.94 | 24.87 | 751.8 | 33.4 |  |
| 1 | 28 days |  | 8342 | 2472 | 818.54 | 24.87 | 843.4 | 37.5 | 37.9 |
| 2 |  |  | 8460 |  | 812.03 | 24.87 | 836.9 | 37.2 |  |
| 3 |  |  | 8385 |  | 846.30 | 29.40 | 875.7 | 38.9 |  |

### Description

The content presents **Table B-5**, which documents the compressive strength results for concrete specimens made with Portland Pozzolana Cement (PPC) at a dosage of 350 kg/m³ and Superplasticizer 1.3%. The table is organized by the age of the concrete, specifically recording data for specimens tested at **3 days**, **7 days**, and **28 days**.

For each age group, three individual specimen results are listed (identified by serial numbers 1, 2, and 3). The table includes the following columns:

*   **S. No.:** Serial number identifying the specific specimen within an age group.
*   **Ages of Concrete:** The curing duration before testing (3, 7, or 28 days).
*   **Slump (mm):** A measure of concrete consistency. The value is listed as **75 mm** for all specimens in this table.
*   **Weight (g):** The mass of the individual concrete specimen in grams.
*   **Unit Weight average in kg/m3:** The calculated density of the concrete, averaged across the three specimens for each age group (values range from 2470 to 2481 kg/m³).
*   **Crushing Load (KN):** The initial load applied during the compression test, measured in kilonewtons.
*   **Correction in KN:** A correction factor applied to the crushing load, measured in kilonewtons.
*   **Corrected Crushing Load (KN):** The final load value after applying the correction, measured in kilonewtons.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for each individual specimen, measured in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm2):** The mean compressive strength derived from the three specimens for each specific age group.

The data shows that as the concrete ages from 3 to 28 days, both the corrected crushing load and the average compressive strength increase. Specifically, the average compressive strength rises from **22.0 N/mm²** at 3 days, to **33.6 N/mm²** at 7 days, and finally to **37.9 N/mm²** at 28 days.

---

## CB8

### Original table

**Table B-8 Compressive strength results of concretes made by PPC 350 kg/m3 without superplasticizer**

| S. No. | Ages of Concrete | Slump (mm) | Weight (g) | Unit Weight average kg/m3 | Crushing Load (KN) | Correctio n load in KN | Correction Crushing Load (KN) | Compressive Strength (N/mm2) | Average Compressive Strength (N/mm2) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 days | 65 | 8302 | 2460 | 311.74 | 7.97 | 319.7 | 14.2 | 15.3 |
| 2 |  |  | 8300 |  | 353.28 | 7.97 | 361.3 | 16.1 |  |
| 3 |  |  | 8350 |  | 341.33 | 7.97 | 349.3 | 15.5 |  |
| 1 | 7 days |  | 8358 | 2476 | 493.97 | 15.82 | 509.8 | 22.7 | 22.7 |
| 2 |  |  | 8285 |  | 485.42 | 15.82 | 501.2 | 22.3 |  |
| 3 |  |  | 8280 |  | 507.47 | 15.82 | 523.3 | 23.3 |  |
| 1 | 28 days |  | 8436 | 2500 | 618.02 | 18.47 | 636.5 | 28.3 | 27.7 |
| 2 |  |  | 8287 |  | 586.03 | 18.47 | 604.5 | 26.9 |  |
| 3 |  |  | 8366 |  | 609.96 | 18.47 | 628.4 | 27.9 |  |

### Description

The content presents **Table B-8**, which records the compressive strength results for concrete specimens prepared using Portland Pozzolana Cement (PPC) at a dosage of 350 kg/m³, without the addition of superplasticizer. The table is organized by the age of the concrete at the time of testing, specifically covering three curing periods: 3 days, 7 days, and 28 days.

For each age group, data from three individual specimens (labeled S. No. 1, 2, and 3) are listed. The table includes the following columns for each specimen:
*   **Ages of Concrete:** The curing duration (3, 7, or 28 days).
*   **Slump (mm):** A measure of consistency, recorded as 65 mm for all specimens in this table.
*   **Weight (g):** The mass of the specimen in grams.
*   **Unit Weight average kg/m³:** The density of the concrete, with specific values provided for each age group (2460 kg/m³ for 3 days, 2476 kg/m³ for 7 days, and 2500 kg/m³ for 28 days).
*   **Crushing Load (KN):** The initial load applied during the test in kilonewtons.
*   **Correction load in KN:** A correction factor applied to the load.
*   **Correction Crushing Load (KN):** The adjusted crushing load after applying the correction.
*   **Compressive Strength (N/mm²):** The calculated compressive strength for each individual specimen in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm²):** The mean compressive strength for the three specimens within each age group.

The data shows that as the curing age increases from 3 to 28 days, both the unit weight and the average compressive strength of the concrete increase. Specifically, the average compressive strength rises from 15.3 N/mm² at 3 days, to 22.7 N/mm² at 7 days, and finally to 27.7 N/mm² at 28 days.

---

## PGS

### Original table

**Permitted general situations**

| Item | Column 1 Kind of entity | Column 2 Item applies to | Column 3 Condition(s) |
| --- | --- | --- | --- |
| 1 | APP entity | (a) personal information; or (b) a government related identifier. | (a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and (b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety. |
| 2 | APP entity | (a) personal information; or (b) a government related identifier. | (a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and (b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter. |
| 3 | APP entity | Personal information | (a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and (b) the collection, use or disclosure complies with the rules made under subsection (2). |
| 4 | APP entity | Personal information | The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim. |
| 5 | APP entity | Personal information | The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process. |
| 6 | Agency | Personal information | The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities. |
| 7 | Defence Force | Personal information | The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories: (a) war or warlike operations; (b) peacekeeping or peace enforcement; (c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief. |

### Description

The content outlines "Permitted general situations" under which entities may collect, use, or disclose personal information. It is organized as a table with four columns: Item number, Kind of entity (Column 1), what the item applies to (Column 2), and Condition(s) (Column 3). The preceding text establishes that these permissions apply when an entity matches the kind in Column 1, the information matches Column 2, and the conditions in Column 3 are satisfied.

The table lists seven specific items:

*   **Item 1:** Applies to **APP entities** regarding personal information or government-related identifiers. Conditions require it to be unreasonable or impracticable to obtain consent, and the entity must reasonably believe the action is necessary to lessen or prevent a serious threat to life, health, safety, or public health/safety.
*   **Item 2:** Applies to **APP entities** regarding personal information or government-related identifiers. Conditions require the entity to suspect unlawful activity or serious misconduct related to its functions and to reasonably believe the action is necessary to take appropriate action regarding that matter.
*   **Item 3:** Applies to **APP entities** regarding personal information. Conditions require the entity to reasonably believe the action is reasonably necessary to assist another APP entity, body, or person in locating a missing person, and that the action complies with rules made by the Commissioner under subsection (2).
*   **Item 4:** Applies to **APP entities** regarding personal information. The condition is that the action is reasonably necessary for the establishment, exercise, or defense of a legal or equitable claim.
*   **Item 5:** Applies to **APP entities** regarding personal information. The condition is that the action is reasonably necessary for the purposes of a confidential alternative dispute resolution process.
*   **Item 6:** Applies to **Agencies** regarding personal information. The condition is that the entity reasonably believes the action is necessary for its diplomatic or consular functions or activities.
*   **Item 7:** Applies to the **Defence Force** regarding personal information. The condition is that the entity reasonably believes the action is necessary for war/warlike operations, peacekeeping/peace enforcement, or civil aid/humanitarian assistance/medical/civil emergency/disaster relief occurring outside Australia and external Territories.

The text following the table notes that the Commissioner may make rules via legislative instrument relating to the collection, use, or disclosure of personal information for the purposes of Item 3.

---

## PRP

### Original table

**Retention period**

| Item | If the credit information is ... | the retention period for the information is ... |
| --- | --- | --- |
| 1 | consumer credit liability information | the period of 2 years that starts on the day on which the consumer credit to which the information relates is terminated or otherwise ceases to be in force. |
| 2 | repayment history information | the period of 2 years that starts on the day on which the monthly payment to which the information relates is due and payable. |
| 2A | financial hardship information | the period of 1 year that starts on the day on which the monthly payment to which the information relates is due and payable. |
| 3 | information of a kind referred to in paragraph 6N(d) or (e) | the period of 5 years that starts on the day on which the information request to which the information relates is made. |
| 4 | default information | the period of 5 years that starts on the day on which the credit reporting body collects the information. |
| 5 | payment information | the period of 5 years that starts on the day on which the credit reporting body collects the default information to which the payment information relates. |
| 6 | new arrangement information within the meaning of subsection 6S(1) | the period of 2 years that starts on the day on which the credit reporting body collects the default information referred to in that subsection. |
| 7 | new arrangement information within the meaning of subsection 6S(2) | the period of 2 years that starts on the day on which the credit reporting body collects the information about the opinion referred to in that subsection. |
| 8 | court proceedings information | the period of 5 years that starts on the day on which the judgement to which the information relates is made or given. |
| 9 | information of a kind referred to in paragraph 6N(l) | the period of 7 years that starts on the day on which the credit reporting body collects the information. |

### Description

The content specifies the retention periods for various types of credit information held by a credit reporting body. It is organized as a table with three columns: "Item," "If the credit information is...," and "the retention period for the information is..." The table lists nine specific items, each corresponding to a distinct category of credit information and its associated duration for which it must be retained.

The terms and units are defined as follows:
*   **Item**: A numerical identifier (1 through 9) for each row in the table.
*   **Credit Information Categories**: Specific types of data, including consumer credit liability information, repayment history information, financial hardship information, information related to specific paragraphs (6N(d), (e), or (l)), default information, payment information, new arrangement information (under subsections 6S(1) and 6S(2)), and court proceedings information.
*   **Retention Period**: A duration measured in years (1, 2, 5, or 7 years). Each period starts on a specific trigger date relevant to the type of information:
    *   For consumer credit liability information, the period starts when the related consumer credit is terminated or ceases to be in force.
    *   For repayment history and financial hardship information, the period starts when the monthly payment is due and payable.
    *   For information referred to in paragraph 6N(d) or (e), the period starts when the information request is made.
    *   For default information, the period starts when the credit reporting body collects the information.
    *   For payment information, the period starts when the credit reporting body collects the related default information.
    *   For new arrangement information under subsection 6S(1), the period starts when the credit reporting body collects the related default information.
    *   For new arrangement information under subsection 6S(2), the period starts when the credit reporting body collects the information about the opinion referred to in that subsection.
    *   For court proceedings information, the period starts when the judgment is made or given.
    *   For information referred to in paragraph 6N(l), the period starts when the credit reporting body collects the information.

---

## MDS

### Original table

| Style | Syntax | Keyboard shortcut | Example | Output |
| --- | --- | --- | --- | --- |
| Bold | `** **` or `__ __`| <kbd>Command</kbd>+<kbd>B</kbd> (Mac) or <kbd>Ctrl</kbd>+<kbd>B</kbd> (Windows/Linux) | `**This is bold text**` | **This is bold text** |
| Italic | `* *` or `_ _`     | <kbd>Command</kbd>+<kbd>I</kbd> (Mac) or <kbd>Ctrl</kbd>+<kbd>I</kbd> (Windows/Linux) | `_This text is italicized_` | _This text is italicized_ |
| Strikethrough | `~~ ~~` or `~ ~` | None | `~~This was mistaken text~~` | ~~This was mistaken text~~ |
| Bold and nested italic | `** **` and `_ _` | None | `**This text is _extremely_ important**` | **This text is _extremely_ important** |
| All bold and italic | `*** ***` | None | `***All this text is important***` | ***All this text is important*** | | Subscript | `<sub> </sub>` | None | `This is a <sub>subscript</sub> text` | This is a <sub>subscript</sub> text |
| Superscript | `<sup> </sup>` | None | `This is a <sup>superscript</sup> text` | This is a <sup>superscript</sup> text |
| Underline | `<ins> </ins>` | None | `This is an <ins>underlined</ins> text` | This is an <ins>underlined</ins> text |

### Description

The content is a reference table detailing the Markdown syntax for applying various text styles, specifically within the context of GitHub documentation. It follows the section "Styling text" and precedes the section "Quoting text." The table lists eight distinct text formatting options: Bold, Italic, Strikethrough, Bold and nested italic, All bold and italic, Subscript, Superscript, and Underline.

For each style, the table provides four pieces of information across five columns:
1.  **Style**: The name of the text formatting effect.
2.  **Syntax**: The specific Markdown characters or HTML tags required to apply the style. For example, bold text uses `** **` or `__ __`, while subscript uses `<sub> </sub>` tags.
3.  **Keyboard shortcut**: The key combination used to apply the style in an editor. Bold and Italic have shortcuts for Mac (`Command+B/I`) and Windows/Linux (`Ctrl+B/I`). Strikethrough, nested styles, Subscript, Superscript, and Underline are listed as having "None."
4.  **Example**: A code snippet demonstrating the syntax in use (e.g., `**This is bold text**`).
5.  **Output**: The visual rendering of the example text, showing how it appears when formatted (e.g., **This is bold text**).

The notation uses backticks to denote code or raw syntax and HTML-like tags for subscript, superscript, and underline. Keyboard shortcuts are specified with platform distinctions between Mac and Windows/Linux where applicable.

---
