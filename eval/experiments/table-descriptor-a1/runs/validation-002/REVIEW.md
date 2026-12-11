# Incremental validation 002: does the output contract influence description quality? (for joint review)

Not the formal A1 experiment (journal J-018). T02, Markdown input (I2), the same context block, `qwen3.6:35b-a3b` (digest a7eb95c5…), temperature 0, seed 0, `num_ctx` 131,072, `num_predict` 8,192, thinking off, Ollama 0.34.3. Only the prompt template and, for V3, the structured-output constraint differ. V1 is the existing output from validation 001, unchanged.

| | Prompt | Output constraint | Tokens in | Tokens out | Latency | Completion | Description words |
|---|---|---|---|---|---|---|---|
| V1 | `describe-v3` | JSON schema (Ollama format) | 1,351 | 1,611 | 32.5 s (12.2 s model load; 20.3 s generating) | stop; schema problems: 0 | 155 |
| V2 | `describe-v3-fields` | JSON schema (Ollama format) | 2,062 | 1,517 | 31.8 s (13.2 s model load; 18.6 s generating) | stop; schema problems: 0 | 157 |
| V3 | `describe-v3-prose` | none (prose) | 1,217 | 708 | 9.0 s (0.0 s model load; 9.0 s generating) | stop; schema problems: n/a | 416 |

Generation issues: none (all three stopped normally; V1 and V2 parsed and validated against the schema). Latency includes model load where Ollama had unloaded the model (V1, V2).

Exact prompts: `../validation-001/T02/I2/prompt.txt` (V1), `V2/T02/I2/prompt.txt`, `V3/T02/I2/prompt.txt`; differences in `PROMPT-DIFFS.md`. Complete records: each `r0.json`. Table and context: `../validation-001/REVIEW.md`.

## Natural-language descriptions, side by side

### V1

The table presents spring water-quality readings from the Riverwatch programme, collected in April 2026 at various river monitoring stations grouped by catchment. Each row represents a specific monitoring station (identified by codes such as WQ-01), and each column provides a specific water quality attribute measured at that station. The attributes include pH, dissolved oxygen concentration (in mg/L), turbidity (in NTU), nitrate concentration (in mg/L as N), and water temperature (in °C). The stations are categorized under three catchments: Ash Brook, Calder Fen, and Morrow Water. The table includes 14 monitoring stations in total. One station, WQ-07, has no data recorded because it was closed for bank repairs during the sampling window. Another station, WQ-11, has a turbidity reading marked as exceeding the probe's range (>400 NTU), with a note indicating the true value is higher. The context clarifies that dissolved oxygen levels below 6.0 mg/L are treated as a concern for fish by the programme.

### V2

Table 2 presents spring water-quality readings from the Riverwatch programme, collected at various river monitoring stations in April 2026. The data is organized by station identifier and grouped by catchment area (Ash Brook, Calder Fen, and Morrow Water). For each station, the table records six specific water quality parameters: pH, dissolved oxygen concentration (mg/L), turbidity (NTU), nitrate concentration (mg/L as N), and water temperature (°C). The context indicates that the Riverwatch programme samples every monitoring station once during a two-week window in spring. A specific concern threshold for fish is noted as dissolved oxygen below 6.0 mg/L. Special notations are used for certain observations: note [a] indicates that station WQ-07 was closed for bank repairs and therefore not sampled, resulting in empty cells for its measurements. Note [b] indicates that the turbidity reading at station WQ-11 exceeded the probe's range of 400 NTU, with the true value being higher. The data is synthetic, created for experimental purposes.

### V3

**Organisation and Physical Layout**
The table presents data for the "Spring sampling round" of the Riverwatch programme, specifically covering April 2026. It is structured as a grid with seven columns and fourteen rows of data (plus one header row).

*   **Columns:** The first two columns identify the monitoring station and its associated catchment area. The remaining five columns represent water-quality attributes: pH, Dissolved oxygen, Turbidity, Nitrate, and Water temperature.
*   **Rows:** Each row corresponds to a specific monitoring station, identified by a code (e.g., WQ-01).
*   **Headers:** Column headers specify the variable name and its unit of measurement in parentheses where applicable (mg/L, NTU, °C). The caption identifies the table as "Table 2" and specifies the context: "Spring water-quality readings at river monitoring stations, by catchment, April 2026."
*   **Notes:** Footnotes [a] and [b] are linked to specific cells in the data rows. Note [a] applies to station WQ-07. Note [b] applies to the Turbidity reading for station WQ-11. The source is cited as "Riverwatch spring sampling round (synthetic data for this experiment)."

**Meaning: Subject, Entities, and Measurements**
The table records environmental monitoring data from specific river stations.

*   **Entities:** The primary entities are monitoring stations (WQ-01 through WQ-14). These stations are grouped by their catchment area: "Ash Brook," "Calder Fen," and "Morrow Water."
*   **Attributes and Units:**
    *   **pH:** A dimensionless measure of acidity/alkalinity.
    *   **Dissolved oxygen:** Measured in milligrams per liter (mg/L). The context notes that the programme treats levels below 6.0 mg/L as a concern for fish.
    *   **Turbidity:** Measured in Nephelometric Turbidity Units (NTU).
    *   **Nitrate:** Measured in milligrams per liter as Nitrogen (mg/L as N).
    *   **Water temperature:** Measured in degrees Celsius (°C).

