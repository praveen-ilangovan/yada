# Validation 009: the 15 real tables, inputs as YADA can assemble them during ingestion (describe-v4, qwen3.6:35b-a3b)

## BT1

### Original table

![BT1](BT1/table-1.png)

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

The provided content consists of a table and its associated caption from a research paper titled "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding." The section is labeled "4.1 GLUE" and presents performance results on the General Language Understanding Evaluation (GLUE) benchmark.

**Table Structure and Content**
The table, labeled **Table 1**, displays GLUE Test results scored by an evaluation server. It compares the performance of five different systems across nine specific natural language understanding tasks.

*   **Rows (Systems):** The table lists five models:
    *   Pre-OpenAI SOTA (State of the Art)
    *   BiLSTM+ELMo+Attn
    *   OpenAI GPT
    *   BERTBASE
    *   BERTLARGE

*   **Columns (Tasks):** The columns represent specific tasks from the GLUE benchmark. Below each task name is a number indicating the count of training examples for that dataset:
    *   **MNLI** (392k examples)
    *   **QQP** (363k examples)
    *   **QNLI** (108k examples)
    *   **SST-2** (67k examples)
    *   **CoLA** (8.5k examples)
    *   **STS-B** (5.7k examples)
    *   **MRPC** (3.5k examples)
    *   **RTE** (2.5k examples)
    *   **Average**

*   **Data Values:** The cells contain numerical scores representing the performance of each system on each task. For example, BERTLARGE achieves a score of 86.7/85.9 on MNLI and 82.1 in the Average column.

**Notation and Units**
The caption below the table clarifies how to interpret the data:

*   **Metrics:** The specific evaluation metric used varies by task:
    *   **F1 scores** are reported for QQP and MRPC.
    *   **Spearman correlations** are reported for STS-B.
    *   **Accuracy scores** are reported for all other tasks (MNLI, QNLI, SST-2, CoLA, RTE).
*   **Notation:** For the MNLI task, two numbers are provided separated by a slash (e.g., 86.7/85.9). The text below the table explains that the "Average" column in this table is slightly different from the official GLUE score because it excludes the problematic WNLI set.
*   **Exclusions:** The caption notes that entries using BERT as a component are excluded from the comparison to ensure a fair evaluation of the new models.

**Contextual Information**
The text surrounding the table explains the experimental setup:
*   **Fine-tuning:** The systems were fine-tuned on GLUE tasks using a batch size of 32 for 3 epochs.
*   **Hyperparameters:** Learning rates were selected from a set of options (5e-5, 4e-5, 3e-5, and 2e-5) based on the Dev set performance.
*   **BERTLARGE Specifics:** For BERTLARGE, random restarts were used to handle instability on small datasets.

---

## BT2

### Original table

![BT2](BT2/table-1.png)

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

The provided content is **Table 2** from the paper *"BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"* by Devlin et al. It presents performance results on the **SQuAD v1.1** dataset, a benchmark for machine reading comprehension where systems must identify answer spans within a given text passage.

The table is organized into three main sections comparing different system categories:
1.  **Top Leaderboard Systems (Dec 10th, 2018):** Lists the highest-ranking entries on the public SQuAD leaderboard at that time, including "Human" performance and top ensemble models like "#1 Ensemble - nlnet".
2.  **Published:** Lists results from previously published academic systems, such as "BiDAF+ELMo" and "R.M. Reader".
3.  **Ours:** Lists the authors' own proposed BERT-based systems, ranging from single models (`BERT_BASE`, `BERT_LARGE`) to ensembles and those augmented with external data (TriviaQA).

**Columns and Metrics:**
The table displays results for two evaluation phases: **Dev** (Development) and **Test**. For each phase, it reports two metrics:
*   **EM (Exact Match):** The percentage of predictions that exactly match the ground truth answer.
*   **F1:** A harmonic mean score measuring the overlap between the predicted answer and the ground truth.

