# Validation 011: the 15 real tables (describe-v4, qwen3.6:35b-a3b; inputs in canonical block order)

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

The provided content describes the experimental evaluation of the **BERT** (Bidirectional Encoder Representations from Transformers) models on the **GLUE** (General Language Understanding Evaluation) benchmark. It details the methodology used for fine-tuning, presents performance results in a comparative table, and summarizes the findings regarding model efficacy and size.

### Methodology
The text outlines how the BERT models were adapted for the GLUE tasks:
*   **Input Representation:** Input sequences (single sentences or sentence pairs) are processed as described in previous sections of the document. The final hidden vector corresponding to the first input token, denoted as **[CLS]** ($C \in \mathbb{R}^H$), is used as the aggregate representation of the sequence.
*   **Fine-tuning Parameters:** New parameters introduced during fine-tuning are limited to classification layer weights ($W \in \mathbb{R}^{K \times H}$), where $K$ represents the number of labels for a specific task.
*   **Loss Function:** A standard classification loss is computed using the aggregate representation and the new weights: $\log(\text{softmax}(CW^T))$.
*   **Training Configuration:** The models are fine-tuned for 3 epochs with a batch size of 32. The learning rate is selected from a set of four options ($5e-5, 4e-5, 3e-5, 2e-5$) based on performance on the development (Dev) set.
*   **Stability Measures:** For the larger model (**BERTLARGE**), random restarts are employed to address instability on small datasets. This involves using the same pre-trained checkpoint but varying data shuffling and classifier layer initialization.

### Results (Table 1)
The content includes a table reporting GLUE Test results scored by the official evaluation server. The table compares **BERTBASE** and **BERTLARGE** against prior state-of-the-art systems (**Pre-OpenAI SOTA**, **BiLSTM+ELMo+Attn**, and **OpenAI GPT**) across nine specific tasks.

*   **Tasks and Metrics:**
    *   **MNLI (m/mm):** Matched/Mismatched accuracy.
    *   **QQP:** F1 scores.
    *   **QNLI:** Accuracy.
    *   **SST-2:** Accuracy.
    *   **CoLA:** Accuracy.
    *   **STS-B:** Spearman correlations.
    *   **MRPC:** F1 scores.
    *   **RTE:** Accuracy.
*   **Data Scale:** The number of training examples for each task is listed below the task name (e.g., MNLI has 392k examples; RTE has 2.5k).
*   **Scoring Note:** The "Average" column represents a slightly modified score that excludes the problematic WNLI set, differing from the official GLUE score calculation.

### Summary of Findings
The text summarizes the performance data presented in the table:
*   **Performance:** Both BERTBASE and BERTLARGE outperform all compared systems on all tasks.
*   **Improvement Margins:** The models achieved average accuracy improvements of 4.5% (BERTBASE) and 7.0% (BERTLARGE) over the prior state of the art.
*   **MNLI Results:** On the MNLI task, BERT achieved a 4.6% absolute accuracy improvement.
*   **Official Leaderboard:** As of the writing date, BERTLARGE scored 80.5 on the official GLUE leaderboard, compared to OpenAI GPT's score of 72.8.
*   **Model Size Impact:** BERTLARGE significantly outperforms BERTBASE across all tasks, with a particularly pronounced effect on tasks with limited training data.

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

The provided content describes the experimental setup and results for the Stanford Question Answering Dataset (SQuAD v1.1) within the context of the BERT model. It details the task definition, the specific input representations and mathematical formulas used to predict answer spans, the fine-tuning parameters, and a comparison of performance metrics against other systems.

**Task Definition and Input Representation**
The content defines SQuAD v1.1 as a dataset containing 100,000 crowd-sourced question/answer pairs derived from Wikipedia passages. The objective is to predict the specific text span within a passage that answers a given question.

To achieve this, the model represents the input question and passage as a single packed sequence. This representation utilizes two distinct embedding types:
*   **A embedding:** Used for the question tokens.
*   **B embedding:** Used for the passage tokens.

**Mathematical Formulation**
The text outlines the mechanism for identifying the answer span during fine-tuning:
*   **Vectors:** Two vectors are introduced, a start vector $S \in \mathbb{R}^H$ and an end vector $E \in \mathbb{R}^H$.
*   **Start Probability:** The probability ($P_i$) of word $i$ being the start of the answer is calculated using a dot product between the start vector $S$ and the token representation $T_i$, followed by a softmax over all words in the paragraph:
    $$P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$$
*   **End Probability:** An analogous formula is used for the end of the answer span.
*   **Span Scoring:** The score for a candidate span from position $i$ to $j$ is defined as $S \cdot T_i + E \cdot T_j$. The prediction is the maximum scoring span where $j \ge i$.
*   **Training Objective:** The objective function is the sum of the log-likelihoods of the correct start and end positions.

