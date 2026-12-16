### B1. Semantic search with research question S-07 (t09, a large table without repeated headers)

`search_collection` `{"query": "What lead result did groundwater sample S-0146 give?", "method": "semantic", "limit": 2}`

```text
search_collection "What lead result did groundwater sample S-0146 give?" (semantic): 50 FEU(s) in all; part 1: 2 returned (1-2), 2 not returned before in this turn; more follow

[S1] [D1] t09_large_assay_no_repeated_header.md > [H1] Groundwater monitoring results · Table · score 0.59
| Sample | Batch | Assay date | Analyte | Result | Unit | Flag |
| --- | --- | --- | --- | ---: | --- | --- |
| S-0001 | B01 | 2026-07-06 | Lead | 17.66 | µg/L | H |
| S-0002 | B01 | 2026-07-07 | Cadmium | 0.68 | µg/L |  |
| S-0003 | B01 | 2026-07-08 | Zinc | 1.260 | mg/L |  |
| S-0004 | B01 | 2026-07-06 | Copper | 0.49 | mg/L |  |
| S-0005 | B01 | 2026-07-07 | Nitrate | 3.8 | mg/L |  |
| S-0006 | B01 | 2026-07-08 | Lead | 2.98 | µg/L |  |
| S-0007 | B01 | 2026-07-06 | Cadmium | 7.45 | µg/L | H |
| S-0008 | B01 | 2026-07-07 | Zinc | 1.172 | mg/L |  |
| S-0009 | B01 | 2026-07-08 | Copper | 2.70 | mg/L | H |
| S-0010 | B01 | 2026-07-06 | Nitrate | 7.7 | mg/L |  |
| S-0011 | B01 | 2026-07-07 | Lead | 8.12 | µg/L |  |
| S-0012 | B01 | 2026-07-08 | Cadmium | 0.57 | µg/L |  |
| S-0013 | B01 | 2026-07-06 | Zinc | 0.511 | mg/L |  |
| S-0014 | B01 | 2026-07-07 | Copper | 2.52 | mg/L | H |
| S-0015 | B01 | 2026-07-08 | Nitrate | 39.7 | mg/L |  |
| S-0016 | B02 | 2026-07-13 | Lead | 1.77 | µg/L |  |
| S-0017 | B02 | 2026-07-14 | Cadmium | 1.89 | µg/L |  |
| S-0018 | B02 | 2026-07-15 | Zinc | 0.056 | mg/L |  |
| S-0019 | B02 | 2026-07-13 | Copper | 1.91 | mg/L |  |
| S-0020 | B02 | 2026-07-14 | Nitrate | 4.0 | mg/L |  |
| S-0021 | B02 | 2026-07-15 | Lead | 4.94 | µg/L |  |
| S-0022 | B02 | 2026-07-13 | Cadmium | 2.15 | µg/L |  |
| S-0023 | B02 | 2026-07-14 | Zinc | 1.314 | mg/L |  |
| S-0024 | B02 | 2026-07-15 | Copper | 0.74 | mg/L |  |
| S-0025 | B02 | 2026-07-13 | Nitrate | 12.0 | mg/L |  |
| S-0026 | B02 | 2026-07-14 | Lead | 4.53 | µg/L |  |
| S-0027 | B02 | 2026-07-15 | Cadmium | 3.66 | µg/L |  |
| S-0028 | B02 | 2026-07-13 | Zinc | 0.230 | mg/L |  |
| S-0029 | B02 | 2026-07-14 | Copper | 1.00 | mg/L |  |
| S-0030 | B02 | 2026-07-15 | Nitrate | 6.9 | mg/L |  |
| S-0031 | B03 | 2026-07-20 | Lead | 12.71 | µg/L | H |
| S-0032 | B03 | 2026-07-21 | Cadmium | 2.16 | µg/L |  |
| S-0033 | B03 | 2026-07-22 | Zinc | 1.222 | mg/L |  |
| S-0034 | B03 | 2026-07-20 | Copper | 0.14 | mg/L |  |

[S2] [D1] t09_large_assay_no_repeated_header.md > [H1] Groundwater monitoring results · Text · score 0.58
**Table 9. Laboratory assay results for groundwater samples, batches B01 to B12**

[LOQ] Below the limit of quantification; the value shown is the limit.

[H] Above the action level (lead 10 µg/L; cadmium 5 µg/L; copper 2.0 mg/L). Zinc and nitrate have no action level.

Boreholes with H flags will be resampled in the next quarter.

(more: search_collection with the same arguments and part 2)
```

