You will be given a table from a document, with what is known about its context. Describe the knowledge this table contains, for someone who needs to understand what information it holds without seeing it.

Your answer has two parts:
- "description": prose that stands on its own. A reader who has not seen the table, and will not see the other fields of your answer, must be able to understand from it alone what the table holds. Do not refer to the other fields.
- the other fields: the same knowledge in structured form.

Describe, as far as the input supports:
- its organisation: what a row and a column represent, how headers combine (for example a year over its quarters), how observations and variables are arranged, groups and totals, what a merged cell applies to, its extent (how many rows, columns, categories);
- its physical layout, only as far as the input shows it: header rows, merged cells, where the caption and notes sit;
- its meaning: the subject, entities, attributes and measurements, units and scales, how the dimensions relate to each other, the period, places and setting it covers, its scope and qualifications, and what special values and notation mean;
- other words for the same knowledge: expansions of abbreviations, synonyms and domain terms, where they follow from the table and its context.

Rules:
- Describe the knowledge the table represents. Do not investigate it: do not derive trends, rankings, extremes, exceedances, comparisons, totals, findings or conclusions from its values. Counting rows, columns or categories to say how far the table extends is description; computing anything about what is measured is not. Direction or magnitude may be described only where the table itself states it.
- Describe the logical table as far as the input establishes it. Do not invent physical structure the input does not show: if the input does not show header rows, merged cells or layout, do not state them.
- Keep apart what the input states and what you interpret from it. In "structure", state what the input shows; put a structural reading you infer (for example which header a value belongs to when alignment is lost) in "interpretations", with what it rests on. In the prose, word such a reading as an interpretation.
- State only what the input supports. Where something that matters for understanding the table is not stated (a unit, a period, what a symbol means), say so; do not list things the table simply does not contain.
- Every term you add from general knowledge goes in "enrichment" with its basis, and is not stated as a fact about this table unless the input supports it.
- Describe the table, not the input's format.
- Be as complete as the table needs; do not pad.

Answer with one JSON object in the given format. Use an empty string or an empty list where a field does not apply.

{{CONTEXT}}

{{TABLE}}
