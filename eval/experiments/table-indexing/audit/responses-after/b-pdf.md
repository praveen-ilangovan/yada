### B1. Semantic search with research question S-07 (t09, a large table without repeated headers)

`search_collection` `{"query": "What lead result did groundwater sample S-0146 give?", "method": "semantic", "limit": 2}`

```text
search_collection "What lead result did groundwater sample S-0146 give?" (semantic): 46 FEU(s) in all; part 1: 2 returned (1-2), 2 not returned before in this turn; more follow

[S1] [D1] t09_large_assay_no_repeated_header.pdf > [H1] Groundwater monitoring results · p.1 · Text · score 0.69
Groundwater monitoring results

[S2] [D1] t09_large_assay_no_repeated_header.pdf > [H1] Groundwater monitoring results · p.4 · Table · score 0.56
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
S-0166 B12 2026-09-21 Lead 1.33 µg/L
S-0167 B12 2026-09-22 Cadmium 0.90 µg/L
S-0168 B12 2026-09-23 Zinc 0.480 mg/L
S-0169 B12 2026-09-21 Copper 0.68 mg/L
S-0170 B12 2026-09-22 Nitrate 23.0 mg/L
S-0171 B12 2026-09-23 Lead 4.75 µg/L
S-0172 B12 2026-09-21 Cadmium 2.61 µg/L
S-0173 B12 2026-09-22 Zinc 0.901 mg/L
S-0174 B12 2026-09-23 Copper 0.48 mg/L
S-0175 B12 2026-09-21 Nitrate 44.0 mg/L
S-0176 B12 2026-09-22 Lead 1.63 µg/L
S-0177 B12 2026-09-23 Cadmium 2.18 µg/L
S-0178 B12 2026-09-21 Zinc 0.300 mg/L
S-0179 B12 2026-09-22 Copper <0.1 mg/L LOQ
S-0180 B12 2026-09-23 Nitrate 12.2 mg/L

(more: search_collection with the same arguments and part 2)
```

### B2. read_document from the table FEU returned

`read_document` `{"start": "S2", "chars": 2500}`

```text
read_document [D1] t09_large_assay_no_repeated_header.pdf from [S2], part 1; no more
(in [H1] Groundwater monitoring results)
[S3] table · p.4 (text/plain source)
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
S-0166 B12 2026-09-21 Lead 1.33 µg/L
S-0167 B12 2026-09-22 Cadmium 0.90 µg/L
S-0168 B12 2026-09-23 Zinc 0.480 mg/L
S-0169 B12 2026-09-21 Copper 0.68 mg/L
S-0170 B12 2026-09-22 Nitrate 23.0 mg/L
S-0171 B12 2026-09-23 Lead 4.75 µg/L
S-0172 B12 2026-09-21 Cadmium 2.61 µg/L
S-0173 B12 2026-09-22 Zinc 0.901 mg/L
S-0174 B12 2026-09-23 Copper 0.48 mg/L
S-0175 B12 2026-09-21 Nitrate 44.0 mg/L
S-0176 B12 2026-09-22 Lead 1.63 µg/L
S-0177 B12 2026-09-23 Cadmium 2.18 µg/L
S-0178 B12 2026-09-21 Zinc 0.300 mg/L
S-0179 B12 2026-09-22 Copper <0.1 mg/L LOQ
S-0180 B12 2026-09-23 Nitrate 12.2 mg/L
```

### B3. Semantic search with research question D2-T10.1 (t10, a three-level header)

`search_collection` `{"query": "What share of renters aged 18 to 34 agree that the opening hours meet their needs?", "method": "semantic", "limit": 1}`

```text
search_collection "What share of renters aged 18 to 34 agree that the opening hours meet their needs?" (semantic): 46 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S4] [D2] t10_survey_three_level_header.pdf > [H2] Survey findings · p.1 · Table · score 0.67
Table 10. Library user survey: agreement with two statements, by age band and tenure, autumn 2026
Age band Tenure Respondents (n) Share of respondents (%)
Q1. Opening hours meet my needs
Q2. I would use a weekend mobile library
Agree Neutral Disagree Agree Neutral Disagree
18 to 34 Owner 94 35 32 33 74 9 17
Renter 208 37 20 43 82 7 11
35 to 54 Owner 244 55 15 30 54 18 28
Renter 213 55 21 24 60 19 21
55 and over Owner 136 74 11 15 28 33 39
Renter 125 68 10 22 41 26 33
All respondents 1,020 54 18 28 58 18 24

(more: search_collection with the same arguments and part 2)
```

### B4. Semantic search with research question D1-S2 (t05, merged cells, no caption)

`search_collection` `{"query": "If I catch the 17:25 weekday departure from Harbour Gate, when does it reach the airport?", "method": "semantic", "limit": 1}`

```text
search_collection "If I catch the 17:25 weekday departure from Harbour Gate, when does it reach the airport?" (semantic): 46 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S5] [D3] t05_timetable_merged_nocaption.pdf > [H3] Line 4 shuttle: winter timetable · p.1 · Table · score 0.64
Stop Monday to Friday Saturday Sunday
06:40 07:40 12:10 17:25 08:15 14:15 All day
Harbour Gate 06:40 07:40 12:10 17:25 08:15 14:15 Replacement bus every 30 minutes, 09:00 to 18:00 Market Square 06:48 07:48 12:18 17:33 08:23 14:23
Infirmary 06:54 07:54 12:24 17:39 08:29 14:29
College Road 06:59 07:59 12:29 17:44 Does not call (road closure)
Westfield Park 07:02 08:02 12:32 17:47 08:37 14:37
Airport Terminal 07:11 08:11 12:41 17:56 08:46 14:46

(more: search_collection with the same arguments and part 2)
```