### B2. read_document from the table FEU returned

`read_document` `{"start": "S1", "chars": 2500}`

```text
read_document [D1] t09_large_assay_no_repeated_header.md from [S1], part 1; more follow
(in [H1] Groundwater monitoring results)
[S3] table (part: characters 0-2500 of 10201, continues) (text/markdown source)
| Sample | Batch | Assay date | Analyte | Result | Unit | Flag |
| --- | --- | --- | --- | ---: | --- | --- |
| S-0001 | B01 | 2026-07-06 | Lead | 17.66 | µg/L | H |
| S-0002 | B01 | 2026-07-07 | Cadmium | 0.68 | µg/L |  |
| S-0003 | B01 | 2026-07-08 | Zinc | 1.260 | mg/L |  |
| S-0004 | B01 | 2026-07-06 | Copper | 0.49 | mg/L |  |
| S-0005 | B01 | 2026-07-07 | Nitrate | 3.8 | mg/L |  |
| S-0006 | B01 | 2026-07-08 | Lead | 2.98 | µg/L |  |
| S-0007 | B01 | 2026-07-06 | Cadmium | 7.45 | µg/L | H |
| S-0008 | B01 | 2026-07-07 | Zinc | 1.172 | mg/L |  |
| S-0009 | B01 | 2026-07-08 | Copper | 2.70 | mg/L | H |
| S-0010 | B01 | 2026-07-06 | Nitrate | 7.7 | mg/L |  |
| S-0011 | B01 | 2026-07-07 | Lead | 8.12 | µg/L |  |
| S-0012 | B01 | 2026-07-08 | Cadmium | 0.57 | µg/L |  |
| S-0013 | B01 | 2026-07-06 | Zinc | 0.511 | mg/L |  |
| S-0014 | B01 | 2026-07-07 | Copper | 2.52 | mg/L | H |
| S-0015 | B01 | 2026-07-08 | Nitrate | 39.7 | mg/L |  |
| S-0016 | B02 | 2026-07-13 | Lead | 1.77 | µg/L |  |
| S-0017 | B02 | 2026-07-14 | Cadmium | 1.89 | µg/L |  |
| S-0018 | B02 | 2026-07-15 | Zinc | 0.056 | mg/L |  |
| S-0019 | B02 | 2026-07-13 | Copper | 1.91 | mg/L |  |
| S-0020 | B02 | 2026-07-14 | Nitrate | 4.0 | mg/L |  |
| S-0021 | B02 | 2026-07-15 | Lead | 4.94 | µg/L |  |
| S-0022 | B02 | 2026-07-13 | Cadmium | 2.15 | µg/L |  |
| S-0023 | B02 | 2026-07-14 | Zinc | 1.314 | mg/L |  |
| S-0024 | B02 | 2026-07-15 | Copper | 0.74 | mg/L |  |
| S-0025 | B02 | 2026-07-13 | Nitrate | 12.0 | mg/L |  |
| S-0026 | B02 | 2026-07-14 | Lead | 4.53 | µg/L |  |
| S-0027 | B02 | 2026-07-15 | Cadmium | 3.66 | µg/L |  |
| S-0028 | B02 | 2026-07-13 | Zinc | 0.230 | mg/L |  |
| S-0029 | B02 | 2026-07-14 | Copper | 1.00 | mg/L |  |
| S-0030 | B02 | 2026-07-15 | Nitrate | 6.9 | mg/L |  |
| S-0031 | B03 | 2026-07-20 | Lead | 12.71 | µg/L | H |
| S-0032 | B03 | 2026-07-21 | Cadmium | 2.16 | µg/L |  |
| S-0033 | B03 | 2026-07-22 | Zinc | 1.222 | mg/L |  |
| S-0034 | B03 | 2026-07-20 | Copper | 0.14 | mg/L |  |
| S-0035 | B03 | 2026-07-21 | Nitrate | 39.1 | mg/L |  |
| S-0036 | B03 | 2026-07-22 | Lead | <1.0 | µg/L | LOQ |
| S-0037 | B03 | 2026-07-20 | Cadmium | 5.11 | µg/L | H |
| S-0038 | B03 | 2026-07-21 | Zinc | <0.05 | mg/L | LOQ |
| S-0039 | B03 | 2026-07-22 | Copper | 0.12 | mg/L |  |
| S-0040 | B03 | 2026-07-20 | Nitrate | 28.1 | mg/L |  |
| S-0041 | B03 | 2026-07-21 | Lead | 14.91 | µg/L | H |
| S-0042 | B03 | 2026-07-22 | Cadmium | 0.70 | µg/L |  |
| S-0043 | B03 | 2026-07-20 | Zinc 
(more: read_document with the same arguments and part 2)
```

