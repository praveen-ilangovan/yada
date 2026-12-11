# Validation 002: Mike's assessment (written before Donna's; not to be shared until hers is complete)

Informal, against the table, the context and rubric v2 for T02. No scores; no automated judge. One generation per
condition at temperature 0, so none of this separates the contract's effect from run-to-run variation.

## V2: field definitions

Helped where definitions were concrete:
- Column `kind` and `role` are now types and functions (number, category; identifier, dimension, measure).
- `physical_layout` describes the table, not Markdown: one header row, caption below, notes under it (all supported).
- Annotations say exactly where each marker sits ("Turbidity cell in row WQ-11").
- Enrichment entries are faithful; "Riverwatch" restated from the context is gone.

Did not help, or got worse:
- **A factual error in the prose:** "six specific water quality parameters", then lists five. V1 had no error.
- **A structural error:** `organisation` calls the table "long form"; it is wide (one row per station, one column per
  quantity). It also says rows are "grouped by Catchment ... though not explicitly sorted", which contradicts itself.
- **`interpretations` still restate stated facts** (April 2026 from the caption; "synthetic" from the source line),
  despite the definition.
- **`uncertainties` are still immaterial** (exact dates; geography beyond names), despite the definition.
- **Enrichment is still absent from the prose:** NTU and "mg/L as N" are not expanded there, although the definition
  asked for expansions in the description.
- The prose lost the count of stations (14) and the station codes' range, which V1 had.
- `special_values` lists the note markers [a] and [b] as special values, duplicating `annotations`; the definitions
  did not reduce repetition across fields.
- Turbidity's kind "text/number" is honest about ">400" but not a type.

Net: clearer definitions fixed the fields they define mechanically (kind, role, layout) and did not change the
behaviours that need judgement (interpretation, material uncertainty, enrichment in prose). The prose got slightly worse.

## V3: prose only

- **Richest and most complete of the three:** every rubric target for T02 except the two-week sampling window (S8),
  including physical layout (one header row, marker placement, source line), all units, both notes with their cells,
  the catchments, 14 stations, the 6.0 mg/L concern attributed to the context.
- **Enrichment appears in the prose:** NTU expanded, "mg/L as N" explained, pH as a dimensionless acidity measure,
  "catchment" defined. The catchment definition's ending ("goes to the same place (the river station)") is loose: the
  station is not where the catchment drains to, strictly. "Standard for reporting nitrate concentrations" is general
  knowledge stated as fact, plausible but unmarked as such.
- **No investigation:** no extremes, no count of stations below 6.0 mg/L.
- **No uncertainties stated:** correct for this table, I think.
- **Faithfulness:** no errors found besides the loose catchment definition.
- **Form:** the model chose headings and bullets that mirror the prompt's own list (organisation and layout; meaning;
  special values; other words). It reads as a structured document rather than a paragraph, which is natural
  organisation but may matter for embedding and for a reader; no word limit or headings were imposed. 416 words against
  155 and 157, and the fastest to generate (708 tokens, 9 s): JSON costs output tokens on keys and repetition.

## Across the three

- The structured contract appears to compress the prose: in V1 and V2 the description is about 155 words and
  enrichment lives only in the fields; without the contract, the same instructions produce a fuller description with
  the enrichment in it. Whether this is the contract or variance needs more than one run each.
- The fields add little that V3's prose lacks for T02; what they add is machine-readable column kinds and roles, and
  marker placement, which V3 also states in prose.
- Problems V2's definitions did not fix (interpretations, immaterial uncertainty) are field-driven: a field invites
  content. V3, with no such fields, stated no uncertainties and marked no interpretations, and needed none.

## Questions for the joint review (not proposals yet)

- Is the prose description the primary output, with structure derived or generated separately?
- Is a model-chosen structured layout (headings, bullets) acceptable for the description, or should it be continuous
  prose?
- Would repeating each condition a few times (still T02, still local) be worth doing before deciding?