**Notation and Terms:**
*   **BERT_BASE / BERT_LARGE:** Refers to the two sizes of the BERT model used (Base vs. Large).
*   **(Single) / (Ensemble):** Indicates whether the result comes from a single model or an ensemble of multiple models. The table caption notes that the BERT ensemble consists of 7 systems using different pre-training checkpoints and fine-tuning seeds.
*   **Sgl.+TriviaQA:** Refers to a system fine-tuned on SQuAD after being pre-trained on TriviaQA data.
*   **Ens.+TriviaQA:** Refers to an ensemble of BERT models that utilized TriviaQA data during training.

The table demonstrates that the authors' proposed BERT systems (specifically `BERT_LARGE` with TriviaQA augmentation) achieved state-of-the-art results, surpassing both previous published systems and the top leaderboard entries in both Exact Match and F1 scores.

---

## BT3

### Original table

![BT3](BT3/table-1.png)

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

The provided content is **Table 3** from the document titled *"BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"*. It presents performance results on the **SQuAD 2.0** dataset, which extends SQuAD v1.1 by including unanswerable questions.

### Structure and Organization
The table is organized into three main vertical sections:
1.  **Top Leaderboard Systems (Dec 10th, 2018):** Lists the top human performance and the leading single-system entries from the SQuAD leaderboard at that time.
2.  **Published:** Lists results from previously published systems.
3.  **Ours:** Lists the results achieved by the authors' proposed system ($BERT_{LARGE}$).

### Columns and Metrics
The table displays data across four columns:
*   **System:** Identifies the specific model or entry (e.g., Human, MIR-MRC, BERT).
*   **Dev EM:** The Exact Match score on the development set.
*   **Dev F1:** The F1 score on the development set.
*   **Test EM:** The Exact Match score on the test set.
*   **Test F1:** The F1 score on the test set.

### Content and Notation
*   **Human:** Represents human-level performance (86.3 Dev EM, 89.5 Test F1).
*   **#1 Single - MIR-MRC (F-Net):** The top-ranked single system on the leaderboard at the time, with a Test F1 of 78.0.
*   **#2 Single - nlnet:** The second-ranked single system, with a Test F1 of 77.1.
*   **unet (Ensemble):** A published ensemble system with a Test F1 of 74.9.
*   **SLQA+ (Single):** A published single system with a Test F1 of 74.4.
*   **$BERT_{LARGE}$ (Single):** The authors' proposed model, which achieved a Dev EM of 78.7 and a Test F1 of 83.1.

### Contextual Note
A footnote below the table states: *"Table 3: SQuAD 2.0 results. We exclude entries that use BERT as one of their components."* This indicates that the comparison is made against systems other than those already utilizing the BERT architecture.

---

## BT6

### Original table

![BT6](BT6/table-1.png)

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

The provided content consists of **Table 6** from a research paper titled *"BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding."* The table presents an ablation study regarding the impact of BERT model size on performance.

**Organization and Structure**
The table is organized into two main sections: "Hyperparams" (hyperparameters) on the left and "Dev Set Accuracy" on the right. It contains six rows of data, each representing a different configuration of the BERT model.

**Terms, Units, and Notation**
*   **Hyperparams:** This section defines the architectural dimensions of the models being tested using three specific notations:
    *   **#L:** The number of layers in the Transformer encoder.
    *   **#H:** The hidden size (dimensionality) of the model.
    *   **#A:** The number of attention heads.
*   **LM (ppl):** This column represents the "masked LM perplexity" of held-out training data. Perplexity is a measure of how well a probability model predicts a sample; lower values generally indicate better performance.
*   **Dev Set Accuracy:** This section lists performance metrics on specific downstream tasks:
    *   **MNLI-m:** Accuracy on the Matched set of the Multi-Genre Natural Language Inference dataset.
    *   **MRPC:** Accuracy on the Microsoft Research Paraphrase Corpus.
    *   **SST-2:** Accuracy on the Stanford Sentiment Treebank (binary classification).