**Fine-Tuning Parameters**
The model is fine-tuned for 3 epochs using a learning rate of $5e^{-5}$ and a batch size of 32. To improve performance, the system employs data augmentation by fine-tuning on the TriviaQA dataset prior to fine-tuning on SQuAD.

**Performance Results (Table 2)**
The content includes Table 2, which compares the BERT model against "Top Leaderboard Systems" and "Published" systems. The table reports performance using two metrics: Exact Match (EM) and F1 score, evaluated on both Development (Dev) and Test sets.

*   **Human Performance:** Listed as a baseline with an EM of 82.3 and F1 of 91.2 on the Test set.
*   **Published Systems:** Includes results for BiDAF+ELMo (Single), R.M. Reader (Ensemble), and others.
*   **BERT Results ("Ours"):**
    *   **BERT$_{BASE}$ (Single):** Achieved 80.8 EM and 88.5 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Single):** Achieved 84.1 EM and 90.9 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Ensemble):** Achieved 85.8 EM and 91.8 F1 on the Dev set.
    *   **BERT$_{LARGE}$ (Sgl.+TriviaQA):** Achieved 84.2 EM and 91.1 F1 on the Dev set, and 85.1 EM and 91.8 F1 on the Test set.
    *   **BERT$_{LARGE}$ (Ens.+TriviaQA):** Achieved 86.2 EM and 92.2 F1 on the Dev set, and 87.4 EM and 93.2 F1 on the Test set.

The table caption notes that the BERT ensemble consists of 7 systems utilizing different pre-training checkpoints and fine-tuning seeds. The accompanying text highlights that the single BERT model outperforms top leaderboard ensembles in terms of F1 score, and that excluding TriviaQA data results in only a minor loss (0.1-0.4 F1).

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

The provided content describes the experimental setup and results for the BERT model on the Stanford Question Answering Dataset (SQuAD v1.1). It details the task definition, the specific input representation used to encode questions and passages, and the mathematical formulas employed to calculate the probability of answer spans during fine-tuning. The text also outlines the training hyperparameters and discusses data augmentation strategies involving the TriviaQA dataset.

The content includes a table (Table 3) presenting SQuAD 2.0 results, which compares the performance of the BERT model against human baselines, top leaderboard systems, and other published systems. The table is organized by system type and lists evaluation metrics for both development (Dev) and test sets.

**Key Terms, Units, and Notation:**

*   **SQuAD v1.1 / SQuAD 2.0:** Stanford Question Answering Dataset versions 1.1 and 2.0.
*   **Input Representation:** The model represents the input as a single packed sequence where the question uses "A embedding" and the passage uses "B embedding."
*   **Vectors:**
    *   $S \in R^H$: A start vector introduced during fine-tuning.
    *   $E \in R^H$: An end vector introduced during fine-tuning.
    *   $T_i$: The representation of word $i$.
*   **Formulas:**
    *   **Start Probability ($P_i$):** Computed as a dot product between the start vector $S$ and word representation $T_i$, followed by a softmax over all words in the paragraph. Formula: $P_i = \frac{e^{S \cdot T_i}}{\sum_j e^{S \cdot T_j}}$.
    *   **Span Score:** Defined as the sum of the dot products for the start and end positions: $S \cdot T_i + E \cdot T_j$.
*   **Training Parameters:**
    *   **Epochs:** 3.
    *   **Learning Rate:** 5e-5.
    *   **Batch Size:** 32.
*   **Metrics (in Table 3):**
    *   **EM:** Exact Match score.
    *   **F1:** F1 score.
*   **Systems Listed in Table 3:**
    *   **Human:** Human performance baseline.
    *   **Top Leaderboard Systems:** Specifically #1 Single (MIR-MRC) and #2 Single (nlnet).
    *   **Published Systems:** unet (Ensemble) and SLQA+ (Single).
    *   **Ours:** BERT_LARGE (Single).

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

The provided content describes an ablation study (Section 5.3) within a research paper regarding the **BERT** model. The section focuses on comparing two methods of applying pre-trained models to downstream tasks: the **fine-tuning approach** and the **feature-based approach**.

**Content Overview**
The text explains that while previous results in the document utilized fine-tuning (adding a classification layer and updating all parameters), this section investigates the feature-based approach. This method involves extracting fixed features from the pre-trained model without updating its parameters, which is noted as advantageous for tasks requiring specific architectures or for computational efficiency via pre-computation.

