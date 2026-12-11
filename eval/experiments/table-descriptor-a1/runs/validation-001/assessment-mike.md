# Validation 001: Mike's assessment (independent of Donna's; for Harvey's review)

Read against the table, the context and rubric v2 (`rubric/v2/T02.json`), informally: no scores, no automated judge.

## Overall

Close to the kind of description we envisage. The prose stands alone, describes what the table holds rather than what
the values show, and carries both notes correctly. No investigation: it states no extremes, rankings or exceedances,
even though the 6.0 mg/L concern level invites one. The weaknesses are in the structured fields more than the prose.

## The prose

Conveys, accurately: the subject; the time (April 2026); that each row is a station; the five measured quantities with
their units; the three catchments by name; 14 stations; WQ-07 not sampled (bank repairs); WQ-11's >400 NTU exceeding the
probe's range, true value higher; the programme's 6.0 mg/L concern level, attributed to the context.

Not conveyed: that every station is sampled once within a two-week window (only in `interpretations`); the source line;
where the caption and notes sit (detail; arguably not needed in prose).

Imprecise: "each column provides a specific water quality attribute measured at that station" is not true of the
Station and Catchment columns, which the next sentence implicitly corrects.

No unsupported claims found. "Riverwatch programme" is from the context.

## The structured fields

1. **Most field meanings were never given to the model.** The prompt asks for "the given format"; its text
   (`T02/I2/prompt.txt`) mentions `description`, `structure`, `interpretations` and `enrichment` but defines none of the
   others (for example a column's `kind` and `role`); the model saw those only as names through the structured-output
   constraint.
   The results show it: `columns[].role` holds descriptions ("Acidity/alkalinity level") rather than roles (identifier,
   dimension, measure); `kind` mixes "Measurement" with "Category". This is a prompt and schema gap, not a model fault,
   and it matters before scaling.
2. **`physical_layout` describes the input's format** ("Standard Markdown table format with a header row and separator
   line"), which the prompt says not to do. Its second sentence ("Notes are provided below the table caption") is
   supported by the context block.
3. **`interpretations` holds stated facts.** "Covers three catchments" rests directly on the Catchment column; it is
   not an interpretation. The time-period entry is closer to one. The stated-versus-interpreted distinction is not yet
   working as intended.
4. **`organisation`** says stations are "grouped by" catchment: the rows are ordered by catchment, which supports it,
   but nothing marks them as groups. Borderline, stated as fact.
5. **`special_values`** generalises "empty cells" to "no data recorded" and marks it stated; the note's specific
   meaning (not sampled, closed for repairs) is in `annotations`, so the two fields are inconsistent in detail, not
   contradictory.
6. **`uncertainties` are not material.** pH's lack of a unit is conventional, and per-station sampling dates are
   something the table simply does not contain. Both are what the prompt asks the model not to list. The one genuinely
   unstated point a reader might trip on (whether WQ-07's catchment, Calder Fen, is still meaningful for an unsampled
   station) is minor; I would expect no uncertainty here, and that would be correct.
7. **`enrichment`** is faithful with correct bases (NTU; mg/L as N; Riverwatch from context). Spelling "liter" aside.

## What I would discuss before scaling

- Give the model the field definitions (in the prompt, or as schema descriptions it can see), then re-run this one item.
- Whether `physical_layout` should exist at all for text inputs, or be allowed to say "not shown by the input".
- Whether the uncertainty rule needs an example of what is and is not material.
- One generation at temperature 0 says nothing about variance; the next step could be a second table (T05, the merged
  cells) before any arm comparison.