**Content Summary**
The table details six specific model configurations, ranging from a small model with 3 layers and 768 hidden units to a large model with 24 layers and 1024 hidden units. As the number of layers (#L) increases from 3 to 24, the LM perplexity decreases (improves), and the accuracy on all three dev set tasks (MNLI-m, MRPC, SST-2) generally increases.

---

## BT8

### Original table

![BT8](BT8/table-1.png)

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

Based on the provided document and context, here is a description of Table 8:

**Overview**
Table 8 presents an ablation study evaluating the performance impact of different masking strategies used during the Masked Language Model (MLM) pre-training phase of BERT. The table compares results across various combinations of masking probabilities against standard development set metrics for Natural Language Inference (MNLI) and Named Entity Recognition (NER).

**Structure and Organization**
The table is divided into two main sections: "Masking Rates" on the left and "Dev Set Results" on the right.

*   **Masking Rates:** This section lists three columns representing the probability distribution of specific masking strategies applied to target tokens during pre-training:
    *   **MASK:** The percentage of times a target token is replaced with the `[MASK]` symbol.
    *   **SAME:** The percentage of times the target token is kept as is (unchanged).
    *   **RND:** The percentage of times the target token is replaced with a random token.

*   **Dev Set Results:** This section displays performance scores for two tasks, categorized by evaluation method:
    *   **MNLI:** Reported under "Fine-tune."
    *   **NER:** Reported under two sub-columns: "Fine-tune" and "Feature-based." The context notes that the feature-based approach involves concatenating the last 4 layers of BERT as features.

**Data Content**
The table contains seven rows of data, each representing a different configuration of masking probabilities (summing to 100%):

1.  **80% MASK / 10% SAME / 10% RND:** This is the standard strategy used in BERT. It yields scores of 84.2 for MNLI, 95.4 for NER Fine-tune, and 94.9 for NER Feature-based.
2.  **100% MASK / 0% SAME / 0% RND:** Using only the `[MASK]` strategy results in scores of 84.3 (MNLI), 94.9 (NER Fine-tune), and 94.0 (NER Feature-based).
3.  **80% MASK / 0% SAME / 20% RND:** Results are 84.1 (MNLI), 95.2 (NER Fine-tune), and 94.6 (NER Feature-based).
4.  **80% MASK / 20% SAME / 0% RND:** Results are 84.4 (MNLI), 95.2 (NER Fine-tune), and 94.7 (NER Feature-based).
5.  **0% MASK / 20% SAME / 80% RND:** Results are 83.7 (MNLI), 94.8 (NER Fine-tune), and 94.6 (NER Feature-based).
6.  **0% MASK / 0% SAME / 100% RND:** Using only the random token strategy results in scores of 83.6 (MNLI), 94.9 (NER Fine-tune), and 94.6 (NER Feature-based).

**Notation and Units**
*   **Percentages (%):** Used to denote the probability rates for masking strategies.
*   **Numerical Scores:** The values in the "Dev Set Results" section are raw scores (likely accuracy or F1, though units are not explicitly defined in the table headers) representing model performance on the development sets.

---

## WF1

### Original table

![WF1](WF1/table-1.png)

**Estimated impact on wellbeing of flooding incidents**

| Incident type | Water flooding (internal) | Internal sewer flooding (domestic) | External sewer flooding |
| --- | --- | --- | --- |
| Wellbeing coefficient estimate ß2 | -0.273 (3 months duration) | -0.508 (6 months duration) | -0.041 |

From Table 5, page 21.

### Description

The provided content is a table titled **"Estimated impact on wellbeing of flooding incidents"**. It presents specific statistical estimates regarding how different types of flooding affect human wellbeing, specifically measured as life satisfaction.

**Structure and Content:**
The table consists of two rows and four columns:

*   **Row 1 (Headers):** Identifies the categories being compared. The first column is labeled "Incident type," followed by three specific types of flooding:
    *   Water flooding (internal)
    *   Internal sewer flooding (domestic)
    *   External sewer flooding
*   **Row 2 (Data):** Labeled "Wellbeing coefficient estimate $\beta$2." This row contains the numerical values associated with each incident type.

**Specific Data Points:**
*   **Water flooding (internal):** The coefficient is **-0.273**, with a note indicating a **(3 months duration)**.
*   **Internal sewer flooding (domestic):** The coefficient is **-0.508**, with a note indicating a **(6 months duration)**.
*   **External sewer flooding:** The coefficient is **-0.041**.

**Terms and Notation:**
*   **Incident type:** Refers to the specific category of flooding event experienced by individuals.
*   **Wellbeing coefficient estimate $\beta$2:** Represents the calculated statistical impact on life satisfaction resulting from the incident. The negative values indicate a reduction in wellbeing.
*   **Duration:** The text within parentheses next to the coefficients specifies the time period over which the estimated impact is sustained (e.g., 3 months or 6 months).

---

## WF2

### Original table

![WF2](WF2/table-1.png)

**Estimated impact of flooding impacts in monetary terms (per property)**

| Incident type | Water flooding (internal) | Internal sewer flooding (domestic) | External sewer flooding |
| --- | --- | --- | --- |
| Estimated impact on wellbeing using WELLBY | £42,172 | £145,220 | £16,375 |
| Low – High range of WELLBY | (£33k-£52k) | (£112k-£179k) | (£13k-£20k) |
| Estimated impact on wellbeing using compensating surplus [1] | £47,226 | £180,501 | £17,751 |

Calculated using the life satisfaction effects from Table 5, page 21, and the monetisation approaches suggested in this guide

[1] additional sensitivity analysis for top end of range, demonstrating difference in approaches. Only recommended where life satisfaction coefficients are >0.5, i.e. only for Internal sewer flooding

### Description

The provided content is a data table titled **"Estimated impact of flooding impacts in monetary terms (per property)"**. It presents financial estimates regarding the negative effects of three specific types of flooding incidents on individuals.

**Structure and Organization:**
The table is organized into four columns and four rows:
*   **Column 1 (Incident type):** Lists the metrics used to calculate the impact.
*   **Columns 2–4 (Flooding Types):** Categorizes the data by specific incident types:
    *   Water flooding (internal)
    *   Internal sewer flooding (domestic)
    *   External sewer flooding

**Content and Terms:**
The table displays monetary values in British Pounds (£) representing the estimated cost to wellbeing for each property. The rows define the methodology used to derive these figures:

1.  **Estimated impact on wellbeing using WELLBY:** This row provides a single point estimate for each flooding type.
    *   *WELLBY* is defined in the surrounding text as "wellbeing adjusted life year," representing a one-point change in life satisfaction for one year. The standard value used for calculation is £13,000 (with a range of £10,000 to £16,000).
2.  **Low – High range of WELLBY:** This row provides the sensitivity range for the estimates above, reflecting the low and high values of the standard unit (£10k–£16k). The notation uses 'k' to denote thousands (e.g., £33k is £33,000).
3.  **Estimated impact on wellbeing using compensating surplus:** This row provides a second set of point estimates derived from a different monetization approach called "compensating surplus." A footnote [1] indicates this method is recommended only for cases where life satisfaction coefficients are greater than 0.5, specifically noting its application to internal sewer flooding.

**Data Summary:**
*   **Water flooding (internal):** Ranges from £33k–£52k (WELLBY) and £47,226 (Compensating surplus).
*   **Internal sewer flooding (domestic):** Shows the highest impact, ranging from £112k–£179k (WELLBY) and £180,501 (Compensating surplus).
*   **External sewer flooding:** Ranges from £13k–£20k (WELLBY) and £17,751 (Compensating surplus).

---

## WA1

### Original table

![WA1](WA1/table-1.png)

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

The provided content is a table from an official document titled "Annex 1 - Measuring wellbeing," specifically labeled as **Table A1.1**. It outlines the **ONS4**, which are defined as the national measures for subjective wellbeing in the UK.

**Structure and Organization:**
The content is organized into a two-column table with the headers **"Measure"** and **"Question."** The table lists four specific metrics used to assess wellbeing, detailing the exact phrasing of the survey questions associated with each metric.

**Content and Terminology:**
The text introduces the measurement scale before presenting the table:
*   **Scale:** A numerical range from **0 to 10**.
*   **Definitions:** The text defines **0** as "not at all" and **10** as "completely."

The table details the following four measures:

1.  **Life satisfaction:**
    *   **Question:** "Overall, how satisfied are you with your life nowadays?"
2.  **Worthwhile:**
    *   **Question:** "Overall, to what extent do you feel that the things that you do in your life are worthwhile?"
3.  **Happiness:**
    *   **Question:** "Overall, how happy did you feel yesterday?"
4.  **Anxiety:**
    *   **Question:** The text begins with "On a scale where 0 is 'not at all anxious' and 10 is" but cuts off before completing the sentence or listing the full question.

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

The content in Appendix B of document-006.docx presents data regarding concrete mix design and the resulting compressive strength tests. The section is organized around a specific sample format (Table B-1) intended for use with an Excel-based ACI method of mix design, followed by a series of tables (B-2 through B-10) that report compressive strength results for concretes made with varying amounts of Ordinary Portland Cement (OPC) or Portland Pozzolana Cement (PPC), and with or without superplasticizer.

The provided HTML table corresponds to the sample format described in Table B-1. It displays raw data and calculated values for concrete samples tested at specific ages. The table is structured with columns representing:
*   **S. No.:** Sample serial number.
*   **Ages of Concrete:** The curing duration before testing, specifically 3 days, 7 days, and 28 days.
*   **Slump (mm):** A measure of concrete consistency, listed as 65 mm for the samples shown.
*   **Weight (g):** The mass of individual test specimens.
*   **Unit Weight average kg/m3:** The average density of the concrete, with values such as 2479, 2515, and 2510 kg/m3 listed for different age groups.
*   **Crushing Load (KN):** The initial load applied during testing.
*   **Correction in KN:** A correction factor applied to the crushing load.
*   **Corrected Crushing Load (KN):** The adjusted load value after applying the correction.
*   **Compressive Strength (N/mm2):** The calculated strength for individual specimens.
*   **Average Compressive Strength (N/mm2):** The mean strength for each age group, with values such as 20.7, 28.7, and 38.1 N/mm2 listed.

The text surrounding the table indicates that subsequent tables in this appendix detail compressive strength results for concretes made with OPC at cement contents of 350 kg/m³, 400 kg/m³, and 470 kg/m³ (Tables B-2 to B-4). It further lists results for concretes made with PPC at the same cement contents (350, 400, and 470 kg/m³), categorized by the inclusion of 1.3% superplasticizer (Tables B-5 to B-7) or the absence of superplasticizer (Tables B-8 to B-10).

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

The content in Appendix B of document-006.docx presents data related to concrete mix design and testing. The section is titled "CONCRETE INGRIDIENTS PROPORTION AND COMPRESSION TEST RESULT" and includes a reference to Table B-1, which describes the sample format for data and steps required when proportioning ingredients using the ACI method of mix design via an XLS file.

The text lists Tables B-2 through B-10, which report compressive strength results for concretes made with different types and amounts of cementitious materials:
*   **Tables B-2 to B-4** cover concretes made with Ordinary Portland Cement (OPC) at 350 kg/m³, 400 kg/m³, and 470 kg/m³ respectively.
*   **Tables B-5 to B-7** cover concretes made with Pozzolana Portland Cement (PPC) at 350 kg/m³, 400 kg/m³, and 470 kg/m³, all containing 1.3% Superplasticizer.
*   **Tables B-8 to B-10** cover concretes made with PPC at 350 kg/m³, 400 kg/m³, and 470 kg/m³ without the use of superplasticizer.

The provided HTML table displays specific test data for a concrete sample. The table columns are defined as follows:
*   **S. No.:** Serial number (1, 2, or 3).
*   **Ages Of Concrete:** The curing age of the concrete samples, listed as 3 days, 7 days, and 28 days.
*   **Slump (mm):** A measure of consistency, recorded as 77 mm for all samples in this table.
*   **Weight (g):** The weight of individual test specimens.
*   **Unit Weight average kg/m3:** The average unit weight of the concrete, with values such as 2500, 2512, and 2499 kg/m³ shown for different age groups.
*   **Crushing Load (KN):** The initial load applied during testing in kilonewtons.
*   **Correction in KN:** A correction factor applied to the crushing load.
*   **Corrected Crushing Load (KN):** The adjusted load value after applying the correction.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for individual specimens.
*   **Average Compressive Strength (N/mm2):** The average compressive strength for each age group, with values such as 24.6, 36.3, and 46.3 N/mm² shown.

The table rows are grouped by the age of the concrete (3 days, 7 days, and 28 days), with three serial numbers corresponding to individual test specimens within each age group.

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

The content in Appendix B of document-006.docx presents data regarding concrete ingredients, proportioning methods, and the results of compression tests on various concrete mixes. The section is organized through a series of tables (B-1 through B-10) that list sample formats, procedural steps for mix design using an Excel-based ACI method, and specific compressive strength outcomes for concretes made with different types and quantities of cementing materials, as well as varying conditions regarding superplasticizers.

The text preceding the table lists Table B-1, which serves as a sample format for data and steps in proportioning ingredients using the ACI method of mix design. Tables B-2 through B-5 detail compressive strength results for concretes made with Ordinary Portland Cement (OPC) at 350 kg/m³, 400 kg/m³, and 470 kg/m³, as well as Portland Pozzolana Cement (PPC) at 350 kg/m³ with 1.3% superplasticizer. The text following the table lists Tables B-6 through B-10, which provide compressive strength results for PPC concretes at 400 kg/m³ and 470 kg/m³ with 1.3% superplasticizer, and PPC concretes at 350 kg/m³, 400 kg/m³, and 470 kg/m³ without superplasticizer.

The HTML table provides specific test data for a concrete sample. The columns are defined as follows:
*   **S. No.:** Serial number of the test specimen.
*   **Ages of Concrete:** The curing age of the concrete at the time of testing, measured in days (3 days, 7 days, and 28 days).
*   **Slump (mm):** A measure of consistency, listed as 75 mm for all specimens in this table.
*   **Weight (g):** The weight of the individual test specimen in grams.
*   **Unit Weight average in kg/m3:** The average unit weight of the concrete in kilograms per cubic meter.
*   **Crushing Load (KN):** The load applied during the test in kilonewtons.
*   **Correction in KN:** A correction factor applied to the crushing load in kilonewtons.
*   **Corrected Crushing Load (KN):** The adjusted load value in kilonewtons after applying the correction.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for each individual specimen in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm2):** The average compressive strength for the group of specimens at a specific age, also in Newtons per square millimeter.