The study applies BERT to the **CoNLL-2003 Named Entity Recognition (NER)** task. The methodology includes:
*   Using a case-preserving WordPiece model with maximal document context.
*   Formulating the task as tagging without a Conditional Random Field (CRF) layer.
*   Using the representation of the first sub-token for classification.
*   For the feature-based approach, extracting activations from one or more layers to serve as input for a randomly initialized two-layer 768-dimensional BiLSTM.

**Table 6 Description**
The content includes **Table 6**, titled "Ablation over BERT model size." This table presents data correlating hyperparameters with performance metrics on the development set.

*   **Columns:**
    *   **#L**: The number of layers.
    *   **#H**: The hidden size.
    *   **#A**: The number of attention heads.
    *   **LM (ppl)**: The masked Language Model perplexity of held-out training data.
    *   **MNLI-m, MRPC, SST-2**: Accuracy scores on specific datasets.

*   **Rows:** The table lists five configurations ranging from a small model (#L=3) to the largest configuration used in the study (#L=24, #H=1024, #A=16). As the model size increases (e.g., from 3 layers to 24), the LM perplexity decreases (improves from 5.84 to 3.23), and accuracy scores generally increase across all listed tasks.

**Results Summary**
The text concludes by referencing **Table 7** (which is not included in the provided content). It states that BERT performs competitively with state-of-the-art methods using the feature-based approach. Specifically, concatenating token representations from the top four hidden layers resulted in performance only 0.3 F1 behind fine-tuning the entire model, demonstrating BERT's effectiveness for both approaches.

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

The provided content describes an ablation study (Table 8) evaluating the impact of different masking strategies used during the Masked Language Model (MLM) pre-training phase of BERT. The objective is to assess how these strategies affect performance on downstream tasks, specifically Natural Language Inference (MNLI) and Named Entity Recognition (NER).

**Organization and Structure**
The content consists of a textual introduction explaining the study's purpose, followed by Table 8, which presents quantitative results, and a concluding paragraph interpreting those results.

**Table 8: Ablation over different masking strategies**
The table is divided into two main sections: "Masking Rates" (probabilities) and "Dev Set Results" (performance metrics).

*   **Masking Rates:** The left side of the table lists three columns representing the probability distribution used to select a masking strategy for each target token during pre-training.
    *   **MASK:** The probability of replacing a token with the `[MASK]` symbol.
    *   **SAME:** The probability of keeping the token unchanged.
    *   **RND:** The probability of replacing the token with a random token.
    *   The rows represent different combinations of these probabilities (e.g., 80%, 10%, 10%).

*   **Dev Set Results:** The right side of the table displays performance scores on development sets for two tasks:
    *   **MNLI:** Reported under a single column labeled "Fine-tune."
    *   **NER:** Reported under two sub-columns: "Fine-tune" and "Feature-based."

**Terms, Units, and Notation**
*   **Masking Strategies:** The text defines the specific operations corresponding to the table headers:
    *   **MASK:** Replaces the target token with the `[MASK]` symbol.
    *   **SAME:** Keeps the target token as is.
    *   **RND:** Replaces the target token with another random token.
*   **Fine-tune vs. Feature-based:** The text distinguishes between two evaluation methods for NER:
    *   **Fine-tune:** Standard fine-tuning of the model parameters.
    *   **Feature-based:** A method where features are extracted from the model without updating weights. Specifically, the text notes that for this approach, "the last 4 layers of BERT" are concatenated to form the features.
*   **Numerical Values:** The numbers in the table represent performance scores (likely accuracy or F1 score, though units are not explicitly defined in the snippet) on the respective development sets.

**Summary of Findings Presented**
The text accompanying the table highlights three key observations derived from the data:
1.  Fine-tuning performance is robust across different masking strategies.
2.  Using only the `MASK` strategy (100% probability) results in poor performance for the feature-based NER approach, attributed to the mismatch between pre-training and fine-tuning stages.
3.  Using only the `RND` strategy performs significantly worse than the mixed strategy (80/10/10).

---

## WF1

### Original table

**Estimated impact on wellbeing of flooding incidents**

| Incident type | Water flooding (internal) | Internal sewer flooding (domestic) | External sewer flooding |
| --- | --- | --- | --- |
| Wellbeing coefficient estimate ß2 | -0.273 (3 months duration) | -0.508 (6 months duration) | -0.041 |

From Table 5, page 21.

### Description

The provided content outlines a methodology for **Social Cost Benefit Analysis (SCBA)** focused on monetizing the impact of specific events—specifically flooding and roadworks—on human wellbeing. It details how to convert subjective life satisfaction data into monetary values using a unit called the **WELLBY** (Wellbeing Adjusted Life Year).

**Monetization Methodology**
The text establishes a standard procedure for converting causal estimates of wellbeing effects into financial terms:
*   **Scale:** Wellbeing effects must be expressed on a 0 to 10 scale.
*   **Time Adjustment:** If an effect lasts less than one year, the impact is adjusted proportionally (e.g., a six-month effect is halved).
*   **Valuation Factor:** The change in life satisfaction is multiplied by **£13,000** to determine the monetary value. This figure represents the value of a "WELLBY" (a one-point change in life satisfaction for one year) in 2019 prices.
    *   A sensitivity range is provided: Low (£10,000) to High (£16,000).
*   **Symmetry:** The method assumes that losses and gains of the same magnitude are valued equally, though the text notes that evidence suggests losses may have a greater impact than gains.

**Example Calculation**
The content provides a worked example based on a Randomized Control Trial (RCT):
*   **Scenario:** A policy change results in an improvement of 0.2 points on the life satisfaction scale, sustained over 2 years.
*   **Calculation:** $0.2 \times £13,000 = £2,600$ per year.
*   **Range:** The estimated value ranges from £2,000 to £3,200 per year.

**Empirical Data on Flooding Impacts**
The text describes a study using data from the ONS Annual Population Survey merged with Anglian Water customer data to estimate the causal impact of flooding on wellbeing via multivariate regression. The results are presented in a table titled **"Estimated impact on wellbeing of flooding incidents,"** which lists the **Wellbeing coefficient estimate ($\beta_2$)** for three types of flooding:

| Incident type | Wellbeing coefficient estimate $\beta_2$ |
| :--- | :--- |
| Water flooding (internal) | -0.273 (3 months duration) |
| Internal sewer flooding (domestic) | -0.508 (6 months duration) |
| External sewer flooding | -0.041 |

**Methodological Context and Limitations**
*   **Conversion to Monetary Value:** The study used a "3-stage approach" (referencing Fujiwara, 2013) to convert these regression coefficients into monetary values per property.
*   **Causality:** The analysis relies on a "natural experiment" focusing on specific geographic areas and timeframes to establish causality, acknowledging that unobserved confounding factors may still exist.
*   **Comparison with Stated Preference:** The text notes that wellbeing valuations were compared with Stated Preference values (which use hypothetical scenarios). The wellbeing estimates were higher than the Stated Preference values. This discrepancy is attributed to the difference between actual experienced events and hypothetical risk reduction, suggesting a potential need to adjust wellbeing valuations downward from a 100% likelihood of occurrence.
*   **Sensitivity Analysis:** A footnote indicates that additional sensitivity analysis for the top end of the monetary range is only recommended where life satisfaction coefficients exceed 0.5 (specifically applicable here to internal sewer flooding).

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

This content outlines the methodology for **Social Cost Benefit Analysis (SCBA)**, specifically focusing on how to monetize impacts on subjective wellbeing using the **WELLBY** (Wellbeing Adjusted Life Year) unit. It details the conversion of life satisfaction data into monetary values and presents a case study applying this method to estimate the economic cost of flooding incidents.

### Methodology for Monetising Wellbeing
The text establishes a standard procedure for converting causal wellbeing estimates into monetary terms:

*   **Scale:** Wellbeing effects must be expressed on a 0 to 10 scale. If data is in other units, it must be converted using formulas provided in Appendix A2.
*   **Time Adjustment:** For effects lasting less than one year, the impact is adjusted proportionally (e.g., a six-month effect is halved).
*   **Monetisation Factor:** The change in life satisfaction is multiplied by **£13,000** to derive a monetary value. This figure represents the standard value of one WELLBY (a one-point change in life satisfaction for one year) in 2019 prices.
    *   A sensitivity range is provided: **Low (£10,000)** to **High (£16,000)**.
*   **Symmetry:** The method assumes that losses and gains of the same magnitude are valued equally, though the text notes evidence suggests losses may have a greater impact.

### Case Study: Flooding and Roadworks
The content describes a study (referencing Fujiwara et al., 2018) that estimated the impact of flooding and roadworks on subjective wellbeing using data from the **ONS Annual Population Survey** merged with incident data for Anglian Water customers.

*   **Method:** A multivariate ordinary least squares regression was used to compare customers who experienced incidents against a control group.
*   **Findings:** All types of flooding had a negative impact, with **internal sewer flooding** causing the largest reduction in wellbeing.
*   **Conversion:** These life satisfaction impacts were converted to monetary values using the 3-stage approach (Fujiwara, 2013).

### Estimated Monetary Impacts
The text provides a table detailing the estimated financial impact per property for different types of flooding incidents. The estimates are derived from life satisfaction effects and monetized using the WELLBY method or compensating surplus.

**Table: Estimated impact of flooding impacts in monetary terms (per property)**

| Incident type | Water flooding (internal) | Internal sewer flooding (domestic) | External sewer flooding |
| :--- | :--- | :--- | :--- |
| **Estimated impact on wellbeing using WELLBY** | £42,172 | £145,220 | £16,375 |
| **Low – High range of WELLBY** | (£33k - £52k) | (£112k - £179k) | (£13k - £20k) |
| **Estimated impact on wellbeing using compensating surplus¹** | £47,226 | £180,501 | £17,751 |

*Note: Footnote 1 indicates that the compensating surplus method is an additional sensitivity analysis for the top end of the range and is only recommended where life satisfaction coefficients are >0.5 (specifically for internal sewer flooding).*

### Validation and Limitations
The content concludes with a discussion on the reliability of these estimates:

*   **Causality:** The study utilized a "natural experiment" approach to increase confidence in causality, acknowledging that unobserved confounding factors may still exist.
*   **Triangulation:** Wellbeing values were compared with **Stated Preference** values (hypothetical scenarios). The wellbeing estimates were higher than the Stated Preference values. This discrepancy is attributed to the difference between actual experienced incidents and hypothetical risk reduction scenarios, suggesting that wellbeing valuations might be lowered if applied to probabilities less than 100%.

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

The provided content describes the **ONS4**, which are the national measures for subjective wellbeing used in the United Kingdom. The text outlines the methodology behind these measures and provides the specific questions used to collect data.

**Structure and Organization**
The content is organized into a descriptive overview followed by a table that details the specific metrics.
*   **Descriptive Text:** Explains the purpose, frequency, and theoretical basis of the ONS4 measures.
*   **Table (A1.1):** Lists the four specific questions used to measure wellbeing, paired with their corresponding measure names.

**Content and Knowledge**
The text establishes that subjective data on wellbeing has been collected systematically by the Office for National Statistics (ONS) since 2011 via the Annual Population Survey (APS). It notes that these measures are designed to capture ongoing differences in wellbeing rather than "in-the-moment" experiences, making them suitable for evaluating long-term states such as unemployment or civic engagement.

The content explains that the ONS4 consists of four specific questions. Respondents answer these on a scale of 0 to 10. The table defines the terms and notation as follows:

*   **Scale:** A numerical range from 0 to 10.
    *   **0** represents "not at all."
    *   **10** represents "completely" (or "very anxious" for the anxiety measure).
*   **Measures and Questions:**
    1.  **Life satisfaction:** Measured by asking, "Overall, how satisfied are you with your life nowadays?"
    2.  **Worthwhile:** Measured by asking, "Overall, to what extent do you feel that the things that you do in your life are worthwhile?"
    3.  **Happiness:** Measured by asking, "Overall, how happy did you feel yesterday?"
    4.  **Anxiety:** Measured by asking respondents to rate their anxiety on a scale where 0 is "not at all anxious" and 10 is the maximum level of anxiety (the specific upper bound text is cut off in the image but implied as the end of the scale).

The text further clarifies that these measures are used to test determinants of wellbeing by examining relationships between factors (such as socioeconomic status) and self-reported scores, rather than asking respondents if specific activities make them happy.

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

The content is **Table B-2**, titled "Compressive strength results of concretes made by OPC 350kg/m3," located within Appendix B of a document concerning concrete ingredients and compression test results. The table presents experimental data for concrete samples cured using Ordinary Portland Cement (OPC) at a dosage of 350 kg per cubic meter.

**Structure and Organization**
The table is organized into ten columns and nine rows of data, grouped by the curing age of the concrete specimens. The data is divided into three main sections based on age: **3 days**, **7 days**, and **28 days**. Within each age group, there are three individual samples (labeled S. No. 1, 2, and 3).

**Columns and Terms**
The columns represent the following parameters:
*   **S. No.:** Sample serial number (1–3 for each age group).
*   **Ages of Concrete:** The curing duration of the sample (3 days, 7 days, or 28 days).
*   **Slump (mm):** A measure of concrete consistency. The value is listed as 65 mm for all samples in this table.
*   **Weight (g):** The mass of the individual concrete specimen in grams.
*   **Unit Weight average kg/m3:** The average density of the concrete in kilograms per cubic meter. This value is constant at 2479 kg/m³ for the 3-day group, 2515 kg/m³ for the 7-day group, and 2510 kg/m³ for the 28-day group.
*   **Crushing Load (KN):** The load applied to the specimen during testing, measured in kilonewtons.
*   **Correction in KN:** A correction factor applied to the crushing load, measured in kilonewtons. This value is constant at 15.82 KN for the 3-day group, 18.47 KN for the 7-day group, and 24.87 KN for the 28-day group.
*   **Corrected Crushing Load (KN):** The final load value after applying the correction, measured in kilonewtons.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for each individual sample, measured in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm2):** The mean compressive strength for the three samples within each age group.

