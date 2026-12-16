### B5. Lexical search for the action-level note (question S-08)

`search_collection` `{"query": "action level", "method": "lexical", "match": "phrase", "limit": 3}`

```text
search_collection "action level" (lexical, match phrase, relevance): 0 FEU(s) in all (no FEU contains the phrase: action level); part 1: 0 returned, 0 not returned before in this turn; no more
```

### B6. Semantic search with research question S-08

`search_collection` `{"query": "What is the action level for lead in the groundwater monitoring?", "method": "semantic", "limit": 1}`

```text
search_collection "What is the action level for lead in the groundwater monitoring?" (semantic): 46 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S1] [D1] t09_large_assay_no_repeated_header.pdf > [H1] Groundwater monitoring results · p.1 · Text · score 0.69
Groundwater monitoring results

(more: search_collection with the same arguments and part 2)
```

### B7. read_page on the table's last page

`read_page` `{"document": "D1", "page": 4, "chars": 800}`

```text
read_page [D1] t09_large_assay_no_repeated_header.pdf page 4, part 1; more follow
(in [H1] Groundwater monitoring results)
[S2] table · p.4 (part: characters 0-800 of 1372, continues) (text/plain source)
S-0146 B10 2026-09-08 Lead <1.0 µg/L LOQ
S-0147 B10 2026-09-09 Cadmium 4.23 µg/L
S-0148 B10 2026-09-07 Zinc 1.576 mg/L
S-0149 B10 2026-09-08 Copper 2.76 mg/L H
S-0150 B10 2026-09-09 Nitrate 47.2 mg/L
S-0151 B11 2026-09-14 Lead 15.10 µg/L H
S-0152 B11 2026-09-15 Cadmium 0.46 µg/L
S-0153 B11 2026-09-16 Zinc 0.912 mg/L
S-0154 B11 2026-09-14 Copper 0.84 mg/L
S-0155 B11 2026-09-15 Nitrate 6.9 mg/L
S-0156 B11 2026-09-16 Lead 17.51 µg/L H
S-0157 B11 2026-09-14 Cadmium 2.19 µg/L
S-0158 B11 2026-09-15 Zinc 1.025 mg/L
S-0159 B11 2026-09-16 Copper 1.52 mg/L
S-0160 B11 2026-09-14 Nitrate 12.1 mg/L
S-0161 B11 2026-09-15 Lead 8.59 µg/L
S-0162 B11 2026-09-16 Cadmium 1.82 µg/L
S-0163 B11 2026-09-14 Zinc 0.317 mg/L
S-0164 B11 2026-09-15 Copper 0.75 mg/L
S-0165 B11 2026-09-16 Nitrate 17.0 mg/L
S-0166 B12 20
(more: read_page with the same arguments and part 2)
```