**Special Values and Notation**
*   **Missing Data:** Station WQ-07 has empty cells for all water-quality attributes. Footnote [a] explains this is because the station was closed for bank repairs during the sampling window and was not sampled.
*   **Exceeded Range:** For station WQ-11, the Turbidity value is recorded as ">400" with footnote [b]. This indicates the reading exceeded the turbidity probe's maximum range of 400 NTU, meaning the true value is higher than 400.
*   **Synthetic Data:** The source note clarifies that the data provided is synthetic for experimental purposes.

**Other Words and Expansions**
*   **NTU:** Nephelometric Turbidity Units.
*   **mg/L as N:** Milligrams per liter, expressed as Nitrogen (standard for reporting nitrate concentrations).
*   **Catchment:** The area of land where all of the water that drains off of it goes to the same place (the river station).

## Structured records (V1, V2)

### V1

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

### V2

```json
{
 "structure": {
  "rows": "Each row represents a single monitoring station identified by a code (e.g., WQ-01).",
  "columns": [
   {
    "header": "Station",
    "kind": "identifier",
    "unit": "",
    "role": "identifier"
   },
   {
    "header": "Catchment",
    "kind": "category",
    "unit": "",
    "role": "dimension"
   },
   {
    "header": "pH",
    "kind": "number",
    "unit": "",
    "role": "measure"
   },
   {
    "header": "Dissolved oxygen (mg/L)",
    "kind": "number",
    "unit": "mg/L",
    "role": "measure"
   },
   {
    "header": "Turbidity (NTU)",
    "kind": "text/number",
    "unit": "NTU",
    "role": "measure"
   },
   {
    "header": "Nitrate (mg/L as N)",
    "kind": "number",
    "unit": "mg/L as N",
    "role": "measure"
   },
   {
    "header": "Water temperature (°C)",
    "kind": "number",
    "unit": "°C",
    "role": "measure"
   }
  ],
  "organisation": "The table is in long form, with each row representing a unique station. Columns represent distinct water quality attributes. Rows are grouped by Catchment (Ash Brook, Calder Fen, Morrow Water), though not explicitly sorted or separated by headers within the grid.",
  "extent": "14 rows of data (stations WQ-01 to WQ-14) and 7 columns.",
  "physical_layout": "The table has one header row. A caption is located below the table. Notes are located under the caption.",
  "merged_cells": [],
  "annotations": [
   {
    "marker": "[a]",
    "meaning": "Station closed for bank repairs during the sampling window; not sampled.",
    "applies_to": "Row WQ-07"
   },
   {
    "marker": "[b]",
    "meaning": "Reading exceeded the turbidity probe's range (400 NTU); the true value is higher.",
    "applies_to": "Turbidity cell in row WQ-11"
   }
  ],
  "interpretations": [
   {
    "statement": "The table covers the period of April 2026 based on the caption.",
    "rests_on": "Caption text 'April 2026'."
   },
   {
    "statement": "The data is synthetic.",
    "rests_on": "Source note 'synthetic data for this experiment'."
   }
  ]
 },
 "semantics": {
  "subject": "Spring water-quality readings at river monitoring stations by catchment",
  "entities": "River monitoring stations (WQ-01 through WQ-14)",
  "measurements": [
   "pH (unitless scale)",
   "Dissolved oxygen (mg/L)",
   "Turbidity (NTU)",
   "Nitrate concentration (mg/L as N)",
   "Water temperature (°C)"
  ],
  "relationships": [
   "Each station is associated with a specific catchment.",
   "Each station has recorded values for pH, dissolved oxygen, turbidity, nitrate, and water temperature, except where noted as unsampled."
  ],
  "coverage": {
   "time": "April 2026",
   "place": "Rivers within Ash Brook, Calder Fen, and Morrow Water catchments",
   "population_or_setting": "River monitoring stations sampled by the Riverwatch programme"
  },
  "scope_and_qualifications": [
   "Data is from the spring sampling round.",
   "Station WQ-07 was not sampled due to bank repairs.",
   "Turbidity at WQ-11 exceeded measurement range."
  ],
  "special_values": [
   {
    "notation": "[a]",
    "meaning": "Not sampled",
    "stated": true
   },
   {
    "notation": "[b]",
    "meaning": "Exceeded probe range (>400 NTU)",
    "stated": true
   },
   {
    "notation": ">400",
    "meaning": "Value greater than 400",
    "stated": true
   }
  ]
 },
 "enrichment": [
  {
   "term": "NTU",
   "expresses": "Nephelometric Turbidity Unit",
   "basis": "general knowledge"
  },
  {
   "term": "mg/L as N",
   "expresses": "milligrams per liter of Nitrogen",
   "basis": "general knowledge"
  }
 ],
 "uncertainties": [
  {
   "about": "The exact dates within April 2026 when sampling occurred.",
   "effect": "Precision of temporal context."
  },
  {
   "about": "The specific geographic locations of the catchments beyond their names.",
   "effect": "Geographic specificity."
  }
 ],
 "provenance": {
  "sources_used": [
   "caption",
   "notes",
   "table",
   "context"
  ]
 }
}
```
