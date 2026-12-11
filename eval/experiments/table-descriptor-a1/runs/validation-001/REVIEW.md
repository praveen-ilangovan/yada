# Incremental validation 001: one T02 description (for joint review)

Not part of the formal A1 experiment (journal J-017). One generation, local model, nothing judged automatically.

Files: `T02/I2/r0.json` (complete record: prompt, raw output, parsed record, settings, tokens, timings), `T02/I2/prompt.txt` (the exact prompt), `T02/I2/raw-output.txt` (the model's raw output). Input files: `../../inputs/T02/` (`context.txt`, `I2.body.md`).

## The original table (as the Markdown input gives it; ground truth: Experiment 01 `t02_water_quality_units_notes`)

| Station | Catchment | pH | Dissolved oxygen (mg/L) | Turbidity (NTU) | Nitrate (mg/L as N) | Water temperature (°C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| WQ-01 | Ash Brook | 7.2 | 8.0 | 56 | 3.9 | 8.7 |
| WQ-02 | Ash Brook | 7.4 | 6.8 | 44 | 1.3 | 11.8 |
| WQ-03 | Ash Brook | 6.8 | 5.4 | 51 | 4.5 | 12.0 |
| WQ-04 | Ash Brook | 7.4 | 7.0 | 29 | 1.8 | 13.1 |
| WQ-05 | Ash Brook | 8.0 | 5.9 | 32 | 1.6 | 12.4 |
| WQ-06 | Calder Fen | 7.8 | 6.0 | 21 | 6.0 | 12.4 |
| WQ-07 [a] | Calder Fen |  |  |  |  |  |
| WQ-08 | Calder Fen | 6.7 | 9.7 | 47 | 8.2 | 12.3 |
| WQ-09 | Calder Fen | 8.1 | 5.9 | 14 | 5.7 | 12.5 |
| WQ-10 | Calder Fen | 7.1 | 5.9 | 32 | 4.8 | 9.6 |
| WQ-11 | Morrow Water | 7.1 | 5.3 | >400 [b] | 4.5 | 13.4 |
| WQ-12 | Morrow Water | 7.8 | 5.8 | 42 | 2.7 | 11.8 |
| WQ-13 | Morrow Water | 6.8 | 9.8 | 49 | 2.9 | 13.2 |
| WQ-14 | Morrow Water | 7.1 | 5.6 | 7 | 5.5 | 8.2 |


## The supplied context (identical to the context block every A1 arm gets)

```text
Section heading: Spring sampling round

Text before the table:
Each spring the Riverwatch programme samples every monitoring station once, within a two-week window.

The programme treats dissolved oxygen below 6.0 mg/L as a concern for fish.

Text after the table:
Results from the summer round will be published in September.

Caption (below the table): Table 2. Spring water-quality readings at river monitoring stations, by catchment, April 2026
Notes under the table:
  [a] Station closed for bank repairs during the sampling window; not sampled.
  [b] Reading exceeded the turbidity probe's range (400 NTU); the true value is higher.
  Source: Riverwatch spring sampling round (synthetic data for this experiment).
```

## Generation configuration and measurements

```json
{
 "prompt_version": "describe-v3",
 "prompt_sha256": "86dbc5913bddf6de084a0d90995f11b72246c7100689b9867db1a2f6cf86fe45",
 "schema_sha256": "2e9cb93be22e74b53aada37ce492dff904a2636f1a1560d4ff282fccc659f22e",
 "model": "qwen3.6:35b-a3b",
 "options": {
  "temperature": 0.0,
  "seed": 0,
  "num_ctx": 131072,
  "num_predict": 8192
 },
 "think": false,
 "model_digest": "a7eb95c53bcf96b4bdd008d0fab4a5dac88047d9c1a7a9ab88ed453423fbd87c",
 "ollama_version": "0.34.3",
 "table": "T02",
 "arm": "I2",
 "rep": 0,
 "context_sha256": "f3ec6b93f8a00c8956c34783d557b18ea10818d4f73f670742dc9c2a37ce11a9",
 "images": [],
 "schema_problems": [],
 "tokens_in": 1351,
 "tokens_out": 1611,
 "done_reason": "stop",
 "seconds": 32.5,
 "load_seconds": 12.2,
 "timestamp": "2026-12-11T14:51:15+00:00"
}
```

## The generated record (parsed; the raw output is the same JSON)

### Description (prose)

The table presents spring water-quality readings from the Riverwatch programme, collected in April 2026 at various river monitoring stations grouped by catchment. Each row represents a specific monitoring station (identified by codes such as WQ-01), and each column provides a specific water quality attribute measured at that station. The attributes include pH, dissolved oxygen concentration (in mg/L), turbidity (in NTU), nitrate concentration (in mg/L as N), and water temperature (in °C). The stations are categorized under three catchments: Ash Brook, Calder Fen, and Morrow Water. The table includes 14 monitoring stations in total. One station, WQ-07, has no data recorded because it was closed for bank repairs during the sampling window. Another station, WQ-11, has a turbidity reading marked as exceeding the probe's range (>400 NTU), with a note indicating the true value is higher. The context clarifies that dissolved oxygen levels below 6.0 mg/L are treated as a concern for fish by the programme.

### Structured fields

```json
{
 "structure": {
  "rows": "Each row represents a single monitoring station identified by a code (e.g., WQ-01). There are 14 rows of data corresponding to stations WQ-01 through WQ-14.",
  "columns": [
   {
    "header": "Station",
    "kind": "Identifier",
    "unit": "None",
    "role": "Unique code for the monitoring station"
   },
   {
    "header": "Catchment",
    "kind": "Category",
    "unit": "None",
    "role": "Geographic grouping of the station (Ash Brook, Calder Fen, Morrow Water)"
   },
   {
    "header": "pH",
    "kind": "Measurement",
    "unit": "Dimensionless scale",
    "role": "Acidity/alkalinity level"
   },
   {
    "header": "Dissolved oxygen (mg/L)",
    "kind": "Measurement",
    "unit": "mg/L",
    "role": "Concentration of dissolved oxygen"
   },
   {
    "header": "Turbidity (NTU)",
    "kind": "Measurement",
    "unit": "NTU",
    "role": "Water clarity/turbidity level"
   },
   {
    "header": "Nitrate (mg/L as N)",
    "kind": "Measurement",
    "unit": "mg/L as N",
    "role": "Nitrate concentration expressed as nitrogen"
   },
   {
    "header": "Water temperature (°C)",
    "kind": "Measurement",
    "unit": "°C",
    "role": "Temperature of the water"
   }
  ],
  "organisation": "The table is organized by station within catchments. The stations are listed sequentially, grouped by their respective catchment (Ash Brook, Calder Fen, Morrow Water).",
  "extent": "14 rows of data, 7 columns.",
  "physical_layout": "Standard Markdown table format with a header row and separator line. Notes are provided below the table caption.",
  "merged_cells": [],
  "annotations": [
   {
    "marker": "[a]",
    "meaning": "Station closed for bank repairs during the sampling window; not sampled.",
    "applies_to": "WQ-07"
   },
   {
    "marker": "[b]",
    "meaning": "Reading exceeded the turbidity probe's range (400 NTU); the true value is higher.",
    "applies_to": "WQ-11"
   }
  ],
  "interpretations": [
   {
    "statement": "The data represents a single time period: Spring 2026 (specifically April 2026 as per the caption).",
    "rests_on": "Caption 'April 2026' and text 'Each spring... samples every monitoring station once'."
   },
   {
    "statement": "The table covers three specific catchments: Ash Brook, Calder Fen, and Morrow Water.",
    "rests_on": "Values in the 'Catchment' column."
   }
  ]
 },
 "semantics": {
  "subject": "Spring water-quality readings at river monitoring stations",
  "entities": "Monitoring stations (WQ-01 to WQ-14)",
  "measurements": [
   "pH",
   "Dissolved oxygen concentration",
   "Turbidity",
   "Nitrate concentration",
   "Water temperature"
  ],
  "relationships": [
   "Stations are grouped by Catchment.",
   "Measurements are taken at each Station."
  ],
  "coverage": {
   "time": "April 2026 (Spring sampling round)",
   "place": "River monitoring stations in Ash Brook, Calder Fen, and Morrow Water catchments",
   "population_or_setting": "Riverwatch programme monitoring stations"
  },
  "scope_and_qualifications": [
   "Data is from the spring sampling round.",
   "Dissolved oxygen below 6.0 mg/L is treated as a concern for fish (contextual qualification).",
   "One station was not sampled due to closure.",
   "One turbidity reading exceeded instrument range."
  ],
  "special_values": [
   {
    "notation": ">400 [b]",
    "meaning": "Turbidity exceeded 400 NTU, the upper limit of the probe's range.",
    "stated": true
   },
   {
    "notation": "Empty cells",
    "meaning": "No data recorded for that station/attribute.",
    "stated": true
   }
  ]
 },
 "enrichment": [
  {
   "term": "NTU",
   "expresses": "Nephelometric Turbidity Units",
   "basis": "general knowledge"
  },
  {
   "term": "mg/L as N",
   "expresses": "Milligrams per liter expressed as Nitrogen",
   "basis": "general knowledge"
  },
  {
   "term": "Riverwatch",
   "expresses": "A water quality monitoring programme",
   "basis": "context"
  }
 ],
 "uncertainties": [
  {
   "about": "Units for pH",
   "effect": "pH is dimensionless, but the table does not explicitly state this unit type."
  },
  {
   "about": "Specific dates of sampling",
   "effect": "Only 'April 2026' and 'two-week window' are known; exact dates per station are not provided."
  }
 ],
 "provenance": {
  "sources_used": [
   "table",
   "caption",
   "notes",
   "context"
  ]
 }
}
```