The table data is grouped by the age of the concrete:
*   For **3 days** age, three specimens are listed with weights ranging from 8335 g to 8435 g, unit weights averaging 2470 kg/m³, and an average compressive strength of 22.0 N/mm².
*   For **7 days** age, three specimens are listed with weights ranging from 8314 g to 8374 g, unit weights averaging 2481 kg/m³, and an average compressive strength of 33.6 N/mm².
*   For **28 days** age, three specimens are listed with weights ranging from 8342 g to 8460 g, unit weights averaging 2472 kg/m³, and an average compressive strength of 37.9 N/mm².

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

The content constitutes Appendix B of a document, specifically focusing on concrete ingredients, their proportions, and the results of compression tests. It is organized into two main parts: a list of table titles describing various concrete mix compositions and a sample data table illustrating the calculation steps for these properties.

**Table Titles and Scope**
The text preceding and following the HTML table lists ten tables (Table B-1 through Table B-10). These titles indicate that the document contains data regarding:
*   **Mix Design Method:** The use of the "xls ACI method" for proportioning ingredients (Table B-1).
*   **Cement Types and Quantities:** Results for concretes made with Ordinary Portland Cement (OPC) at 350, 400, and 470 kg/m³ (Tables B-2 to B-4), and Pul Pozzolana Cement (PPC) at the same quantities (Tables B-5 to B-10).
*   **Additives:** Specific distinctions are made for PPC mixes containing Superplasticizer at 1.3% concentration (Tables B-5 to B-7) versus those without superplasticizer (Tables B-8 to B-10).

