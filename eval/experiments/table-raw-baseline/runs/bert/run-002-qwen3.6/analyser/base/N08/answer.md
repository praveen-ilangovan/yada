Based on Table 6 in the document (page 9), which shows ablation results for different BERT model sizes:

The **6-layer configurations** compared were:

| #L | #H | #A | LM(ppl) | MNLI-m | MRPC | SST-2 |
|----|-----|-----|---------|--------|------|-------|
| 6  | 768 | 3   | 5.24    | **80.6** | 82.2 | 90.7 |
| 6  | 768 | 12  | 4.68    | **81.9** | 84.8 | 91.3 |

The configuration with **hidden size 768 and 12 attention heads** gave the better MNLI accuracy at **81.9**, compared to hidden size 768 with only 3 attention heads which scored **80.6**.

[S15]

Sources
  [S15] document-001.pdf > 5.3 Feature-based Approach with BERT · p.9

Citations: valid

Session hqqh5r3eo1yatn7jxxqdr  (follow up: yada ask -s hqqh5r3eo1yatn7jxxqdr "...")
