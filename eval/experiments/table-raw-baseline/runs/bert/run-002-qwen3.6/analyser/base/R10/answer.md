Based on the provided document (the BERT paper, specifically **Appendix C.2** and **Table 8**), the terms "MASK SAME RND" refer to an ablation study evaluating different masking strategies used during the pre-training of the Masked Language Model (MLM).

Here is how these concepts and masking rates are defined and applied in the document:

### 1. The Three Masking Strategies (MASK, SAME, RND)
To mitigate the mismatch between pre-training (where tokens are masked) and fine-tuning (where no `[MASK]` symbols appear), the authors use a mixed strategy for the 15% of tokens they select to mask:
*   **MASK**: Replace the target token with the actual `[MASK]` symbol.
*   **SAME**: Keep the target token exactly as it is.
*   **RND**: Replace the target token with another random token from the vocabulary.

### 2. Standard Masking Rates (BERT)
The document states that BERT uses the following default rates for its pre-training data:
*   **80%** of the time: Use the **MASK** strategy.
*   **10%** of the time: Use the **SAME** strategy.
*   **10%** of the time: Use the **RND** strategy.

### 3. Impact on Fine-tuning vs. Feature-based Approaches
The document compares how varying these rates affects downstream performance depending on the method used (Fine-tuning vs. Feature-based):

*   **Robustness in Fine-tuning:** 
    The model is "surprisingly robust" to changes in masking rates when using the fine-tuning approach. Even if the rates are altered significantly (e.g., changing to 100% MASK or 80% MASK/20% SAME), the downstream performance on tasks like MNLI and NER remains high because the model can adjust its representations during the fine-tuning process.
*   **Struggles in Feature-based Approach:**
    The **Feature-based approach** (which concatenates the last 4 layers of BERT as fixed features without further adjustment) is much more sensitive to these rates:
    *   **100% MASK (100% / 0% / 0%):** This was "problematic" for NER, causing a drop in performance from **94.9** to **94.0**. The document explains this is because the feature-based model does not have the chance to adjust representations and suffers heavily when forced to predict `[MASK]` tokens that do not exist during standard inference.
    *   **100% RND (0% / 20% / 80%):** Interestingly, using only the RND strategy also "performs much worse" than the standard mixed strategy.

Citations: unverifiable
  - the answer cites no FEU or block keys (S#)

Session rsvvwfysugooecrrog1av  (follow up: yada ask -s rsvvwfysugooecrrog1av "...")