**Sample Data Table Structure and Notation**
The HTML table provides a sample format for recording data, labeled as "Table B-1 Sample format required." It contains ten columns representing specific measurements and calculations:

1.  **S. No.:** Serial number identifying individual test samples (numbered 1, 2, 3 within each age group).
2.  **Ages of Concrete:** The curing duration of the concrete sample at the time of testing, specified as "3 days," "7 days," or "28 days."
3.  **Slump (mm):** A measure of concrete consistency. In this sample, the value is consistently 65 mm across all tested ages.
4.  **Weight (g):** The mass of the individual concrete specimen in grams.
5.  **Unit Weight average kg/m3:** The calculated density of the concrete in kilograms per cubic meter. This value varies by age group: 2460 for 3 days, 2476 for 7 days, and 2500 for 28 days.
6.  **Crushing Load (KN):** The initial load applied to the specimen during testing, measured in kilonewtons.
7.  **Correction load in KN:** A numerical value subtracted from or added to the crushing load; in this sample, it is consistently 7.97 for 3 days, 15.82 for 7 days, and 18.47 for 28 days.
8.  **Correction Crushing Load (KN):** The adjusted load value after applying the correction factor.
9.  **Compressive Strength (N/mm2):** The calculated compressive strength for each individual sample in Newtons per square millimeter.
10. **Average Compressive Strength (N/mm2):** The mean compressive strength for the group of three samples tested at that specific age.