**Data Content**
The table records specific numerical values for each parameter across the different curing ages:
*   **3 Days:** Three samples with weights ranging from 8364 g to 8454 g. Individual compressive strengths are 22.2, 19.2, and 20.6 N/mm², resulting in an average of 20.7 N/mm².
*   **7 Days:** Three samples with weights ranging from 8341 g to 8495 g. Individual compressive strengths are 28.0, 30.7, and 27.3 N/mm², resulting in an average of 28.7 N/mm².
*   **28 Days:** Three samples with weights ranging from 8436 g to 8472 g. Individual compressive strengths are 39.5, 37.0, and 37.8 N/mm², resulting in an average of 38.1 N/mm².

The table is situated between Table B-1 (a sample format for mix design) and Tables B-3 through B-10, which present similar compressive strength results for concretes made with different cement types (OPC and PPC) and dosages, or with the addition of superplasticizer.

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

The provided content is from Appendix B of a document concerning concrete ingredients, proportions, and compression test results. It specifically presents **Table B-3**, which details the compressive strength results for concretes manufactured using Ordinary Portland Cement (OPC) at a dosage of 400 kg/m³.

**Structure and Organization**
The table is organized into ten columns and nine data rows. The rows are grouped by the age of the concrete at the time of testing: 3 days, 7 days, and 28 days. Each age group contains three individual test samples (labeled S. No. 1, 2, and 3).

