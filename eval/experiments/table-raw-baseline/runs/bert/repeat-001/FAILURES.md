# repeat-001: failure coding of every non-correct answer

Coded after unblinding by one coder (Mike), from the judge's reason (`judging/verdicts.json`) and the session's tool
calls (`analysis.json`), in the classes fixed in `CRITERIA.md`. Every non-correct answer is partial; none is wrong or
not found.

- **"Search only":** the gold table was shown only by `search_collection`, never by a reading tool.
- **"Pattern":** the original failure pattern, a row/column misassociation in an answer given from search results only.

| Run / condition | Q | Calls | Gold table first shown | Search only | Class | Pattern |
|---|---|---|---|---|---|---|
| Q-orig / base | R11 | 8 | call 8, read_page | no | wrong table attribution (SWAG human scores given for SQuAD 2.0) | – |
| Q-orig / raw | R02 | 4 | call 3, search | **yes** | row misassociation (3.54 given to 12/768/12; it is 12/1024/16) | **yes** |
| Q-orig / raw | R04 | 4 | call 4, read_section | no | wrong table attribution (SQuAD 2.0 human row as SQuAD 1.1; T3 sits under section 4.2) | – |
| Q-orig / raw | R05 | 2 | call 2, search | **yes** | row misassociation (12/768 called BERT-Large's settings) | **yes** |
| Q-orig / raw | R08 | 4 | call 3, search; then read_section | no | column misassociation (fine-tune range given as 94.6–95.4) | – |
| Q-orig / raw | R09 | 4 | call 3, search | **yes** | row misassociation (T6 rows) | **yes** |
| Q-orig / raw | R10 | 3 | call 2, search | **yes** | column misassociation (feature-based NER read as MNLI) | **yes** |
| Q-orig / raw | R12 | 11 | call 3, search; then read_page | no | invention and omission (SWAG claim invented; human EM omitted) | – |
| Q-new / base | R04 | 2 | call 2, read_section | no | invention (leaderboard values invented) | – |
| Q-new / base | R08 | 5 | call 4, read_section | no | row misassociation (RND-only given 83.7, the 0/20/80 row) | – |
| Q-new / base | R09 | 9 | call 9, read_page | no | row misassociation (12-layer value) | – |
| Q-new / base | R10 | 5 | call 5, read_page | no | row misassociation (row labels) | – |
| Q-new / raw | R03 | 4 | call 2, search; then read_section | no | wrong table attribution (ESIM+ELMo, a SWAG system, as SQuAD 2.0's previous best) | – |
| Q-new / raw | R04 | 4 | call 4, read_section | no | wrong table attribution (SQuAD 2.0 human row in T2: the same failure as Q-orig) | – |
| Q-new / raw | R07 | 4 | call 3, search; then read_section | no | invention (two rows invented) | – |
| Q-new / raw | R08 | 3 | call 3, search | **yes** | column misassociation (fine-tune 95.4 given as feature-based) | **yes** |
| Q-new / raw | R09 | 4 | call 2, search; then read_page | no | row misassociation (6-layer value given to 12 layers) | – |
| G-new / base | N09 | 6 | call 6, read_section | no | other: category misreading (BERT given as the best "published" system before the right answer) | – |
| G-new / base | R05 | 8 | never shown | no | wrong table / discovery (answered from Table 1; never reached the T6 ablation) | – |
| G-new / base | R10 | 4 | call 4, read_page | no | omission (explained from prose; Table 8 shown but not reported) | – |
| G-new / raw | – | – | – | – | none (24 correct) | – |

## Counts

| Run | Condition | Non-correct | Row/column misassociation | of them search only (pattern) | Wrong table attribution | Invention | Other / omission / discovery |
|---|---|---|---|---|---|---|---|
| Q-orig | Base | 1 | 0 | 0 | 1 | 0 | 0 |
| Q-orig | Raw | 7 | 5 | **4** | 1 | 1 (with omission) | 0 |
| Q-new | Base | 4 | 3 | 0 | 0 | 1 | 0 |
| Q-new | Raw | 5 | 2 | **1** | 2 | 1 | 0 |
| G-new | Base | 3 | 0 | 0 | 0 | 0 | 3 |
| G-new | Raw | 0 | 0 | 0 | 0 | 0 | 0 |

## Coding notes

- **Changes from run-001's own judge:**
  - R02 Raw is new under this judge. run-001's judge rated it correct; this judge rated it partial for a mislabelled
    row.
  - R11 Base: run-001's judge rated it correct; this judge rated it partial.
  - These are the two disagreements in 48.
- **R04 recurs in Qwen3.6 Raw in both runs,** after `read_section` on "4.2 SQuAD v1.1", the section the parser gave
  both tables. It is the one failure that repeated exactly. Gemma 4 answered R04 correctly in both conditions.
- **"Search only" is a statement about the gold table, not about reading.** Gemma 4's Raw sessions were search-only in
  23 of 24 and all correct. Some search hits carry neighbouring prose, as run-001's R10 hit did.