**Data Organization**
The table groups data by curing age. For each age (3, 7, and 28 days), there are three rows corresponding to three separate samples (S. No. 1, 2, and 3). The "Ages of Concrete," "Slump," "Unit Weight average," and "Average Compressive Strength" columns use row spans (`rowspan`) to indicate that these values apply collectively to the three samples within that age group.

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

The content defines "permitted general situations" under which an APP entity may collect, use, or disclose personal information or a government-related identifier without standard consent requirements. It is organized into a statutory subsection and a corresponding table that specifies the applicable entities, the types of information covered, and the conditions that must be met for each situation.

**Structure and Organization**
The text consists of two main parts:
1.  **Subsection (1):** Establishes the legal framework, stating that a permitted general situation exists if three criteria are met:
    *   The entity is of a kind specified in Column 1 of the table.
    *   The information or identifier falls under the scope described in Column 2 of the table.
    *   The conditions in Column 3 of the table are satisfied.
2.  **Subsection (2):** Grants the Commissioner the authority to make legislative rules specifically for Item 3 of the table regarding the collection, use, or disclosure of personal information.

**Table Content: Permitted General Situations**
The table lists seven items, each defining a specific scenario where personal information or government-related identifiers may be handled under permitted general situations. The columns are defined as follows:
*   **Item:** The sequential number of the situation (1–7).
*   **Column 1 (Kind of entity):** Identifies the type of organization allowed to act under this item (e.g., APP entity, Agency, Defence Force).
*   **Column 2 (Item applies to):** Specifies whether the rules apply to "personal information," a "government related identifier," or both.
*   **Column 3 (Condition(s)):** Details the specific requirements that must be fulfilled for the situation to apply.

