Based on the evidence from the BERT paper (document-001.pdf), here's what I found about human expert performance on SWAG:

## Human Performance on SWAG

**Expert humans achieved 85.0% accuracy** on the SWAG Test set, while the **average of 5 crowd-sourced annotators scored 88.0%** [S23].

## How It Was Measured

The measurement was conducted as follows:
- Humans were shown **100 samples** (not the full dataset) [S23]
- The SWAG task asks humans to choose the most plausible continuation of a sentence among four choices
- Human performance is noted with a dagger symbol (†) in Table 4, with a footnote specifying: "Human performance is measured with 100 samples, as reported in the SWAG paper" [S23]

## Context: How Humans Compared to Systems

The table shows that BERTLARGE exceeded human expert performance on SWAG:
- **BERTLARGE**: 86.6% (Dev), 86.3% (Test)
- **Human (expert)**: 85.0% (Test)
- **Human (5 annotations average)**: 88.0% (Test)

This means BERTLARGE outperformed the expert human benchmark by about 1.3 percentage points on the test set [S23]. The paper also notes that BERTLARGE significantly surpassed previous systems, including OpenAI GPT which scored 78.0%, achieving an 8.3% improvement over it [S2].

The dataset contains 113k sentence-pair completion examples evaluating grounded commonsense inference [S26].

Sources
  [S23] document-001.pdf > 4.3 SQuAD v2.0 · p.7
  [S2] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > 4 Experiments > 4.4 SWAG · p.7
  [S26] document-001.pdf > 4.4 SWAG · p.7

Citations: valid

Session fifsuvkzx2hxfyfl18fbv  (follow up: yada ask -s fifsuvkzx2hxfyfl18fbv "...")