**Column Definitions and Notation**
The columns contain the following specific data points and units:

*   **S. No.:** The serial number of the individual test sample within each age group.
*   **Ages Of Concrete:** The curing duration of the concrete sample prior to testing, measured in days (3, 7, or 28).
*   **Slump (mm):** The slump value of the fresh concrete mix, measured in millimeters. This value is constant at 77 mm for all samples listed.
*   **Weight (g):** The weight of the individual concrete specimen used for testing, measured in grams.
*   **Unit Weight average kg/m3:** The average unit weight of the concrete, measured in kilograms per cubic meter. Values vary slightly by age group (2500, 2512, and 2499 kg/m³ respectively).
*   **Crushing Load (KN):** The raw load applied to the specimen during the compression test, measured in kilonewtons.
*   **Correction in KN:** The correction factor applied to the crushing load, measured in kilonewtons.
*   **Corrected Crushing Load (KN):** The final load value after applying the correction, measured in kilonewtons.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for each individual specimen, measured in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm2):** The mean compressive strength for the three samples within each specific age group, measured in Newtons per square millimeter.

**Data Content**
The table records specific numerical values for these parameters across the three curing periods:
*   For **3-day old concrete**, the average compressive strength is 24.6 N/mm².
*   For **7-day old concrete**, the average compressive strength is 36.3 N/mm².
*   For **28-day old concrete**, the average compressive strength is 46.3 N/mm².