### B3. Semantic search with research question D2-T10.1 (t10, a three-level header)

`search_collection` `{"query": "What share of renters aged 18 to 34 agree that the opening hours meet their needs?", "method": "semantic", "limit": 1}`

```text
search_collection "What share of renters aged 18 to 34 agree that the opening hours meet their needs?" (semantic): 50 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S4] [D2] t10_survey_three_level_header.md > [H2] Survey findings · Table · score 0.71
| Age band | Tenure | Respondents (n) | Share of respondents (%) Q1. Opening hours meet my needs Agree | Share of respondents (%) Q1. Opening hours meet my needs Neutral | Share of respondents (%) Q1. Opening hours meet my needs Disagree | Share of respondents (%) Q2. I would use a weekend mobile library Agree | Share of respondents (%) Q2. I would use a weekend mobile library Neutral | Share of respondents (%) Q2. I would use a weekend mobile library Disagree |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 18 to 34 | Owner | 94 | 35 | 32 | 33 | 74 | 9 | 17 |
|  | Renter | 208 | 37 | 20 | 43 | 82 | 7 | 11 |
| 35 to 54 | Owner | 244 | 55 | 15 | 30 | 54 | 18 | 28 |
|  | Renter | 213 | 55 | 21 | 24 | 60 | 19 | 21 |
| 55 and over | Owner | 136 | 74 | 11 | 15 | 28 | 33 | 39 |
|  | Renter | 125 | 68 | 10 | 22 | 41 | 26 | 33 |
| **All respondents** |  | 1,020 | 54 | 18 | 28 | 58 | 18 | 24 |

(more: search_collection with the same arguments and part 2)
```

### B4. Semantic search with research question D1-S2 (t05, merged cells, no caption)

`search_collection` `{"query": "If I catch the 17:25 weekday departure from Harbour Gate, when does it reach the airport?", "method": "semantic", "limit": 1}`

```text
search_collection "If I catch the 17:25 weekday departure from Harbour Gate, when does it reach the airport?" (semantic): 50 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow

[S5] [D3] t05_timetable_merged_nocaption.md > [H3] Line 4 shuttle: winter timetable · Table · score 0.67
| Stop | Monday to Friday 06:40 | Monday to Friday 07:40 | Monday to Friday 12:10 | Monday to Friday 17:25 | Saturday 08:15 | Saturday 14:15 | Sunday All day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Harbour Gate | 06:40 | 07:40 | 12:10 | 17:25 | 08:15 | 14:15 | Replacement bus every 30 minutes, 09:00 to 18:00 |
| Market Square | 06:48 | 07:48 | 12:18 | 17:33 | 08:23 | 14:23 |  |
| Infirmary | 06:54 | 07:54 | 12:24 | 17:39 | 08:29 | 14:29 |  |
| College Road | 06:59 | 07:59 | 12:29 | 17:44 | Does not call (road closure) |  |  |
| Westfield Park | 07:02 | 08:02 | 12:32 | 17:47 | 08:37 | 14:37 |  |
| Airport Terminal | 07:11 | 08:11 | 12:41 | 17:56 | 08:46 | 14:46 |  |

(more: search_collection with the same arguments and part 2)
```