**Detailed Breakdown of Items**

*   **Item 1:** Applies to any **APP entity** regarding personal information or government-related identifiers. Conditions: It is unreasonable or impracticable to obtain consent, and the entity reasonably believes the action is necessary to lessen or prevent a serious threat to life, health, safety, or public health/safety.
*   **Item 2:** Applies to any **APP entity** regarding personal information or government-related identifiers. Conditions: The entity suspects unlawful activity or serious misconduct related to its functions, and reasonably believes the action is necessary to take appropriate action regarding that matter.
*   **Item 3:** Applies to any **APP entity** regarding personal information only. Conditions: The entity reasonably believes the action is reasonably necessary to assist another APP entity/body/person in locating a missing person, and complies with rules made under subsection (2).
*   **Item 4:** Applies to any **APP entity** regarding personal information only. Condition: The action is reasonably necessary for the establishment, exercise, or defense of a legal or equitable claim.
*   **Item 5:** Applies to any **APP entity** regarding personal information only. Condition: The action is reasonably necessary for the purposes of a confidential alternative dispute resolution process.
*   **Item 6:** Applies specifically to an **Agency** regarding personal information only. Condition: The entity reasonably believes the action is necessary for its diplomatic or consular functions or activities.
*   **Item 7:** Applies specifically to the **Defence Force** regarding personal information only. Condition: The entity reasonably believes the action is necessary for war/warlike operations, peacekeeping/enforcement, or civil aid/humanitarian/medical/disaster relief occurring outside Australia and external Territories.