The surrounding context indicates that this table is part of a larger set (Tables B-1 through B-10) comparing results from different cement types (OPC and PPC), dosages, and the use or non-use of superplasticizers.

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

The content presents **Table B-5**, which details the compressive strength test results for concrete specimens manufactured using Portland Pozzolana Cement (PPC) at a dosage of 350 kg/m³, combined with 1.3% superplasticizer. The table is organized by specimen serial number and curing age, specifically covering three intervals: 3 days, 7 days, and 28 days.

The data columns include the following terms and units:
*   **S. No.:** Serial number identifying individual test specimens (numbered 1, 2, and 3 for each age group).
*   **Ages of Concrete:** The curing duration in days (3, 7, or 28).
*   **Slump (mm):** A measure of concrete consistency, recorded as 75 mm for all specimens.
*   **Weight (g):** The mass of the individual concrete specimen in grams.
*   **Unit Weight average in kg/m³:** The average density of the concrete in kilograms per cubic meter, with specific averages provided for each age group (2470 for 3 days, 2481 for 7 days, and 2472 for 28 days).
*   **Crushing Load (KN):** The initial load applied during testing in kilonewtons.
*   **Correction in KN:** A correction factor applied to the crushing load in kilonewtons.
*   **Corrected Crushing Load (KN):** The adjusted load value in kilonewtons after applying the correction factor.
*   **Compressive Strength (N/mm²):** The calculated compressive strength for each individual specimen in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm²):** The mean compressive strength for the group of three specimens at each specific age, with values of 22.0 for 3 days, 33.6 for 7 days, and 37.9 for 28 days.

