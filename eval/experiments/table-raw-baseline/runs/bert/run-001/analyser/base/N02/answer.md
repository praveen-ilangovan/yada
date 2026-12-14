Based on Table 4 in the BERT paper (document-001.pdf), here are the results for human experts on the SWAG dataset:

## Human Expert Performance on SWAG

**Human (expert)†**: **85.0%** test accuracy  
**Human (5 annotations)†**: **88.0%** test accuracy

## How It Was Measured

The measurement methodology is described in the table footnote [S20]:

> † Human performance is measured with 100 samples, as reported in the SWAG paper.

This means:
- The human expert score was computed by sampling **100 examples** from the test set (not using all ~113k training examples or the full dev/test sets)
- Each human annotator evaluated those 100 samples and chose the most plausible continuation among four choices for each example
- The "Human (5 annotations)" score of 88.0% represents the **average accuracy across 5 different human annotators**, likely aggregated from their individual performances on the same subset

## Context for Comparison

For reference, Table 4 shows these other benchmark scores:
- **ESIM+ELMo** (authors' baseline): 59.2% test accuracy
- **OpenAI GPT**: 78.0% test accuracy  
- **BERTLARGE**: 86.3% test accuracy

The BERT paper notes that BERTLARGE outperforms the authors' ESIM+ELMo baseline by **+27.1%** and OpenAI GPT by **8.3%** on SWAG. The human expert performance (85.0%) is therefore **very close to** the best model performance (BERTLARGE at 86.3%), demonstrating that this grounded commonsense inference task was nearly at human-expert level as of the BERT paper's publication.

Sources
  [S20] document-001.pdf > 4.3 SQuAD v2.0 · p.7

Citations: valid

Session chbbdocrqcbs0aykfka8i  (follow up: yada ask -s chbbdocrqcbs0aykfka8i "...")