**Key Terms and Notation**
*   **APP entity:** A term used in Column 1 to denote entities subject to Australian Privacy Principles.
*   **Government related identifier:** A specific category of data distinct from general personal information, referenced in Items 1 and 2.
*   **Personal information:** The primary type of data covered by Items 3 through 7.
*   **Reasonably believes / Reasonably necessary:** Standard legal thresholds used in Column 3 to assess the entity's justification for collecting, using, or disclosing information.
*   **Legislative instrument:** Refers to the formal mechanism by which the Commissioner creates rules under subsection (2).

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

The content defines the specific retention periods for various types of credit information held by a credit reporting body. It is organized as a table with three columns: "Item" (identifying the type of information), "If the credit information is..." (describing the category or condition of the information), and "the retention period for the information is..." (specifying the duration and start date).

The table lists nine items detailing these periods:

*   **Item 1:** For **consumer credit liability information**, the retention period is 2 years, starting from the day the related consumer credit is terminated or ceases to be in force.
*   **Item 2:** For **repayment history information**, the retention period is 2 years, starting from the day the related monthly payment was due and payable.
*   **Item 2A:** For **financial hardship information**, the retention period is 1 year, starting from the day the related monthly payment was due and payable.
*   **Item 3:** For information referred to in paragraph 6N(d) or (e), the retention period is 5 years, starting from the day the related information request was made.
*   **Item 4:** For **default information**, the retention period is 5 years, starting from the day the credit reporting body collected the information.
*   **Item 5:** For **payment information**, the retention period is 5 years, starting from the day the credit reporting body collected the default information to which the payment information relates.
*   **Item 6:** For **new arrangement information** (as defined in subsection 6S(1)), the retention period is 2 years, starting from the day the credit reporting body collected the related default information.
*   **Item 7:** For **new arrangement information** (as defined in subsection 6S(2)), the retention period is 2 years, starting from the day the credit reporting body collected the information regarding the opinion referred to in that subsection.
*   **Item 8:** For **court proceedings information**, the retention period is 5 years, starting from the day the related judgment was made or given.
*   **Item 9:** For information referred to in paragraph 6N(l), the retention period is 7 years, starting from the day the credit reporting body collected the information.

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

The content provides a reference guide for applying text styling in comment fields and `.md` files. It lists eight specific formatting styles: Bold, Italic, Strikethrough, Bold and nested italic, All bold and italic, Subscript, Superscript, and Underline.

For each style, the content presents a table row containing five columns of information:
1.  **Style**: The name of the text formatting effect.
2.  **Syntax**: The Markdown characters used to apply the style (e.g., `**` for bold, `<sub>` for subscript).
3.  **Keyboard shortcut**: The key combination required to trigger the style on Mac or Windows/Linux systems, where applicable. "None" is listed for styles without shortcuts.
4.  **Example**: A code snippet demonstrating the syntax in use.
5.  **Output**: The visual rendering of the example text after the syntax is applied.

The notation uses Markdown syntax within backticks to denote code or raw text, and HTML-like tags (e.g., `<sub>`, `<sup>`) for specific formatting types that rely on HTML elements. Keyboard shortcuts are specified using standard modifier keys (`Command` for Mac, `Ctrl` for Windows/Linux) combined with letter keys (`B`, `I`).

---