The table structure uses row spans to indicate that the Slump value (75 mm) is constant across all entries, while the Unit Weight average and Average Compressive Strength are grouped by curing age.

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

The content is part of Appendix B in a document concerning concrete ingredients, proportions, and compression test results. It lists ten tables (B-1 through B-10) related to the mix design and compressive strength testing of concrete samples. While Tables B-1 through B-7 and B-9 through B-10 are referenced by title but their contents are not provided, Table B-8 is fully displayed.

Table B-8 presents the "Compressive strength results of concretes made by PPC 350 kg/m3 without superplasticizer." The table organizes data by sample serial number (S. No.) and the age of the concrete at testing (3 days, 7 days, and 28 days). For each age, three individual samples are listed.

The columns in Table B-8 contain the following specific data points and units:
*   **S. No.:** The serial number of the sample (1, 2, or 3 for each age group).
*   **Ages of Concrete:** The curing duration before testing, specified as 3 days, 7 days, or 28 days.
*   **Slump (mm):** A measure of concrete consistency in millimeters; the value is listed as 65 mm for all samples in this table.
*   **Weight (g):** The weight of the individual sample in grams.
*   **Unit Weight average kg/m3:** The average unit weight of the concrete in kilograms per cubic meter. This value varies by age group: 2460 for 3 days, 2476 for 7 days, and 2500 for 28 days.
*   **Crushing Load (KN):** The initial load applied during testing in kilonewtons.
*   **Correction load in KN:** A correction factor applied to the crushing load in kilonewtons.
*   **Correction Crushing Load (KN):** The adjusted load after applying the correction, measured in kilonewtons.
*   **Compressive Strength (N/mm2):** The calculated compressive strength for each individual sample in Newtons per square millimeter.
*   **Average Compressive Strength (N/mm2):** The average compressive strength for the three samples within each age group, also in Newtons per square millimeter.

The table shows that as the age of the concrete increases from 3 to 28 days, the individual and average compressive strengths increase. For example, the average compressive strength rises from 15.3 N/mm² at 3 days to 27.7 N/mm² at 28 days.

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

The content outlines Section 16A of Division 2 of Part III of a document concerning Information Privacy and Australian Privacy Principles. It defines "permitted general situations" under which an APP entity may collect, use, or disclose personal information about an individual, or a government-related identifier of an individual, without standard consent requirements, provided specific criteria are met.

**Structure and Organization**
The section is organized into two subsections:
1.  **Subsection (1)** establishes the general conditions for a permitted general situation to exist. It states that such a situation exists if three cumulative criteria are satisfied:
    *   The entity involved is of a kind specified in Column 1 of an accompanying table.
    *   The specific item in Column 2 of that table applies to the information or identifier in question.
    *   The conditions specified in Column 3 of that table are met.
2.  **Subsection (2)** grants the Commissioner the authority to make rules via legislative instrument regarding the collection, use, or disclosure of personal information specifically for the purposes of Item 3 of the table in Subsection (1).

**The Table: Permitted General Situations**
The core content is a table titled "Permitted general situations," which details seven specific items. Each item corresponds to a scenario where an entity may handle personal data under the conditions defined in Column 3. The columns are labeled as follows:
*   **Item:** A numerical identifier (1 through 7).
*   **Column 1 Kind of entity:** Specifies the type of organization or body permitted to act (e.g., "APP entity," "Agency," "Defence Force").
*   **Column 2 Item applies to:** Specifies the type of data involved (e.g., "personal information" or "a government related identifier").
*   **Column 3 Condition(s):** Details the specific requirements that must be satisfied for the situation to be permitted.

**Specific Items and Conditions**
The table lists the following scenarios:

*   **Item 1:** Applies to an **APP entity** regarding personal information or a government-related identifier. Conditions: It is unreasonable or impracticable to obtain consent, and the entity reasonably believes the action is necessary to lessen or prevent a serious threat to the life, health, or safety of any individual, or to public health or safety.
*   **Item 2:** Applies to an **APP entity** regarding personal information or a government-related identifier. Conditions: The entity suspects unlawful activity or serious misconduct relating to its functions, and reasonably believes the action is necessary to take appropriate action regarding that matter.
*   **Item 3:** Applies to an **APP entity** regarding personal information. Conditions: The entity reasonably believes the action is reasonably necessary to assist any APP entity, body, or person to locate a missing person, and complies with rules made under Subsection (2).
*   **Item 4:** Applies to an **APP entity** regarding personal information. Condition: The action is reasonably necessary for the establishment, exercise, or defense of a legal or equitable claim.
*   **Item 5:** Applies to an **APP entity** regarding personal information. Condition: The action is reasonably necessary for the purposes of a confidential alternative dispute resolution process.
*   **Item 6:** Applies to an **Agency** regarding personal information. Condition: The entity reasonably believes the action is necessary for its diplomatic or consular functions or activities.
*   **Item 7:** Applies to the **Defence Force** regarding personal information. Condition: The entity reasonably believes the action is necessary for war/warlike operations, peacekeeping/peace enforcement, or civil aid/humanitarian assistance occurring outside Australia and external Territories.

**Key Terms and Notation**
*   **APP entity:** A term used in Column 1 to denote a specific type of entity regulated under Australian Privacy Principles.
*   **Government related identifier:** A term used in Column 2 to denote a specific category of data distinct from general personal information.
*   **Reasonably believes / Reasonable necessity:** Standard phrases used in Column 3 to define the subjective and objective thresholds for the entity's justification.
*   **Legislative instrument:** The mechanism by which the Commissioner creates rules under Subsection (2).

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

The provided content establishes the specific retention periods for various types of credit information held by a credit reporting body. It is organized as a table that maps distinct items of credit information to their corresponding duration of retention, defined by a fixed time period and a starting point for that period.

The table contains three columns: "Item," which identifies the category of information; "If the credit information is...," which describes the specific type or condition of the data; and "the retention period for the information is...," which specifies the length of time the information must be kept and the event that triggers the start of this period.

The content covers nine specific items of credit information:

1.  **Consumer credit liability information:** Retained for 2 years starting from the day the related consumer credit is terminated or ceases to be in force.
2.  **Repayment history information:** Retained for 2 years starting from the day the monthly payment to which the information relates is due and payable.
3.  **Financial hardship information:** Retained for 1 year starting from the day the monthly payment to which the information relates is due and payable.
4.  **Information referred to in paragraph 6N(d) or (e):** Retained for 5 years starting from the day the related information request is made.
5.  **Default information:** Retained for 5 years starting from the day the credit reporting body collects the information.
6.  **Payment information:** Retained for 5 years starting from the day the credit reporting body collects the default information to which the payment information relates.
7.  **New arrangement information (subsection 6S(1)):** Retained for 2 years starting from the day the credit reporting body collects the related default information.
8.  **New arrangement information (subsection 6S(2)):** Retained for 2 years starting from the day the credit reporting body collects the information about the opinion referred to in that subsection.
9.  **Court proceedings information:** Retained for 5 years starting from the day the related judgment is made or given.
10. **Information referred to in paragraph 6N(l):** Retained for 7 years starting from the day the credit reporting body collects the information.

The terms used refer to legal and financial concepts such as "consumer credit liability," "repayment history," "financial hardship," "default," "new arrangement," and "court proceedings." The units of measurement are time periods expressed in years, with specific calendar days defined by triggering events (e.g., termination of credit, due date of payment, collection of information, or making of a judgment). Notation includes references to specific legislative subsections (6S(1), 6S(2)) and paragraphs (6N(d), 6N(e), 6N(l)) which define the scope of certain information types.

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

The content provides a reference guide for applying text styling within comment fields and `.md` files. It details how to achieve specific visual effects using Markdown syntax, keyboard shortcuts, and HTML tags.

The information is organized into a table with five columns:
1.  **Style**: The name of the text formatting effect (e.g., Bold, Italic, Strikethrough).
2.  **Syntax**: The characters or tags used to apply the style in Markdown or HTML.
3.  **Keyboard shortcut**: The specific key combinations for Mac and Windows/Linux systems that trigger the style in an editor.
4.  **Example**: A code snippet demonstrating the syntax.
5.  **Output**: The rendered visual result of the example.

The table covers the following specific styles:
*   **Bold**: Achieved using double asterisks (`**`) or double underscores (`__`). Keyboard shortcuts are Command+B (Mac) or Ctrl+B (Windows/Linux).
*   **Italic**: Achieved using single asterisks (`*`) or single underscores (`_`). Keyboard shortcuts are Command+I (Mac) or Ctrl+I (Windows/Linux).
*   **Strikethrough**: Achieved using double tildes (`~~`) or single tildes (`~`). No keyboard shortcut is listed.
*   **Bold and nested italic**: Combining bold and italic styles within the same text block. No keyboard shortcut is listed.
*   **All bold and italic**: Applying both bold and italic formatting simultaneously using triple asterisks (`***`). No keyboard shortcut is listed.
*   **Subscript**: Using HTML `<sub>` tags. No keyboard shortcut is listed.
*   **Superscript**: Using HTML `<sup>` tags. No keyboard shortcut is listed.
*   **Underline**: Using HTML `<ins>` tags. No keyboard shortcut is listed.

---
